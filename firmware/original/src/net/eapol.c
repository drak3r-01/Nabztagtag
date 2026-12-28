/**
 * @file eapol.c
 * @author Sebastien Bourdeauducq - 2006 - Initial version
 * @author RedoX <dev@redox.ws> - 2015 - GCC Port, cleanup
 * @date 2015/09/07
 * @brief Ralink RT2501 driver for Violet embedded platforms - EAPOL
 */
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
#include <string.h>

#include "ml674061.h"
#include "common.h"
#include "utils/mem.h"
#include "usb/hcdmem.h"
#include "usb/hcd.h"
#include "utils/debug.h"
#include "hal/led.h"


#include "usb/rt2501usb.h"
#include "net/eapol.h"
#include "net/hash.h"
#include "net/rc4.h"
#include "net/ieee80211.h"
#include "net/aes128.h"
#ifdef WPA3
#include "net/sha256.h"
#include "net/cmac.h"
#include "net/wpa3.h"
#else
#define ieee80211_sae_active 0
#endif

/**
 * @brief Fill a buffer with random data
 *
 * @param [in] buffer Address of the buffer
 * @param [in] length Length of the buffer
 */
static void randbuffer(uint8_t *buffer, uint32_t length)
{
  uint32_t i;
  for(i=0;i<length;i++)
    buffer[i] = rand() & 0xFF;
}

/**
 * @brief FIXME
 *
 * F(P,  S, c, i) = U1 xor U2 xor ... Uc
 * U1 =  PRF(P, S || Int(i))
 * U2 =  PRF(P, U1)
 * Uc =  PRF(P, Uc-1)
 *
 * @param [in]  password       Buffer of the password
 * @param [in]  passwordlength Length of the password
 * @param [in]  ssid           Buffer of the SSID
 * @param [in]  ssidlength     Length of the SSID
 * @param [in]  iterations     FIXME
 * @param [in]  count          FIXME
 * @param [out] ouput          Output buffer
 *
 */
void F(const uint8_t *password, uint16_t passwordlength,
       uint8_t *ssid, uint16_t ssidlength,
       uint16_t iterations, uint32_t count, uint8_t *output)
{
  uint8_t digest[36], digest1[20], j;
  uint16_t i;
  struct rt2501buffer *r;

  /* U1 = PRF(P, S || int(i)) */
  memcpy(digest, ssid, ssidlength);
  digest[ssidlength] =   (uint8_t)((count>>24) & 0xFF);
  digest[ssidlength+1] = (uint8_t)((count>>16) & 0xFF);
  digest[ssidlength+2] = (uint8_t)((count>>8) & 0xFF);
  digest[ssidlength+3] = (uint8_t)(count & 0xFF);
  hmac_sha1(password, passwordlength, digest, ssidlength+4, digest1);
  /* output = U1 */
  memcpy(output, digest1, 20);
  for(i=1;i<iterations;i++) 
  {
    /* Un = PRF(P, Un-1) */
    hmac_sha1(password, passwordlength, digest1, 20, digest);
    memcpy(digest1, digest, 20);
    /* output = output xor Un */
    for(j=0;j<20;j++)
      output[j] ^= digest[j];
    if (!(i&63))
    {
      j=(i>>6)&3;
      set_led(1,(j==0)?0xff:0);
      set_led(2,(j&1)?0xff:0);
      set_led(3,(j==2)?0xff:0);
      usbhost_events();
      CLR_WDT;
      while((r=rt2501_receive()))
      {
        CLR_WDT;
        disable_ohci_irq();
        hcd_free(r);
        enable_ohci_irq();
      }
    }
  }
}

/**
 * @brief FIXME
 * Writes exactly 32 bytes: the original wrote 40, past its callers' buffers
 *
 * @param [in]  password    Buffer for the password
 * @param [in]  ssid        Buffer of the SSID
 * @param [in]  ssidlength  Length of the SSID
 * @param [out] pmk         Ouput buffer for PMK
 */
