/* The rescue: join the Wi-Fi saved by the rabbit's setup page, fetch the signed
 * app from the server, check it, write it, restart. Its own setup page changes
 * those settings. */
#include <stdint.h>
#include <string.h>

#include "ml674061.h"
#include "common.h"
#include "irq.h"
#include "utils/mem.h"
#include "hal/led.h"
#include "hal/spi.h"
#include "usb/hcdmem.h"
#include "usb/hcd.h"
#include "usb/usbh.h"
#include "usb/usbctrl.h"
#include "usb/rt2501usb.h"

#include "net.h"
#include "update.h"
#include "portal.h"
#include "net/ieee80211.h"
#include "../boot/slots.h"
#include "pubkey.h" /* generated: update_pubkey[32] */

/* from Violet's main.c */
extern volatile uint32_t counter_timer;
extern void init_pll(void), init_io(void), wdt_start(void), timer_handler(void);
extern void __disable_interrupt(void), __enable_interrupt(void);
extern uint8_t rt2501_mac[6];
extern const struct flash_ops flash;

#define CONF ((const uint8_t *)0x1F000) /* layout: see README.md */
#define DOWNLOAD ((uint8_t *)0xD0040000)
#define WORK ((uint8_t *)0xD0060000)
#define RED 0xFF0000u
#define ORANGE 0xFF8000u
#define VIOLET 0x8000FFu
#define BLUE 0x0000FFu
#define GREEN 0x00FF00u

static void light(uint32_t color) { set_led(1, color); set_led(2, color); set_led(3, color); }

uint32_t rescue_ms(void) { return counter_timer; }

/* For the WPA nonce, in place of newlib's rand(), which drags in fprintf.
 * shortcut: seeded from the MAC and timer like the stock firmware, guessable;
 * the security step must give it a real entropy source. */
static uint32_t random_state = 1;
void srand(unsigned seed) { random_state = seed | 1; }
int rand(void)
{
	random_state ^= random_state << 13;
	random_state ^= random_state >> 17;
	random_state ^= random_state << 5;
	return (int)((random_state ^ counter_timer) & 0x7FFFFFFF);
}

/* The drivers print to a serial port that nobody reads: dropping it keeps the
 * C library's formatting code, several KB, out of the rescue (--wrap=sprintf). */
void dump(uint8_t *src, int32_t len) { (void)src; (void)len; }
int __wrap_sprintf(char *s, const char *format, ...);
int __wrap_sprintf(char *s, const char *format, ...) { (void)format; *s = 0; return 0; }

static void start_hardware(void)
{
	__disable_interrupt();
	init_pll();
	set_bit(PECLKCNT, 0x08000000);
	init_io();
	init_irq();
	setup_ext_sram_rom();
	init_uc_flash();
	wdt_start();
	put_hvalue(TMRLR, 0xF830); /* 1 ms at 32 MHz */
	put_value(TMEN, 0x01);

	IRQ_HANDLER_TABLE[INT_EXINT2] = usbctrl_interrupt;
	IRQ_HANDLER_TABLE[INT_SYSTEM_TIMER] = timer_handler;
	clr_hbit(EXIDM, IDM_IDM36 & IDM_IDMP36);
	set_hbit(EXIRQB, IRQB_IRQ36);
	set_wbit(EXILCB, ILC_ILC36 & ILC_INT_LV7);
	set_wbit(ILC0, ILC0_ILR0 & ILC0_INT_LV7);
	setup_malloc();
	__enable_interrupt();

	init_spi();
	init_led_rgb_driver();
}

static int start_radio(void)
{
	for (volatile uint8_t *a = (uint8_t *)ComRAMAddr; a < (uint8_t *)(ComRAMAddr + ComRAMSize); a++)
		*a = 0;
	usbctrl_host_driver_set(NULL, usbhost_interrupt);
	if (usbctrl_init(USB_HOST) != OK)
		return -1;
	put_value(FIQEN, 0x00);
	__enable_interrupt();
	if (usbhost_init() != OK)
		return -1;
	return rt2501_driver_install() == OK ? 0 : -1;
}

