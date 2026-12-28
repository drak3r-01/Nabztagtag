#include <string.h>
#include "net.h"

#define LLC 8
#define MSS 1024u
#define RETRY_MS 1000u
#define TRIES 8

static uint8_t mac[6], peer_mac[6], out[1280];
static net_send_fn tx;
static uint32_t my_ip, netmask, gateway, rnd;

#define PORTAL_IP 0xC0A80101u /* 192.168.1.1 */
static struct {
	uint8_t *buf;
	uint32_t cap, len, next, from; /* the request being received */
	uint16_t port;
	int saved;
	struct settings settings;
} portal;

/* DHCP */
static struct { uint32_t xid, offered, server, at; int requesting; } dhcp;

/* TCP + HTTP */
enum { IDLE, ARP, SYN, OPEN, DONE, FAILED };
static struct {
	int state, tries;
	uint32_t server, hop, snd, rcv, at, cap, got, length;
	uint16_t port, sport;
	const char *path;
	uint8_t *body;
	char head[1024];
	uint32_t head_len;
	int in_body;
} c;

static uint16_t get16(const uint8_t *p) { return (uint16_t)(p[0] << 8 | p[1]); }
static uint32_t get32(const uint8_t *p) { return (uint32_t)get16(p) << 16 | get16(p + 2); }
static void put16(uint8_t *p, uint32_t v) { p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
static void put32(uint8_t *p, uint32_t v) { put16(p, v >> 16); put16(p + 2, v); }

static uint32_t sum(const uint8_t *p, uint32_t n, uint32_t s)
{
	for (; n > 1; p += 2, n -= 2)
		s += get16(p);
	if (n)
		s += (uint32_t)p[0] << 8;
	return s;
}
static uint16_t fold(uint32_t s)
{
	while (s >> 16)
		s = (s & 0xFFFF) + (s >> 16);
	return (uint16_t)~s;
}

static uint8_t *llc(uint16_t type)
{
	static const uint8_t snap[6] = { 0xAA, 0xAA, 0x03, 0, 0, 0 };

	memset(out, 0, sizeof out);
	memcpy(out, snap, 6);
	put16(out + 6, type);
	return out + LLC;
}

static void send_arp(int op, const uint8_t dst[6], const uint8_t tha[6], uint32_t tpa)
{
	static const uint8_t head[6] = { 0, 1, 8, 0, 6, 4 };
	uint8_t *a = llc(0x0806);

	memcpy(a, head, 6);
	put16(a + 6, (uint32_t)op);
	memcpy(a + 8, mac, 6);
	put32(a + 14, my_ip);
	memcpy(a + 18, tha, 6);
	put32(a + 24, tpa);
	tx(dst, out, LLC + 28);
}

/* the payload is already at out + LLC + 20 */
static void send_ip(uint8_t proto, uint32_t dst, const uint8_t dmac[6], uint32_t n)
{
	uint8_t *ip = out + LLC, *p = ip + 20;
	uint32_t src = my_ip;
	uint16_t ck;

	ip[0] = 0x45;
	put16(ip + 2, 20 + n);
	ip[6] = 0x40; /* don't fragment */
	ip[8] = 64;
	ip[9] = proto;
	put32(ip + 12, src);
	put32(ip + 16, dst);
	put16(ip + 10, fold(sum(ip, 20, 0)));
	ck = fold(sum(p, n, sum(ip + 12, 8, proto + n)));
	if (proto == 17)
		put16(p + 6, ck ? ck : 0xFFFF);
	else
		put16(p + 16, ck);
	tx(dmac, out, LLC + 20 + n);
}

static void send_dhcp(uint32_t now)
{
	static const uint8_t all[6] = { 255, 255, 255, 255, 255, 255 };
	uint8_t *u = llc(0x0800) + 20, *d = u + 8, *o = d + 240;

	d[0] = 1; d[1] = 1; d[2] = 6;
	put32(d + 4, dhcp.xid);
	d[10] = 0x80; /* reply by broadcast: we have no address yet */
	memcpy(d + 28, mac, 6);
	put32(d + 236, 0x63825363);
	*o++ = 53; *o++ = 1; *o++ = dhcp.requesting ? 3 : 1;
	if (dhcp.requesting) {
		*o++ = 50; *o++ = 4; put32(o, dhcp.offered); o += 4;
		*o++ = 54; *o++ = 4; put32(o, dhcp.server); o += 4;
	}
	*o++ = 55; *o++ = 2; *o++ = 1; *o++ = 3;
	*o++ = 255;
	uint32_t n = (uint32_t)(o - u);
	if (n < 308)
		n = 308; /* some servers drop short BOOTP messages */
	put16(u, 68);
	put16(u + 2, 67);
	put16(u + 4, n);
	send_ip(17, 0xFFFFFFFF, all, n);
	dhcp.at = now;
}

static void dhcp_input(const uint8_t *d, uint32_t n, uint32_t now)
{
	uint32_t mask = 0, gw = 0, server = 0;
	int type = 0;

	if (my_ip || n < 240 || d[0] != 2 || get32(d + 4) != dhcp.xid ||
	    memcmp(d + 28, mac, 6) || get32(d + 236) != 0x63825363)
		return;
	for (uint32_t i = 240; i < n && d[i] != 255;) {
		if (d[i] == 0) { i++; continue; }
		if (i + 2 > n || i + 2 + d[i + 1] > n)
			return;
		const uint8_t *v = d + i + 2;
		uint8_t len = d[i + 1];
		if (d[i] == 53 && len == 1) type = v[0];
		if (d[i] == 1 && len == 4) mask = get32(v);
		if (d[i] == 3 && len >= 4) gw = get32(v);
		if (d[i] == 54 && len == 4) server = get32(v);
		i += 2u + len;
	}
	uint32_t yours = get32(d + 16);
	if (type == 2 && !dhcp.requesting && yours && server) {
		dhcp.offered = yours;
		dhcp.server = server;
		dhcp.requesting = 1;
		send_dhcp(now);
	} else if (type == 5 && dhcp.requesting && yours == dhcp.offered) {
		my_ip = yours;
		netmask = mask ? mask : 0xFFFFFF00;
		gateway = gw;
	} else if (type == 6) {
		dhcp.requesting = 0;
	}
}

static void send_tcp(uint8_t flags, const char *data, uint32_t len)
{
	uint8_t *t = llc(0x0800) + 20;
	uint32_t hl = flags & 0x02 ? 24 : 20;

	put16(t, c.sport);
	put16(t + 2, c.port);
	put32(t + 4, c.snd);
	put32(t + 8, flags & 0x10 ? c.rcv : 0);
	t[12] = (uint8_t)(hl / 4 << 4);
	t[13] = flags;
	put16(t + 14, 2 * MSS);
	if (flags & 0x02) { /* MSS option */
		t[20] = 2; t[21] = 4; put16(t + 22, MSS);
	}
	if (len)
		memcpy(t + hl, data, len);
	send_ip(6, c.server, peer_mac, hl + len);
}

static uint32_t append(char *dst, uint32_t at, uint32_t cap, const char *s)
{
	while (*s && at < cap)
		dst[at++] = *s++;
	return at;
}

static void send_request(void)
{
	char req[256];
	uint32_t n = 0;

	n = append(req, n, sizeof req, "GET ");
	n = append(req, n, sizeof req, c.path);
	n = append(req, n, sizeof req, " HTTP/1.0\r\nHost: nabaztag\r\n\r\n");
	send_tcp(0x18, req, n);
}

static uint32_t request_len(void)
{
	return (uint32_t)(4 + strlen(c.path) + strlen(" HTTP/1.0\r\nHost: nabaztag\r\n\r\n"));
}

/* Returns 0 when the header block is acceptable and gives the body length. */
static int parse_head(void)
{
	const char *h = c.head, *end = h + c.head_len;

	if (c.head_len < 12 || memcmp(h, "HTTP/1.", 7) || memcmp(h + 8, " 200", 4))
		return -1;
	for (const char *p = h; p + 17 < end; p++) {
		static const char key[] = "\ncontent-length:";
		uint32_t i = 0;
		while (i < 16 && (p[i] | (p[i] >= 'A' && p[i] <= 'Z' ? 32 : 0)) == key[i])
			i++;
		if (i < 16)
			continue;
		uint32_t v = 0, digits = 0;
		for (p += 16; p < end && *p == ' '; p++)
			;
		for (; p < end && *p >= '0' && *p <= '9'; p++, digits++) {
			if (v > c.cap / 10)
				return -1;
			v = v * 10 + (uint32_t)(*p - '0');
		}
		if (!digits || !v || v > c.cap)
			return -1;
		c.length = v;
		return 0;
	}
	return -1;
}

static void deliver(const uint8_t *p, uint32_t n)
{
	while (n && !c.in_body) {
		if (c.head_len == sizeof c.head) {
			c.state = FAILED;
			return;
		}
		c.head[c.head_len++] = (char)*p++;
		n--;
		if (c.head_len >= 4 && !memcmp(c.head + c.head_len - 4, "\r\n\r\n", 4)) {
			if (parse_head()) {
				c.state = FAILED;
				return;
			}
			c.in_body = 1;
		}
	}
	if (n > c.length - c.got)
		n = c.length - c.got;
	if (n)
		memcpy(c.body + c.got, p, n);
	c.got += n;
	if (c.in_body && c.got == c.length)
		c.state = DONE;
}

static void tcp_input(const uint8_t *t, uint32_t n, uint32_t now)
{
	if ((c.state != SYN && c.state != OPEN) || n < 20 ||
	    get16(t) != c.port || get16(t + 2) != c.sport)
		return;
	uint32_t hl = (uint32_t)(t[12] >> 4) * 4, seq = get32(t + 4), ack = get32(t + 8);
	uint8_t flags = t[13];
	if (hl < 20 || hl > n)
		return;
	if (c.state == SYN) {
		if ((flags & 0x12) == 0x12 && ack == c.snd + 1) {
			c.snd++;
			c.rcv = seq + 1;
			c.state = OPEN;
			c.tries = 0;
			c.at = now;
			send_request(); /* carries the ACK */
		} else if ((flags & 0x04) && ack == c.snd + 1) {
			c.state = FAILED;
		}
		return;
	}
	if (flags & 0x04) {
		if (seq == c.rcv)
			c.state = FAILED;
		return;
	}
	const uint8_t *p = t + hl;
	uint32_t len = n - hl;
	int acked = (flags & 0x10) && ack == c.snd + request_len();
	if (seq != c.rcv) { /* lost or repeated: say where we are */
		if (len || (flags & 0x03))
			send_tcp(0x10, 0, 0);
		return;
	}
	if (len || (flags & 0x01)) {
		c.tries = 0;
		c.at = now;
	}
	c.rcv += len;
	deliver(p, len);
	if (flags & 0x01) {
		c.rcv++;
		if (c.state == OPEN)
			c.state = FAILED; /* closed before the whole body */
	}
	if (len || (flags & 0x01)) {
		uint32_t snd = c.snd;
		if (acked || c.got || c.head_len)
			c.snd += request_len();
		send_tcp(c.state == DONE ? 0x11 : 0x10, 0, 0);
		c.snd = snd;
	}
}

/* one address to hand out: the setup page has one visitor */
static void dhcp_serve(const uint8_t *d, uint32_t n)
{
	static const uint8_t all[6] = { 255, 255, 255, 255, 255, 255 };
	static const uint8_t lease[] = { 1, 4, 255, 255, 255, 0, 51, 4, 0, 0, 2, 88,
	                                 54, 4, 192, 168, 1, 1, 255 };
	int type = 0;

	if (n < 240 || d[0] != 1 || get32(d + 236) != 0x63825363)
		return;
	for (uint32_t i = 240; i + 2 < n && d[i] != 255;) {
		if (d[i] == 0) { i++; continue; }
		if (d[i] == 53)
			type = d[i + 2];
		i += 2u + d[i + 1];
	}
	if (type != 1 && type != 3)
		return;
	uint8_t *u = llc(0x0800) + 20, *r = u + 8;
	r[0] = 2; r[1] = 1; r[2] = 6;
	memcpy(r + 4, d + 4, 4); /* transaction */
	put32(r + 16, PORTAL_IP + 1);
	memcpy(r + 28, d + 28, 16);
	put32(r + 236, 0x63825363);
	r[240] = 53; r[241] = 1; r[242] = type == 1 ? 2 : 5;
	memcpy(r + 243, lease, sizeof lease);
	put16(u, 67);
	put16(u + 2, 68);
	put16(u + 4, 308);
	send_ip(17, 0xFFFFFFFF, all, 308);
}

/* A web server with no connection state: our sequence number is whatever the
 * visitor last acknowledged, a lost answer comes back when they repeat their
 * request. Only a request split over several segments is kept. */
static void serve(const uint8_t *t, uint32_t n, uint32_t from, const uint8_t src[6])
{
	uint32_t hl = (uint32_t)(t[12] >> 4) * 4, seq = get32(t + 4);
	uint8_t flags = t[13];

	if (hl < 20 || hl > n || (flags & 0x04))
		return;
	const uint8_t *p = t + hl;
	uint32_t len = n - hl;
	c.server = from;
	c.port = get16(t);
	c.sport = 80;
	c.snd = get32(t + 8);
	memcpy(peer_mac, src, 6);
	if (flags & 0x02) {
		c.snd = seq * 2654435761u;
		c.rcv = seq + 1;
		send_tcp(0x12, 0, 0);
		return;
	}
	c.rcv = seq + len + (flags & 1);
	if (!len) {
		if (flags & 0x01)
			send_tcp(0x10, 0, 0);
		return;
	}
	int ours = portal.len && portal.port == c.port && portal.from == from;
	if (ours && seq + len == portal.next) {
		/* a repeat: answer again below, or acknowledge again */
	} else if (ours && seq == portal.next && len < portal.cap - portal.len) {
		memcpy(portal.buf + portal.len, p, len);
		portal.len += len;
		portal.next += len;
	} else if (!ours && len < portal.cap && (!memcmp(p, "GET ", len < 4 ? len : 4) ||
	                                         !memcmp(p, "POST ", len < 5 ? len : 5))) {
		memcpy(portal.buf, p, len);
		portal.len = len;
		portal.port = c.port;
		portal.from = from;
		portal.next = seq + len;
	} else {
		return;
	}
	c.rcv = portal.next;
	portal.buf[portal.len] = 0;
	const char *req = (const char *)portal.buf, *body = 0;
	for (uint32_t i = 0; !body && i + 4 <= portal.len; i++) /* strstr costs 1.4 KB */
		if (!memcmp(req + i, "\r\n\r\n", 4))
			body = req + i + 4;
	uint32_t want = 0;
	if (body && !strncmp(req, "POST ", 5)) {
		const char *h = req;
		while (h < body) { /* Content-Length, in any capitals */
			static const char key[] = "\ncontent-length:";
			uint32_t i = 0;
			while (i < 16 && (h[i] | (h[i] >= 'A' && h[i] <= 'Z' ? 32 : 0)) == key[i])
				i++;
			if (i == 16) {
				for (h += 16; *h == ' '; h++)
					;
				while (*h >= '0' && *h <= '9' && want < portal.cap)
					want = want * 10 + (uint32_t)(*h++ - '0');
				break;
			}
			h++;
		}
	}
	if (!body || portal.len - (uint32_t)(body - req) < want) {
		send_tcp(0x10, 0, 0);
		return;
	}
	const char *answer = portal_answer(req, body, &portal.settings, &portal.saved);
	send_tcp(0x19, answer, (uint32_t)strlen(answer));
}

static void ip_input(const uint8_t *ip, uint32_t n, const uint8_t src[6], uint32_t now)
{
	if (n < 20 || ip[0] >> 4 != 4)
		return;
	uint32_t hl = (uint32_t)(ip[0] & 15) * 4, total = get16(ip + 2);
	if (hl < 20 || total < hl || total > n || fold(sum(ip, hl, 0)) ||
	    (get16(ip + 6) & 0x3FFF)) /* fragments are not handled */
		return;
	const uint8_t *p = ip + hl;
	uint32_t len = total - hl, from = get32(ip + 12), to = get32(ip + 16);
	uint32_t pseudo = sum(ip + 12, 8, ip[9] + len);
	if (portal.buf) {
		if (ip[9] == 17 && len >= 8 && get16(p) == 68 && get16(p + 2) == 67) {
			uint32_t ulen = get16(p + 4);
			if (ulen >= 8 && ulen <= len)
				dhcp_serve(p + 8, ulen - 8);
		} else if (ip[9] == 6 && len >= 20 && to == PORTAL_IP && get16(p + 2) == 80 &&
		           !fold(sum(p, len, pseudo))) {
			serve(p, len, from, src);
		}
		return;
	}
	if (ip[9] == 17 && len >= 8) {
		uint32_t ulen = get16(p + 4);
		if (ulen < 8 || ulen > len || get16(p) != 67 || get16(p + 2) != 68)
			return;
		if (get16(p + 6) && fold(sum(p, ulen, sum(ip + 12, 8, 17 + ulen))))
			return;
		dhcp_input(p + 8, ulen - 8, now);
	} else if (ip[9] == 6 && my_ip && to == my_ip && from == c.server &&
	           !memcmp(src, peer_mac, 6) && !fold(sum(p, len, pseudo))) {
		tcp_input(p, len, now);
	}
}

void net_input(const uint8_t *frame, uint32_t len, const uint8_t src[6], uint32_t now)
{
	static const uint8_t zero[6];

	if (len < LLC || frame[0] != 0xAA || frame[1] != 0xAA || frame[2] != 3)
		return;
	const uint8_t *p = frame + LLC;
	len -= LLC;
	if (get16(frame + 6) == 0x0800) {
		ip_input(p, len, src, now);
	} else if (get16(frame + 6) == 0x0806 && len >= 28 && my_ip &&
	           get16(p) == 1 && get16(p + 2) == 0x0800 && p[4] == 6 && p[5] == 4) {
		uint32_t spa = get32(p + 14), tpa = get32(p + 24);
		if (get16(p + 6) == 1 && tpa == my_ip)
			send_arp(2, src, p + 8, spa);
		if (get16(p + 6) == 2 && c.state == ARP && spa == c.hop && tpa == my_ip) {
			memcpy(peer_mac, p + 8, 6);
			if (!memcmp(peer_mac, zero, 6))
				return;
			c.state = SYN;
			c.tries = 0;
			c.at = now;
			send_tcp(0x02, 0, 0);
		}
	}
}

void net_poll(uint32_t now)
{
	static const uint8_t all[6] = { 255, 255, 255, 255, 255, 255 }, zero[6];

	if (portal.buf)
		return; /* the visitor does the repeating */
	if (!my_ip) {
		if (!dhcp.at || now - dhcp.at >= RETRY_MS) {
			if (dhcp.requesting && ++c.tries > TRIES) {
				dhcp.requesting = 0;
				c.tries = 0;
			}
			send_dhcp(now ? now : 1);
		}
		return;
	}
	if (c.state != ARP && c.state != SYN && c.state != OPEN)
		return;
	if (c.at && now - c.at < RETRY_MS)
		return;
	c.at = now ? now : 1;
	if (++c.tries > TRIES) {
		c.state = FAILED;
		return;
	}
	if (c.state == ARP)
		send_arp(1, all, zero, c.hop);
	else if (c.state == SYN)
		send_tcp(0x02, 0, 0);
	else if (!c.got && !c.head_len)
		send_request();
	else {
		uint32_t snd = c.snd;
		c.snd += request_len();
		send_tcp(0x10, 0, 0);
		c.snd = snd;
	}
}

void net_init(const uint8_t m[6], net_send_fn send, uint32_t seed)
{
	memcpy(mac, m, 6);
	tx = send;
	my_ip = netmask = gateway = 0;
	memset(&dhcp, 0, sizeof dhcp);
	memset(&c, 0, sizeof c);
	memset(&portal, 0, sizeof portal);
	rnd = seed;
	dhcp.xid = seed * 2654435761u;
}

uint32_t net_ip(void) { return my_ip; }

void net_portal(uint8_t *buf, uint32_t cap)
{
	portal.buf = buf;
	portal.cap = cap;
	my_ip = PORTAL_IP;
	netmask = 0xFFFFFF00;
}

int net_portal_result(struct settings *s)
{
	*s = portal.settings;
	return portal.saved;
}

void net_static(uint32_t ip, uint32_t mask, uint32_t gw)
{
	my_ip = ip;
	netmask = mask;
	gateway = gw;
}

void net_get(uint32_t server, uint16_t port, const char *path, uint8_t *body, uint32_t cap)
{
	memset(&c, 0, sizeof c);
	rnd = rnd * 1103515245u + 12345u;
	c.server = server;
	c.port = port;
	c.path = path;
	c.body = body;
	c.cap = cap;
	c.sport = (uint16_t)(0xC000 | (rnd >> 8 & 0x3FFF));
	c.snd = rnd * 2654435761u;
	c.hop = (server & netmask) == (my_ip & netmask) ? server : gateway;
	c.state = !my_ip || !c.hop || strlen(path) > 200 ? FAILED : ARP;
}

int net_get_result(uint32_t *len)
{
	*len = c.got;
	return c.state == DONE ? 1 : c.state == FAILED ? -1 : 0;
}