static void password_to_pmk(const uint8_t *password,
                            uint8_t *ssid, uint16_t ssidlength,
                            uint8_t *pmk)
{
  F(password, strlen((char*)password), ssid, ssidlength, 4096, 1, pmk);
  uint8_t second[20];
  F(password, strlen((char*)password), ssid, ssidlength, 4096, 2, second);
  memcpy(pmk+20, second, 12);
}

/**
 * @brief Abstraction for password_to_pmk
 *
 * @param [in]  password    Buffer for the password
 * @param [in]  ssid        Buffer of the SSID
 * @param [in]  ssidlength  Length of the SSID
 * @param [out] pmk         Ouput buffer for PMK
 */
void mypassword_to_pmk(const uint8_t *password,
                            uint8_t *ssid, uint16_t ssidlength,
                            uint8_t *pmk)
{
  password_to_pmk(password,ssid,ssidlength,pmk);
}

/**
 * @brief FIXME
 *
 * @param [in]  key         Key buffer
 * @param [in]  key_len     Key length
 * @param [in]  prefix      Prefix buffer
 * @param [in]  prefix_len  Prefix length
 * @param [in]  data        Data buffer
 * @param [in]  data_len    Data length
 * @param [out] output      Output buffer
 * @param [in]  len         Output length
 */
void prf(const uint8_t *key, uint16_t key_len,
         const uint8_t *prefix, uint16_t prefix_len,
         const uint8_t *data, uint16_t data_len,
         uint8_t *output, uint16_t len)
{
  uint16_t i;
  uint8_t *input; /* concatenated input */
  uint16_t currentindex = 0;
  uint16_t total_len;

  disable_ohci_irq();
  input = hcd_malloc(1024, EXTRAM,1); // Free in eapol.c:173, prf()
  enable_ohci_irq();
  if(input == NULL) {
    DBG_WIFI("hcd_malloc failed in prf"EOL);
    return;
  }
  memcpy(input, prefix, prefix_len);
  input[prefix_len] = 0; /* single octet 0 */
  memcpy(&input[prefix_len+1], data, data_len);
  total_len = prefix_len + 1 + data_len;
  input[total_len] = 0; /* single octet count, starts at 0 */
  total_len++;
  for(i=0;i<(len+19)/20;i++) {
    hmac_sha1(key, key_len, input, total_len, &output[currentindex]);
    currentindex += 20;   /* next concatenation location */
    input[total_len-1]++; /* increment octet count */
  }
  disable_ohci_irq();
  hcd_free(input);
  enable_ohci_irq();
}

static const uint8_t ptk_prefix[] = {
  'P', 'a', 'i', 'r', 'w', 'i', 's', 'e', ' ',
  'k', 'e', 'y', ' ',
  'e', 'x', 'p', 'a', 'n', 's', 'i', 'o', 'n' };

/**
 * @brief Compute PTK FIXME
 *
 * @param [in]  pmk     PMK buffer
 * @param [in]  anonce  ANonce buffer FIXME
 * @param [in]  aa      AA buffer FIXME
 * @param [in]  snonce  SNonce buffer FIXME
 * @param [in]  sa      SA buffer FIXME
 * @param [out] ptk     PTK buffer
 * @param [in]  length  Output/PTK length
 */
