/* The station's side of SAE, and 802.11w. The arithmetic is in sae.c (from
 * ClaraVnk/nabaztag, Apache 2.0, see LICENSE here); test/test_wpa.py plays the
 * access point. */
#ifdef WPA3
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "ml674061.h"
#include "common.h"

#include "usb/rt2501usb.h"
#include "hal/audio.h"
#include "net/ieee80211.h"
#include "net/eapol.h"
#include "net/sae.h"
#include "net/sha256.h"
#include "net/cmac.h"
#include "net/wpa3.h"

#define F_TRIED 8
#define KNOWN 8
#define BODY_MAX (2 + SAE_TOKEN_MAX + 8)

extern volatile uint32_t counter_timer;

uint8_t ieee80211_sae_active, ieee80211_sae_h2e;

static char password[65];
static struct { uint8_t bssid[6], flags; } known[KNOWN];
static uint8_t known_next;
static sae_ctx sae;
static uint8_t tokens;
static uint8_t inbox[BODY_MAX];
static volatile uint16_t inbox_length, inbox_seq, inbox_status;
static volatile uint8_t inbox_full;
static uint8_t igtk[16], ipn[6], igtk_id, igtk_set;

void ieee80211_sae_password(const uint8_t *p)
{
  uint32_t n = 0;
  while(n < 64 && p[n] && p[n] != 0xFF)
    password[n] = p[n], n++;
  password[n] = 0;
}

static int find(const uint8_t *bssid)
{
  for(int i = 0; i < KNOWN; i++)
    if(known[i].flags && !memcmp(known[i].bssid, bssid, 6))
      return i;
  return -1;
}

void wpa3_seen(const uint8_t *bssid, uint8_t flags)
{
  int i = find(bssid);
  if(i < 0)
  {
    if(!(flags & WPA3_F_SAE))
      return;
    i = known_next++ % KNOWN;
    memcpy(known[i].bssid, bssid, 6);
    known[i].flags = 0;
  }
  known[i].flags = flags | (known[i].flags & F_TRIED);
}

/* External SRAM that nothing writes (between the VM's memory and the stub's
 * scratch, app/build.sh): each chip powers up with a pattern of its own. */
#ifndef WPA3_NOISE_RAM
#define WPA3_NOISE_RAM ((const uint8_t *)0xD00D8000)
#endif
#define WPA3_NOISE_LEN 0x4000

/* The chip has no random generator: SAE's secrets come from a hash of what
 * someone outside the rabbit cannot know (that SRAM, the noise of the analogue
 * converter) and of what changes (timer, radio strength).
 * shortcut: its quality has not been measured; do so on a real rabbit. */
static void random_bytes(uint8_t *out, uint32_t length, void *unused)
{
  static uint8_t pool[SHA256_DIGEST];
  static uint8_t seeded;
  (void)unused;
  if(!seeded)
  {
    sha256(pool, WPA3_NOISE_RAM, WPA3_NOISE_LEN);
    seeded = 1;
  }
  while(length)
  {
    struct { uint8_t pool[SHA256_DIGEST]; uint32_t time, rssi, soft; uint16_t noise[32]; uint8_t mac[6], out; } mix;
    uint32_t n = length < 16 ? length : 16;
    memset(&mix, 0, sizeof(mix));
    memcpy(mix.pool, pool, sizeof(pool));
    mix.time = counter_timer;
    mix.rssi = rt2501_rssi_average();
    mix.soft = rand();
    for(uint32_t i = 0; i < 32; i++)
      mix.noise[i] = adc_noise();
    memcpy(mix.mac, rt2501_mac, 6);
    sha256(pool, (uint8_t *)&mix, sizeof(mix));
    mix.out = 1; /* what leaves is not what is kept */
    memcpy(mix.pool, pool, sizeof(pool));
    uint8_t digest[SHA256_DIGEST];
    sha256(digest, (uint8_t *)&mix, sizeof(mix));
    memcpy(out, digest, n);
    out += n;
    length -= n;
  }
}

static void tick(void) { CLR_WDT; }

static void fail(void)
{
  sae_clear(&sae);
  ieee80211_state = IEEE80211_S_IDLE;
}

int wpa3_begin(void)
{
  uint8_t commit[SAE_COMMIT_LEN];
  int i = find(ieee80211_assoc_bssid);
  int ok;

  if(i < 0 || !(known[i].flags & WPA3_F_SAE) || !password[0])
    return 0;
  /* SAE did not get through last time and the box also takes WPA2: use that */
  if((known[i].flags & F_TRIED) && (known[i].flags & WPA3_F_PSK))
  {
    known[i].flags &= ~F_TRIED;
    return 0;
  }
  known[i].flags |= F_TRIED;

  ieee80211_sae_active = 1;
  ieee80211_sae_h2e = !!(known[i].flags & WPA3_F_H2E);
  tokens = 0;
  inbox_full = 0;
  if(ieee80211_sae_h2e)
  {
    p256_point pt;
    /* shortcut: derived at every association, keep it if rejoining is slow */
    ok = sae_derive_pt(&pt, ieee80211_assoc_ssid, strlen((char *)ieee80211_assoc_ssid),
                       password, 0, tick)
      && sae_commit_pt(&sae, rt2501_mac, ieee80211_assoc_bssid, &pt, random_bytes, 0, tick);
  }
  else
    ok = sae_commit(&sae, rt2501_mac, ieee80211_assoc_bssid, password, random_bytes, 0, tick);
  if(ok)
  {
    sae_commit_bytes(&sae, commit);
    ieee80211_state = IEEE80211_S_AUTH;
    ieee80211_timeout = IEEE80211_SAE_TIMEOUT;
    ok = ieee80211_send_sae(1, ieee80211_sae_h2e ? SAE_STATUS_H2E : 0, commit, sizeof(commit));
  }
  if(!ok)
    fail();
  return 1;
}

