/* Random and damaged frames into the stack, in every state, under the address
 * and undefined-behaviour sanitizers. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../net.h"

static const uint8_t mac[6] = { 2, 0, 0, 0, 0, 1 }, srv[6] = { 2, 0, 0, 0, 0, 2 };
static uint8_t last[1280], body[4096], request[513];
static uint32_t last_len;
static void send(const uint8_t d[6], const uint8_t *f, uint32_t n) { (void)d; memcpy(last, f, n); last_len = n; }

static uint32_t r(void) { static uint32_t x = 1; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x; }

static void put32(uint8_t *p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static uint32_t get32(const uint8_t *p) { return (uint32_t)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]; }
static void cksum(uint8_t *at, const uint8_t *p, uint32_t n, uint32_t s)
{
	at[0] = at[1] = 0;
	for (uint32_t i = 0; i < n; i++) s += i & 1 ? p[i] : p[i] << 8;
	while (s >> 16) s = (s & 0xFFFF) + (s >> 16);
	s = ~s;
	at[0] = s >> 8; at[1] = s;
}

/* A plausible frame for the current state, with correct checksums so that the
 * damage done to it reaches the parsers behind them. */
static uint32_t frame(uint8_t *f)
{
	static const uint8_t snap[6] = { 0xAA, 0xAA, 3 };
	uint32_t n = 0, kind = r() % 3;
	uint8_t *ip = f + 8, *p = ip + 20;

	memset(f, 0, 2000);
	memcpy(f, snap, 6);
	if (kind == 0) { /* ARP reply */
		f[6] = 8; f[7] = 6;
		uint8_t a[8] = { 0, 1, 8, 0, 6, 4, 0, (uint8_t)(1 + r() % 2) };
		memcpy(ip, a, 8);
		memcpy(ip + 8, srv, 6);
		put32(ip + 14, 0x0A000001);
		put32(ip + 24, net_ip());
		return 8 + 28;
	}
	f[6] = 8;
	ip[0] = 0x45; ip[8] = 64;
	put32(ip + 12, 0x0A000001);
	put32(ip + 16, net_ip() ? net_ip() : 0xFFFFFFFF);
	if (kind == 1) { /* DHCP offer or ack */
		ip[9] = 17;
		uint8_t *d = p + 8;
		p[1] = 67; p[3] = 68;
		d[0] = 2;
		if (last_len > 40 + 28) {
			memcpy(d + 4, last + 8 + 28 + 4, 4);
			memcpy(d + 28, mac, 6);
		}
		put32(d + 16, 0x0A000002);
		put32(d + 236, 0x63825363);
		uint8_t o[] = { 53, 1, (uint8_t)(r() % 2 ? 2 : 5), 1, 4, 255, 255, 255, 0,
		                54, 4, 10, 0, 0, 1, 3, 4, 10, 0, 0, 1, 255 };
		memcpy(d + 240, o, sizeof o);
		n = 8 + 240 + sizeof o;
		p[4] = n >> 8; p[5] = n;
	} else { /* TCP from the server, following what was last sent */
		ip[9] = 6;
		uint8_t *t = last + 8 + 20;
		static uint32_t seq;
		p[0] = t[2]; p[1] = t[3]; p[2] = t[0]; p[3] = t[1];
		uint32_t flags = (t[13] & 2) ? 0x12 : (r() % 8 == 0 ? 0x11 : 0x10);
		if (flags == 0x12) seq = r();
		put32(p + 4, (t[13] & 2) ? seq : get32(t + 8) + (r() % 10 == 0 ? r() % 100 : 0));
		put32(p + 8, get32(t + 4) + ((t[13] & 2) ? 1 : 0));
		p[12] = 0x50; p[13] = flags;
		uint32_t len = 0;
		if (!(t[13] & 2) && r() % 2) {
			char head[128];
			len = (uint32_t)snprintf(head, sizeof head,
				"HTTP/1.0 200 OK\r\nContent-Length: %u\r\n\r\nxx", r() % 2 ? r() % 5000 : r());
			memcpy(p + 20, head, len);
			if (r() % 3 == 0)
				for (len = r() % 1400, n = 0; n < len; n++) p[20 + n] = r();
		}
		n = 20 + len;
	}
	ip[2] = (20 + n) >> 8; ip[3] = 20 + n;
	cksum(ip + 10, ip, 20, 0);
	if (ip[9] == 6) {
		uint32_t s = 6 + n;
		for (int i = 12; i < 20; i += 2) s += ip[i] << 8 | ip[i + 1];
		cksum(p + 16, p, n, s);
	}
	return 8 + 20 + n;
}