static void compute_ptk(uint8_t *pmk,
                        uint8_t *anonce, uint8_t *aa,
                        uint8_t *snonce, uint8_t *sa,
                        uint8_t *ptk, uint32_t length)
{
  uint8_t concatenation[128];
  uint32_t position = 0;

  /* Get min */
  if(memcmp(sa, aa, IEEE80211_ADDR_LEN) > 0)
    memcpy(&concatenation[position], aa, IEEE80211_ADDR_LEN);
  else
    memcpy(&concatenation[position], sa, IEEE80211_ADDR_LEN);
  position += IEEE80211_ADDR_LEN;

  /* Get max */
  if(memcmp(sa, aa, IEEE80211_ADDR_LEN) > 0)
    memcpy(&concatenation[position], sa, IEEE80211_ADDR_LEN);
  else
    memcpy(&concatenation[position], aa, IEEE80211_ADDR_LEN);
  position += IEEE80211_ADDR_LEN;

  /* Get min */
  if(memcmp(snonce, anonce, EAPOL_NONCE_LENGTH) > 0)
    memcpy(&concatenation[position], anonce, EAPOL_NONCE_LENGTH);
  else
    memcpy(&concatenation[position], snonce, EAPOL_NONCE_LENGTH);
  position += EAPOL_NONCE_LENGTH;

  /* Get max */
  if(memcmp(snonce, anonce, EAPOL_NONCE_LENGTH) > 0)
    memcpy(&concatenation[position], snonce, EAPOL_NONCE_LENGTH);
  else
    memcpy(&concatenation[position], anonce, EAPOL_NONCE_LENGTH);
  position += EAPOL_NONCE_LENGTH;

#ifdef WPA3
  if(ieee80211_sae_active)
  {
    /* KCK, KEK and TK, derived with SHA-256 */
    sha256_kdf(ptk, 48, pmk, EAPOL_MASTER_KEY_LENGTH,
               "Pairwise key expansion", concatenation, position);
    return;
  }
#endif
  prf(pmk, EAPOL_MASTER_KEY_LENGTH,
      ptk_prefix, sizeof(ptk_prefix),
      concatenation, position,
      ptk, length);
}

const uint8_t eapol_llc[LLC_LENGTH] =
  { 0xaa, 0xaa, 0x03, 0x00, 0x00, 0x00, 0x88, 0x8e };

/* The handshake below is ours (2026): Violet's trusted the frame's lengths, had
 * no AES, never read WPA2's group key and moved its replay counter on forged
 * frames. test/test_wpa.py exercises it. */

#define HEADER offsetof(struct eapol_frame, key_frame.key_data) /* LLC included */
#define BODY (HEADER - LLC_LENGTH - 4) /* key frame up to its data */
#define KEY_DATA_MAX 512
_Static_assert(HEADER == 107 && sizeof(struct eapol_frame) == 131, "frame layout");
static uint8_t key_data[KEY_DATA_MAX]; /* the decrypted key data */

/* the element we announced at association; message 2 must repeat it exactly */
static const uint8_t wpa_ie[] = {
  0xdd, 0x16, 0x00, 0x50, 0xf2, 0x01, 0x01, 0x00,
  0x00, 0x50, 0xf2, 0x00, /* group cipher at 11 */
  0x01, 0x00, 0x00, 0x50, 0xf2, 0x00, /* pairwise cipher at 17 */
  0x01, 0x00, 0x00, 0x50, 0xf2, IEEE80211_AUTH_PSK
};
static const uint8_t wpa2_ie[] = {
  0x30, 0x14, 0x01, 0x00,
  0x00, 0x0f, 0xac, 0x00, /* group cipher at 7 */
  0x01, 0x00, 0x00, 0x0f, 0xac, 0x00, /* pairwise cipher at 13 */
  0x01, 0x00, 0x00, 0x0f, 0xac, IEEE80211_AUTH_PSK, 0x00, 0x00
};

eapol_state_t eapol_state;
static uint8_t pmk[EAPOL_MASTER_KEY_LENGTH];
static uint8_t replay_active;
static uint8_t replay_counter[EAPOL_RPC_LENGTH]; /* of the last frame whose MIC held */
static uint8_t anonce[EAPOL_NONCE_LENGTH];
static uint8_t snonce[EAPOL_NONCE_LENGTH];