static void send(const uint8_t dst[6], const uint8_t *frame, uint32_t len)
{
	rt2501_send(frame, len, dst, 1, 1);
}

/* one turn: watchdog, USB, received frames, the driver's and our timers */
static void pump(void)
{
	static uint32_t last_timer;
	struct rt2501buffer *r;

	CLR_WDT;
	usbhost_events();
	while ((r = rt2501_receive())) {
		net_input(r->data, r->length, r->source_mac, rescue_ms());
		disable_ohci_irq();
		hcd_free(r);
		enable_ohci_irq();
		CLR_WDT;
	}
	if (rescue_ms() - last_timer >= 200) {
		last_timer = rescue_ms();
		rt2501_timer();
	}
}

static struct rt2501_scan_result found;
static int have_found;

static void scanned(struct rt2501_scan_result *r, void *unused)
{
	(void)unused;
	if (!strncmp((const char *)r->ssid, (const char *)CONF + 58, 32) &&
	    (!have_found || r->rssi > found.rssi)) {
		found = *r;
		have_found = 1;
	}
}

static int hex(int c) { return c <= '9' ? c - '0' : (c | 32) - 'a' + 10; }

/* 0 once associated: open, WEP, WPA or WPA2. */
__attribute__((noinline))
int rescue_join(void)
{
	static uint8_t key[64], ssid[33];
	static uint8_t tried_wpa;
	uint8_t crypt = CONF[91] & 0xF0, offered;
	uint32_t start = rescue_ms();

	memcpy(ssid, CONF + 58, 32);
	have_found = 0;
	while (rt2501_state() != RT2501_S_IDLE) {
		pump();
		if (rescue_ms() - start > 10000)
			return -1;
	}
	rt2501_scan(ssid, scanned, NULL);
	start = rescue_ms();
	while (rt2501_state() == RT2501_S_SCAN || rescue_ms() - start < 1000)
		pump();
	if (!have_found)
		return -1;

	memset(key, 0, sizeof key);
	offered = found.encryption & 0xF0;
	if (crypt == 0x20 || crypt == 0x40) {
		/* The scan knows the ciphers. Saved WPA on a box that shows WPA2: try
		 * WPA first, as the stock rabbit does, then WPA2. Never go downwards. */
		if (offered == 0x40 && (crypt == 0x40 || tried_wpa))
			crypt = found.encryption;
		else if (crypt == 0x40)
			return -1;
		tried_wpa = !tried_wpa;
		memcpy(key, CONF + 175, 32); /* the PMK, the same for both */
	} else if (crypt == 0x10) {
		/* 5 or 13 characters, or their hexadecimal form */
		uint32_t n = 0;
		while (n < 63 && CONF[92 + n])
			n++;
		if (n == 5 || n == 13)
			memcpy(key, CONF + 92, n);
		else if (n == 10 || n == 26)
			for (uint32_t i = 0; i < n / 2; i++)
				key[i] = (uint8_t)(hex(CONF[92 + 2 * i]) << 4 | hex(CONF[93 + 2 * i]));
	}
	rt2501_auth(ssid, found.mac, found.bssid, found.channel, found.rateset,
	            crypt == 0x10 ? CONF[90] : 0, crypt, key);
	start = rescue_ms();
	while (rt2501_state() != RT2501_S_CONNECTED) {
		pump();
		if (rescue_ms() - start > 20000)
			return -1;
	}
	return 0;
}