int main(void)
{
	static uint8_t f[2000];
	unsigned long done = 0, ips = 0;

	for (int run = 0; run < 20000; run++) {
		uint32_t now = 1;
		net_init(mac, send, r());
		last_len = 0;
		int asked = 0;
		for (int i = 0; i < 300; i++) {
			net_poll(now += r() % 300);
			if (net_ip() && !asked) {
				net_get(0x0A000001, 80, "/fw.bin", body, sizeof body);
				asked = 1;
				ips++;
			}
			uint32_t n = frame(f), got;
			if (r() % 6 == 0) /* damage it */
				for (int k = r() % 8; k >= 0; k--) f[r() % n] = r();
			if (r() % 10 == 0) n = r() % (n + 1);
			uint8_t *exact = malloc(n ? n : 1); /* so that over-reads are caught */
			memcpy(exact, f, n);
			net_input(exact, n, srv, now);
			free(exact);
			if (asked && net_get_result(&got) == 1) { done++; break; }
		}
	}
	/* the setup page: requests whole, split, repeated and damaged */
	unsigned long saved = 0;
	for (int run = 0; run < 20000; run++) {
		static const char *const parts[] = {
			"GET / HTTP/1.1\r\n\r\n", "POST / HTTP/1.1\r\nContent-Length: ", "28", "\r\n\r\n",
			"s=a&t=0&p=&u=1.2.3.4", "%41&%", "&s=&u=", "99999999999",
			"POST / HTTP/1.1\r\nContent-Length: 28\r\n\r\ns=a&t=0&p=&u=1.2.3.4%2Fvl" };
		struct settings set;
		uint32_t seq = r();
		net_init(mac, send, r());
		net_portal(request, sizeof request - 1);
		for (int i = 0; i < 20; i++) {
			memset(f, 0, sizeof f);
			memcpy(f, "\xaa\xaa\x03\0\0\0\x08\0", 8);
			uint8_t *ip = f + 8, *p = ip + 20;
			const char *part = parts[r() % 9];
			uint32_t len = r() % 8 ? strlen(part) : r() % 700, n, s;
			for (n = 0; n < len; n++) p[20 + n] = (uint8_t)(n < strlen(part) ? (uint32_t)part[n] : r());
			ip[0] = 0x45; ip[9] = 6;
			put32(ip + 12, 0xC0A80102);
			put32(ip + 16, 0xC0A80101);
			ip[2] = (40 + len) >> 8; ip[3] = 40 + len;
			p[1] = 1 + r() % 2; p[3] = 80;
			if (r() % 6 == 0) seq -= len; /* a repeat */
			put32(p + 4, seq);
			seq += len;
			p[12] = 0x50; p[13] = r() % 12 ? 0x18 : r();
			n = 48 + len;
			if (r() % 8 == 0)
				for (int k = r() % 4; k >= 0; k--) f[r() % n] = r();
			cksum(ip + 10, ip, 20, 0);
			s = 6 + 20 + len;
			for (int k = 12; k < 20; k += 2) s += ip[k] << 8 | ip[k + 1];
			cksum(p + 16, p, 20 + len, s);
			uint8_t *exact = malloc(n);
			memcpy(exact, f, n);
			net_input(exact, n, srv, 1);
			free(exact);
			if (net_portal_result(&set)) { saved++; break; }
		}
	}
	printf("ok: 20000 fuzzed visits of the setup page, %lu saved\n", saved);
	printf("ok: 20000 fuzzed sessions, %lu got an address, %lu downloads completed\n", ips, done);
	return ips > 1000 && done > 100 && saved > 100 ? 0 : 1;
}