union ptk
{
  struct
  {
    uint8_t kck[16];  /* key confirmation: the MICs */
    uint8_t kek[16];  /* key encryption: the group key */
    uint8_t tk[16];   /* the data */
    struct
    {
      uint8_t rx[8];  /* TKIP only */
      uint8_t tx[8];
    } mick;
  } s;
  uint8_t b[64];
};
/* in use, and the one being negotiated until message 3 proves the AP has it */
static union ptk ptk, ptk_next;
static uint8_t ptk_pending;
static union
{
  struct
  {
    uint8_t ek[16];
    struct
    {
      uint8_t rx[8];
      uint8_t tx[8];
    } mick;
  } s;
  uint8_t b[32];
} gtk;
static uint8_t gtk_index; /* 0: none installed */
uint8_t ptk_tsc[EAPOL_TSC_LENGTH];

void eapol_init(void)
{
  eapol_state = EAPOL_S_MSG1;
  replay_active = 0;
  ptk_pending = 0;
  gtk_index = 0;
  memcpy(pmk, ieee80211_key, EAPOL_MASTER_KEY_LENGTH);
}

static int same(const uint8_t *a, const uint8_t *b, uint32_t n)
{
  uint8_t diff = 0;
  while(n--)
    diff |= *a++ ^ *b++;
  return !diff;
}

/* 0 is "as the key management says": AES-CMAC with WPA3 */
static uint8_t expected_version(void)
{
  if(ieee80211_sae_active)
    return 0;
  return (ieee80211_encryption&0x0F) == IEEE80211_CIPHER_CCMP ? 2 : 1;
}

static void compute_mic(const uint8_t *kck, uint8_t version,
                        const uint8_t *data, uint32_t length, uint8_t *out)
{
  uint8_t digest[20];
#ifdef WPA3
  if(version == 0)
  {
    aes_cmac(out, kck, data, length);
    return;
  }
#endif
  if(version == 2)
    hmac_sha1(kck, EAPOL_MICK_LENGTH, data, length, digest);
  else
    hmac_md5(kck, EAPOL_MICK_LENGTH, data, length, digest);
  memcpy(out, digest, EAPOL_KEYMIC_LENGTH);
}

/* eapol_input has checked that body_length fits in the frame */
static int mic_ok(struct eapol_frame *fr, const uint8_t *kck)
{
  uint8_t got[EAPOL_KEYMIC_LENGTH], want[EAPOL_KEYMIC_LENGTH];
  memcpy(got, fr->key_frame.key_mic, EAPOL_KEYMIC_LENGTH);
  memset(fr->key_frame.key_mic, 0, EAPOL_KEYMIC_LENGTH);
  compute_mic(kck, fr->key_frame.key_info.key_desc_ver, &fr->protocol_version,
              ((fr->body_length[0] << 8)|fr->body_length[1])+4, want);
  return same(got, want, EAPOL_KEYMIC_LENGTH);
}

/* our answer to `in`: the same counter and descriptor, a MIC, `length` bytes of data */
static void reply(const struct eapol_frame *in, const uint8_t *kck,
                  uint8_t pairwise, uint8_t secure, const uint8_t *nonce,
                  const uint8_t *data, uint16_t length)
{
  struct { struct eapol_frame f; uint8_t more[4]; } buffer;
#define out buffer.f

  memset(&buffer, 0, sizeof(buffer));
  memcpy(out.llc, eapol_llc, LLC_LENGTH);
  out.protocol_version = EAPOL_VERSION;
  out.packet_type = EAPOL_TYPE_KEY;
  out.body_length[1] = BODY + length;
  out.key_frame.descriptor_type = in->key_frame.descriptor_type;
  out.key_frame.key_info.key_desc_ver = in->key_frame.key_info.key_desc_ver;
  out.key_frame.key_info.key_type = pairwise;
  out.key_frame.key_info.key_index = pairwise ? 0 : in->key_frame.key_info.key_index;
  out.key_frame.key_info.key_mic = 1;
  out.key_frame.key_info.secure = secure;
  memcpy(out.key_frame.replay_counter, in->key_frame.replay_counter, EAPOL_RPC_LENGTH);
  if(nonce)
    memcpy(out.key_frame.key_nonce, nonce, EAPOL_NONCE_LENGTH);
  out.key_frame.key_data_length[1] = length;
  if(length)
    memcpy((uint8_t *)&buffer + HEADER, data, length); /* at most 28 */
  compute_mic(kck, out.key_frame.key_info.key_desc_ver, &out.protocol_version,
              4 + BODY + length, out.key_frame.key_mic);
  rt2501_send((uint8_t *)&out, HEADER + length, ieee80211_assoc_mac, 1, 1);
#undef out
}