static uint32_t be32(const uint8_t *p)
{
	return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

static void wait_ms(uint32_t ms)
{
	for (uint32_t start = rescue_ms(); rescue_ms() - start < ms;)
		pump();
}

/* returns only on failure */
static void fetch_and_install(uint32_t ip, uint16_t port, const char *path)
{
	uint32_t start = rescue_ms(), len;
	int result;

	net_init(rt2501_mac, send, counter_timer * 31u + rt2501_mac[5]);
	if (!CONF[41])
		net_static(be32(CONF + 42), be32(CONF + 46), be32(CONF + 50));
	while (!net_ip()) {
		pump();
		net_poll(rescue_ms());
		if (rescue_ms() - start > 30000)
			return;
	}
	light(VIOLET);
	net_get(ip, port, path, DOWNLOAD, APP_MAX + 64);
	start = rescue_ms();
	while (!(result = net_get_result(&len))) {
		pump();
		net_poll(rescue_ms());
		if (rescue_ms() - start > 120000)
			return;
	}
	if (result != 1)
		return;
	light(GREEN);
	if (update_apply(DOWNLOAD, len, update_pubkey, WORK, &flash))
		return;
	__disable_interrupt();
	for (;;) /* the watchdog restarts the chip, and the guard takes over */
		;
}

/* from Violet's eapol.c */
extern void mypassword_to_pmk(const uint8_t *password, uint8_t *ssid, int32_t ssidlength, uint8_t *pmk);

/* The setup page, on an open network of the rabbit's own, "Nabaztag-xxxx".
 * Restarts once it has saved; returns after `ms` without a visitor's settings
 * (never if 0), so that a box slower to boot than the rabbit gets another go.
 * shortcut: anyone nearby can use it meanwhile. They cannot install code
 * (updates are signed), but they can point the rabbit elsewhere. */
static void setup_page(uint32_t ms)
{
	static struct settings s;
	static uint8_t ssid[] = "Nabaztag-0000", pmk[32];
	uint32_t start = rescue_ms();

	for (int i = 0; i < 4; i++)
		ssid[9 + i] = (uint8_t)"0123456789abcdef"[rt2501_mac[4 + i / 2] >> (i & 1 ? 0 : 4) & 15];
	light(BLUE);
	rt2501_setmode(IEEE80211_M_MASTER, ssid, 6);
	net_init(rt2501_mac, send, start);
	net_portal(DOWNLOAD, 4096);
	while (!net_portal_result(&s)) {
		pump();
		if (ms && rescue_ms() - start > ms) {
			rt2501_setmode(IEEE80211_M_MANAGED, NULL, 0);
			return;
		}
	}
	wait_ms(1000); /* let the answer leave */
	rt2501_setmode(IEEE80211_M_MANAGED, NULL, 0);
	light(GREEN);
	if (s.crypt & 0x60)
		mypassword_to_pmk((const uint8_t *)s.key, (uint8_t *)s.ssid, (int32_t)strlen(s.ssid), pmk);
	/* the whole sector is rewritten: keep what we do not know about.
	 * A power cut here loses the settings, and the page comes back. */
	memcpy(WORK, CONF, SECTOR);
	portal_apply(&s, pmk, WORK);
	if (!flash.erase((uint32_t)CONF))
		for (uint32_t i = 0; i < SECTOR; i += 4) {
			uint32_t w;
			memcpy(&w, WORK + i, 4);
			flash.program((uint32_t)CONF + i, w);
		}
	__disable_interrupt();
	for (;;) /* restart */
		;
}

int main(void)
{
	static char path[80];
	uint32_t ip;
	uint16_t port;

	start_hardware();
	light(ORANGE);
	if (start_radio()) {
		/* nothing to do without a radio */
		light(RED);
		for (;;)
			CLR_WDT;
	}
	for (uint32_t start = rescue_ms(); rt2501_state() != RT2501_S_IDLE && rescue_ms() - start < 10000;)
		pump();
	if (CONF[207] != 0x47 || server_parse((const char *)CONF, &ip, &port, path))
		setup_page(0);
	for (int failures = 0;;) {
		light(ORANGE);
		if (!rescue_join())
			fetch_and_install(ip, port, path);
		light(RED);
		wait_ms(5000);
		if (++failures == 5) { /* the network or the server may have changed */
			setup_page(5 * 60 * 1000);
			failures = 0;
		}
	}
}
