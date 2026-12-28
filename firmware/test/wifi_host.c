/* Violet's Wi-Fi stack (ieee80211.c, eapol.c) on the PC, USB and radio chip
 * replaced, so that test_wpa.py can play the access point.
 *
 * One command per line on stdin, bytes in hex:
 *   beacon <frame>                      heard during the next scan
 *   scan <ssid>                         -> ap <crypt> <rateset> <channel> <mac>
 *   auth <ssid> <mac> <crypt> <rateset> <key>
 *   rx <frame>                          an 802.11 frame from the radio
 *   send <mac> <payload>                the application sends
 *   timer
 *   password <passphrase>              what the setup page would have saved
 * Outputs: tx <cipher> <frame>, key <index> <cipher> <key> <txmic> <rxmic>,
 * data <payload>, then "ok <state> <eapol state> <crypt>". */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "ml674061.h"
#include "common.h"
#include "usb/hcdmem.h"
#include "usb/hcd.h"
#include "usb/usbh.h"
#include "usb/rt2501usb.h"
#include "usb/rt2501usb_hw.h"
#include "usb/rt2501usb_buffer.h"
#include "net/ieee80211.h"
#include "net/eapol.h"
#ifdef WPA3
#include "net/wpa3.h"
volatile uint32_t counter_timer;
#ifdef WPA3
const uint8_t host_noise[0x4000];
uint16_t adc_noise(void) { return (uint16_t)rand(); }
#endif
#endif

uint8_t rt2501_mac[IEEE80211_ADDR_LEN] = {0x00, 0x19, 0xdb, 0x01, 0x02, 0x03};
PDEVINFO rt2501_dev;
char dbg_buffer[DBG_BUFFER_LENGTH];

static void hex(const uint8_t *p, uint32_t n)
{
	if (!n)
		putchar('-');
	while (p && n--)
		printf("%02x", *p++);
}

void *hcd_malloc(uint32_t size, int8_t type, int32_t id) { (void)type; (void)id; return calloc(1, size); }
int8_t hcd_free(void *p) { free(p); return 0; }
void dump(uint8_t *p, int32_t n) { (void)p; (void)n; }
void set_led(uint32_t led, uint32_t color) { (void)led; (void)color; }
void usbhost_events(void) {}

static uint8_t beacon[2048];
static uint32_t beacon_len;

void DelayMs(uint16_t ms)
{
	(void)ms;
	if (beacon_len) { /* once, on the first channel scanned */
		uint32_t n = beacon_len;
		beacon_len = 0;
		ieee80211_input(beacon, n, -40);
	}
}

void rt2501_make_tx_descriptor(PTXD_STRUC txd, uint8_t cipher, uint8_t table, uint8_t index,
	uint8_t ack, uint8_t fragment, uint8_t ts, uint8_t retry, uint8_t ifs,
	uint32_t rate, uint32_t length, uint8_t queue, uint8_t id)
{
	(void)table; (void)index; (void)ack; (void)fragment; (void)ts; (void)retry;
	(void)ifs; (void)rate; (void)queue; (void)id;
	memset(txd, 0, sizeof *txd);
	txd->CipherAlg = cipher;
	txd->DataByteCnt = length;
}

int8_t rt2501_tx(void *p, uint32_t length)
{
	TXD_STRUC *txd = p;
	printf("tx %u ", (unsigned)txd->CipherAlg);
	hex((uint8_t *)p + sizeof *txd, length - sizeof *txd);
	putchar('\n');
	/* rt2501_send hands its buffer over to the driver; scan frees its own */
	return 1;
}

int32_t rt2501_set_key(uint8_t index, uint8_t *key, uint8_t *txmic, uint8_t *rxmic, uint8_t cipher)
{
	uint32_t n = cipher == RT2501_CIPHER_WEP64 ? 5 : cipher == RT2501_CIPHER_WEP128 ? 13 : 16;
	printf("key %u %u ", index, cipher);
	hex(key, key ? n : 0);
	putchar(' ');
	hex(txmic, txmic ? 8 : 0);
	putchar(' ');
	hex(rxmic, rxmic ? 8 : 0);
	putchar('\n');
	return 1;
}

uint8_t rt2501_beacon(void *p, uint32_t n) { (void)p; (void)n; return 1; }
uint8_t rt2501_set_bssid(const uint8_t *b) { (void)b; return 1; }
void rt2501_switch_channel(uint8_t c) { (void)c; }
uint8_t rt2501_write(PDEVINFO d, uint16_t reg, uint32_t v) { (void)d; (void)reg; (void)v; return 1; }
uint16_t rt2501_txtime(uint32_t len, uint8_t rate) { (void)len; (void)rate; return 0; }

static void scanned(struct rt2501_scan_result *r, void *p)
{
	(void)p;
	printf("ap %u %u %u ", r->encryption, r->rateset, r->channel);
	hex(r->mac, 6);
	putchar('\n');
}

static uint32_t unhex(const char *s, uint8_t *out, uint32_t cap)
{
	uint32_t n = 0;
	unsigned v;
	while (n < cap && sscanf(s + 2 * n, "%2x", &v) == 1)
		out[n++] = (uint8_t)v;
	return n;
}

int main(void)
{
	static char line[8192], a[4096], b[4096], c[256];
	uint8_t x[2048], mac[6], key[64];
	unsigned crypt, rateset;

	rt2501buffer_init();
	ieee80211_init();
	while (fgets(line, sizeof line, stdin)) {
		struct rt2501buffer *r;

		if (sscanf(line, "beacon %4095s", a) == 1) {
			beacon_len = unhex(a, beacon, sizeof beacon);
		} else if (sscanf(line, "scan %4095s", a) == 1) {
			b[unhex(a, (uint8_t *)b, 32)] = 0;
			rt2501_scan((uint8_t *)b, scanned, NULL);
		} else if (sscanf(line, "auth %4095s %4095s %u %u %255s", a, b, &crypt, &rateset, c) == 5) {
			static uint8_t ssid[33];
			memset(ssid, 0, sizeof ssid);
			unhex(a, ssid, 32);
			unhex(b, mac, 6);
			memset(key, 0, sizeof key);
			unhex(c, key, sizeof key);
			rt2501_auth(ssid, mac, mac, 6, (uint16_t)rateset, 0, (uint8_t)crypt, key);
		} else if (sscanf(line, "rx %4095s", a) == 1) {
			/* a buffer of the exact size, so that ASan sees any overrun */
			uint32_t n = unhex(a, x, sizeof x);
			uint8_t *frame = malloc(n ? n : 1);
			memcpy(frame, x, n);
			ieee80211_input(frame, n, -40);
			free(frame);
		} else if (sscanf(line, "send %4095s %4095s", a, b) == 2) {
			unhex(a, mac, 6);
			rt2501_send(x, unhex(b, x, sizeof x), mac, 0, 0);
#ifdef WPA3
		} else if (sscanf(line, "password %4095s", a) == 1) {
			b[unhex(a, (uint8_t *)b, 64)] = 0;
			ieee80211_sae_password((uint8_t *)b);
#endif
		} else if (!strncmp(line, "timer", 5)) {
			ieee80211_timer();
		}
		while ((r = rt2501_receive())) {
			printf("data ");
			hex(r->data, r->length);
			putchar('\n');
			hcd_free(r);
		}
		printf("ok %d %d %u\n", (int)ieee80211_state, (int)eapol_state, ieee80211_encryption);
		fflush(stdout);
	}
	return 0;
}