/* the key data of `fr` in clear, or -1. WPA2 wraps it with AES, older with RC4 */
static int32_t decrypt_key_data(const struct eapol_frame *fr, uint8_t *out)
{
  const uint8_t *in = (const uint8_t *)fr + HEADER;
  uint32_t length = (fr->key_frame.key_data_length[0] << 8)|fr->key_frame.key_data_length[1];

  if(length > KEY_DATA_MAX)
    return -1;
  if(fr->key_frame.key_info.key_desc_ver != 1)
    return key_unwrap(ptk.s.kek, in, length, out) ? -1 : (int32_t)length - 8;
  struct rc4_context rc4;
  uint8_t key[32];
  uint32_t i;
  memcpy(key, fr->key_frame.key_iv, EAPOL_KEYIV_LENGTH);
  memcpy(key+EAPOL_KEYIV_LENGTH, ptk.s.kek, 16);
  rc4_init(&rc4, key, 32);
  for(i=0;i<256;i++)
    rc4_byte(&rc4); /* discard first 256 bytes */
  rc4_cipher(&rc4, out, in, length);
  return length;
}

/* WPA2 sends the group keys as elements of the key data */
static const uint8_t *find_kde(const uint8_t *p, uint32_t n, uint8_t type, uint32_t *length)
{
  while(n >= 2 && p[1] && (uint32_t)p[1] + 2 <= n)
  {
    if(p[0] == 0xdd && p[1] > 4 && p[2] == 0x00 && p[3] == 0x0f && p[4] == 0xac && p[5] == type)
    {
      *length = p[1] - 4;
      return p + 6;
    }
    n -= p[1] + 2;
    p += p[1] + 2;
  }
  return NULL;
}

/* the group key element: key index, a reserved byte, the key */
static const uint8_t *find_gtk(const uint8_t *p, uint32_t n, uint32_t *length, uint8_t *index)
{
  const uint8_t *kde = find_kde(p, n, 1, length);

  if(!kde || *length <= 2)
    return NULL;
  *index = kde[0] & 3;
  *length -= 2;
  return kde + 2;
}

static void install_igtk(uint32_t n)
{
#ifdef WPA3
  uint32_t length;
  const uint8_t *kde = find_kde(key_data, n, 9, &length);
  if(ieee80211_sae_active && kde)
    wpa3_install_igtk(kde, length);
#else
  (void)n;
#endif
}

/* 0 if the key is unusable. Index 0 is the pairwise key's place in the chip. */
static int install_gtk(const uint8_t *key, uint32_t length, uint8_t index)
{
  uint8_t tkip = ieee80211_group_cipher == IEEE80211_CIPHER_TKIP;

  if(!key || length != (tkip ? 32 : 16) || index < 1 || index > 3)
    return 0;
  /* a repeated message must not reset the chip's counters for this key */
  if(index == gtk_index && same(gtk.b, key, length))
    return 1;
  memset(gtk.b, 0, sizeof(gtk.b));
  memcpy(gtk.b, key, length);
  gtk_index = index;
  rt2501_set_key(index, gtk.s.ek, gtk.s.mick.tx, gtk.s.mick.rx,
                 tkip ? RT2501_CIPHER_TKIP : RT2501_CIPHER_AES);
  return 1;
}

static void install_ptk(void)
{
  ptk = ptk_next;
  ptk_pending = 0;
  rt2501_set_key(0, ptk.s.tk, ptk.s.mick.tx, ptk.s.mick.rx,
                 (ieee80211_encryption&0x0F) == IEEE80211_CIPHER_CCMP ?
                   RT2501_CIPHER_AES : RT2501_CIPHER_TKIP);
  memset(ptk_tsc, 0, EAPOL_TSC_LENGTH);
  ptk_tsc[0] = 1; /* the AP refuses packet number 0 */
}