/* interrupt context on the rabbit: only keep the frame */
void wpa3_input_auth(uint16_t seq, uint16_t status, const uint8_t *body, uint32_t length)
{
  if(!ieee80211_sae_active || inbox_full || length > sizeof(inbox))
    return;
  memcpy(inbox, body, length);
  inbox_length = length;
  inbox_seq = seq;
  inbox_status = status;
  inbox_full = 1;
}

void wpa3_poll(void)
{
  uint8_t out[SAE_COMMIT_TOKEN_LEN];
  uint32_t n;

  if(!inbox_full)
    return;
  if(ieee80211_state != IEEE80211_S_AUTH || !ieee80211_sae_active)
    goto done;
  ieee80211_timeout = IEEE80211_SAE_TIMEOUT;

  if(inbox_seq == 1 && inbox_status == 76) /* "say it again, with this token" */
  {
    const uint8_t *token = inbox + 2;
    if(inbox_length < 3 || ++tokens > 3)
    {
      fail();
      goto done;
    }
    n = inbox_length - 2;
    if(ieee80211_sae_h2e && n > 3 && token[0] == SAE_EID_EXTENSION &&
       token[2] == SAE_EID_EXT_TOKEN && token[1] >= 1 && (uint32_t)token[1] + 2 <= n)
    {
      n = token[1] - 1;
      token += 3;
    }
    if(n > SAE_TOKEN_MAX)
    {
      fail();
      goto done;
    }
    n = sae_commit_bytes_token(&sae, out, token, n);
    if(!ieee80211_send_sae(1, ieee80211_sae_h2e ? SAE_STATUS_H2E : 0, out, n))
      fail();
  }
  else if(inbox_seq == 1 && inbox_status == (ieee80211_sae_h2e ? SAE_STATUS_H2E : 0))
  {
    if(sae.state != SAE_COMMITTED)
      goto done; /* a repeated commit */
    if(!sae_peer_commit(&sae, inbox, inbox_length, tick))
    {
      fail();
      goto done;
    }
    sae_confirm_bytes(&sae, out);
    if(!ieee80211_send_sae(2, 0, out, SAE_CONFIRM_LEN))
      fail();
  }
  else if(inbox_seq == 2 && inbox_status == 0)
  {
    if(sae.state != SAE_CONFIRMED || !sae_peer_confirm(&sae, inbox, inbox_length))
    {
      fail(); /* wrong passphrase, or not the access point */
      goto done;
    }
    memset(ieee80211_key, 0, IEEE80211_MAX_KEYLEN);
    memcpy(ieee80211_key, sae.pmk, EAPOL_MASTER_KEY_LENGTH);
    sae_clear(&sae);
    eapol_init();
    ieee80211_associate();
  }
  else
    fail();
done:
  inbox_full = 0;
}

void wpa3_connected(void)
{
  int i = find(ieee80211_assoc_bssid);
  if(i >= 0)
    known[i].flags &= ~F_TRIED;
}

void wpa3_reset(void)
{
  ieee80211_sae_active = 0;
  igtk_set = 0;
  memset(igtk, 0, sizeof(igtk));
}

/* IGTK element: key id (2), packet number (6), key (16) */
void wpa3_install_igtk(const uint8_t *kde, uint32_t length)
{
  if(length != 24)
    return;
  /* the same key again must not rewind the packet number */
  if(igtk_set && igtk_id == kde[0] && !memcmp(igtk, kde + 8, 16))
    return;
  igtk_id = kde[0];
  memcpy(ipn, kde + 2, 6);
  memcpy(igtk, kde + 8, 16);
  igtk_set = 1;
}

int wpa3_mgmt_ok(const uint8_t *frame, uint32_t length)
{
  uint8_t body[64], want[8], diff = 0;
  const uint8_t *mmie;
  uint32_t n;
  int i;

  if(!igtk_set)
    return 1; /* no 802.11w on this network */
  /* shortcut: to us alone, trust the Protected bit and the chip's decryption;
   * that the RT2501 does decrypt management frames is to check on a rabbit */
  if(!(frame[4] & 1))
    return frame[1] & 0x40;
  n = length - 24;
  if(length < 24 + 18 || n > sizeof(body))
    return 0;
  memcpy(body, frame + 24, n);
  mmie = frame + length - 18;
  if(mmie[0] != 76 || mmie[1] != 16 || mmie[2] != igtk_id || mmie[3])
    return 0;
  for(i = 5; i >= 0 && mmie[4 + i] == ipn[i]; i--)
    ;
  if(i < 0 || mmie[4 + i] < ipn[i])
    return 0; /* replayed */
  memset(body + n - 8, 0, 8);
  bip_cmac_128(want, igtk, frame, body, n);
  for(i = 0; i < 8; i++)
    diff |= want[i] ^ mmie[10 + i];
  if(diff)
    return 0;
  memcpy(ipn, mmie + 4, 6);
  return 1;
}
#endif