/* message 1: nothing proves who sent it, so it changes no key in use */
static void eapol_input_msg1(struct eapol_frame *fr)
{
  uint8_t ie[sizeof(wpa_ie) + 4];
  uint8_t ptk_buffer[80];
  uint16_t ie_size;

  /* WPA access points do not say which cipher when we scan: learn it here */
  if((ieee80211_encryption&0x0F) == 0)
    ieee80211_encryption |= fr->key_frame.key_info.key_desc_ver == 2 ?
                              IEEE80211_CIPHER_CCMP : IEEE80211_CIPHER_TKIP;

  memcpy(anonce, fr->key_frame.key_nonce, EAPOL_NONCE_LENGTH);
  randbuffer(snonce, EAPOL_NONCE_LENGTH);
  compute_ptk(pmk, anonce, ieee80211_assoc_mac, snonce, rt2501_mac,
              ptk_buffer, EAPOL_PTK_LENGTH);
  memcpy(ptk_next.b, ptk_buffer, EAPOL_PTK_LENGTH);
  ptk_pending = 1;

  if((ieee80211_encryption&0xF0) == IEEE80211_CRYPT_WPA2)
  {
    ie_size = sizeof(wpa2_ie);
    memcpy(ie, wpa2_ie, ie_size);
    ie[7] = ieee80211_group_cipher;
    ie[13] = ieee80211_encryption&0x0F;
#ifdef WPA3
    if(ieee80211_sae_active)
    {
      ie[19] = WPA3_AKM_SAE;
      ie[20] = 0x80; /* as in the association request */
      if(ieee80211_sae_h2e)
      {
        ie[ie_size++] = 244;
        ie[ie_size++] = 1;
        ie[ie_size++] = 0x20;
      }
    }
#endif
  }
  else
  {
    ie_size = sizeof(wpa_ie);
    memcpy(ie, wpa_ie, ie_size);
    ie[11] = ieee80211_group_cipher;
    ie[17] = ieee80211_encryption&0x0F;
  }
  reply(fr, ptk_next.s.kck, 1, 0, snonce, ie, ie_size);
  if(eapol_state == EAPOL_S_MSG1)
    eapol_state = EAPOL_S_MSG3;
}

/* message 3: returns 1 if its MIC holds */
static int eapol_input_msg3(struct eapol_frame *fr)
{
  uint8_t wpa2 = fr->key_frame.descriptor_type == EAPOL_DTYPE_WPA2KEY;
  uint8_t fresh = ptk_pending;
  const uint8_t *group = NULL;
  uint32_t group_length = 0;
  uint8_t index = 0;
  int32_t n = 0;
  eapol_state_t state = eapol_state;

  if(state == EAPOL_S_MSG1)
    return 0;
  if(memcmp(fr->key_frame.key_nonce, anonce, EAPOL_NONCE_LENGTH) != 0)
    return 0;
  if(!mic_ok(fr, fresh ? ptk_next.s.kck : ptk.s.kck))
    return 0;

  if(wpa2)
  {
    /* wrapped under the key being negotiated */
    union ptk previous = ptk;
    if(fresh)
      ptk = ptk_next;
    n = decrypt_key_data(fr, key_data);
    ptk = previous;
    if(n < 0)
      return 0;
    /* shortcut: the AP's RSN element here is not compared with its beacon's,
     * add that with WPA3, where a forced downgrade starts to matter */
    group = find_gtk(key_data, n, &group_length, &index);
    if(!group)
      return 0;
  }

  /* message 4 goes out before the new key: in clear the first time, and again
   * in clear when the AP repeats message 3 because it missed it */
  if(!fresh)
    eapol_state = EAPOL_S_MSG3;
  reply(fr, fresh ? ptk_next.s.kck : ptk.s.kck, 1, wpa2, NULL, NULL, 0);
  eapol_state = state;

  if(fresh)
  {
    install_ptk(); /* once: reinstalling would restart the packet numbers (KRACK) */
    eapol_state = wpa2 ? EAPOL_S_RUN : EAPOL_S_GROUP;
  }
  if(wpa2)
  {
    install_gtk(group, group_length, index);
    install_igtk(n);
  }
#ifdef WPA3
  if(ieee80211_sae_active)
    wpa3_connected();
#endif
  ieee80211_state = IEEE80211_S_RUN;
  ieee80211_timeout = IEEE80211_RUN_TIMEOUT;
  return 1;
}

/* the group key, after WPA's pairwise handshake and at every renewal */
static int eapol_input_group_msg1(struct eapol_frame *fr)
{
  const uint8_t *group = key_data;
  uint32_t group_length;
  uint8_t index = fr->key_frame.key_info.key_index;

  if(eapol_state != EAPOL_S_GROUP && eapol_state != EAPOL_S_RUN)
    return 0;
  if(!mic_ok(fr, ptk.s.kck))
    return 0;
  int32_t n = decrypt_key_data(fr, key_data);
  if(n < 0)
    return 0;
  group_length = n;
  if(fr->key_frame.descriptor_type == EAPOL_DTYPE_WPA2KEY)
    group = find_gtk(key_data, n, &group_length, &index);
  if(!install_gtk(group, group_length, index))
    return 0;
  if(fr->key_frame.descriptor_type == EAPOL_DTYPE_WPA2KEY)
    install_igtk(n);
  reply(fr, ptk.s.kck, 0, 1, NULL, NULL, 0);
  eapol_state = EAPOL_S_RUN;
  ieee80211_state = IEEE80211_S_RUN;
  ieee80211_timeout = IEEE80211_RUN_TIMEOUT;
  return 1;
}

/* a frame anybody nearby can forge: check every length before reading */
void eapol_input(uint8_t *frame, uint32_t length)
{
  struct eapol_frame *fr = (struct eapol_frame *)frame;
  struct eapol_key_info info;
  uint32_t body, data;
  int good = 0;

  if((ieee80211_encryption&0xF0) != IEEE80211_CRYPT_WPA &&
     (ieee80211_encryption&0xF0) != IEEE80211_CRYPT_WPA2)
    return;
  if(length < HEADER || fr->packet_type != EAPOL_TYPE_KEY ||
     fr->protocol_version < 1 || fr->protocol_version > 3)
    return;
  body = (fr->body_length[0] << 8)|fr->body_length[1];
  data = (fr->key_frame.key_data_length[0] << 8)|fr->key_frame.key_data_length[1];
  if(body < BODY || body > length - LLC_LENGTH - 4 || data > body - BODY)
    return;
  if(fr->key_frame.descriptor_type != EAPOL_DTYPE_WPAKEY &&
     fr->key_frame.descriptor_type != EAPOL_DTYPE_WPA2KEY)
    return;
  info = fr->key_frame.key_info;
  if(info.key_desc_ver > 2 || (info.key_desc_ver == 0) != !!ieee80211_sae_active)
    return;
  if((ieee80211_encryption&0x0F) && info.key_desc_ver != expected_version())
    return;
  if(!info.key_ack || info.error || info.request)
    return;
  if(replay_active &&
     memcmp(fr->key_frame.replay_counter, replay_counter, EAPOL_RPC_LENGTH) <= 0)
    return;

  if(info.key_type && !info.key_mic && !info.secure)
    eapol_input_msg1(fr);
  else if(info.key_type && info.key_mic)
    good = eapol_input_msg3(fr);
  else if(!info.key_type && info.key_mic && info.secure)
    good = eapol_input_group_msg1(fr);

  if(good)
  {
    memcpy(replay_counter, fr->key_frame.replay_counter, EAPOL_RPC_LENGTH);
    replay_active = 1;
  }
}
