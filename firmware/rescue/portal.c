#include <string.h>
#include "portal.h"

#define HEAD "HTTP/1.0 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\n\r\n" \
	"<!doctype html><meta name=viewport content='width=device-width'><title>Nabaztag</title><h1>Nabaztag</h1>"

static const char form[] = HEAD
	"<form method=post>Réseau Wi-Fi<br><input name=s maxlength=32 required>"
	"<p>Mot de passe<br><input name=p type=password maxlength=64>"
	"<p>Sécurité<br><select name=t><option value=4>WPA2<option value=2>WPA"
	"<option value=1>WEP<option value=0>Aucune</select>"
	"<p>Serveur, par exemple 192.168.1.10:8080/vl<br><input name=u maxlength=40 required>"
	"<p><button>Enregistrer</button></form>";
static const char done[] = HEAD "<p>Enregistré. Le lapin redémarre.";
static const char bad[] = HEAD "<p>Réglage refusé : vérifie le nom du réseau, le mot de passe "
	"(8 caractères au moins en WPA) et l'adresse du serveur (des chiffres, pas un nom).<p><a href=/>Retour</a>";

int server_parse(const char *s, uint32_t *ip, uint16_t *port, char *path)
{
	const char *p = s, *end = s + 40;
	uint32_t v, n = 0;

	*ip = 0;
	*port = 80;
	for (int i = 0; i < 4; i++) {
		if (p >= end || *p < '0' || *p > '9')
			return -1;
		for (v = 0; p < end && *p >= '0' && *p <= '9' && v < 256; p++)
			v = v * 10 + (uint32_t)(*p - '0');
		if (v > 255 || (i < 3 && (p >= end || *p++ != '.')))
			return -1;
		*ip = *ip << 8 | v;
	}
	if (p < end && *p == ':') {
		for (v = 0, p++; p < end && *p >= '0' && *p <= '9' && v < 65536; p++)
			v = v * 10 + (uint32_t)(*p - '0');
		if (!v || v > 65535)
			return -1;
		*port = (uint16_t)v;
	}
	if (p < end && *p && *p != '/')
		return -1;
	while (p < end && *p > ' ')
		path[n++] = *p++;
	if (p < end && *p)
		return -1;
	while (n && path[n - 1] == '/')
		n--;
	memcpy(path + n, "/fw/app.bin", 12);
	return 0;
}

static int hex(char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	c |= 32;
	return c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
}

/* the value of one field of a form body, decoded; -1 if absent, too long or
 * holding a NUL */
static int field(const char *body, char name, char *out, uint32_t cap)
{
	const char *p = body;
	uint32_t n = 0;

	while (p[0] && !(p[0] == name && p[1] == '=')) {
		while (*p && *p != '&')
			p++;
		if (*p)
			p++;
	}
	if (!*p)
		return -1;
	for (p += 2; *p && *p != '&'; p++) {
		int c = (uint8_t)*p;
		if (c == '+') {
			c = ' ';
		} else if (c == '%') {
			int h = hex(p[1]), l = h < 0 ? -1 : hex(p[2]);
			if (l < 0)
				return -1;
			c = h << 4 | l;
			p += 2;
		}
		if (!c || n + 1 >= cap)
			return -1;
		out[n++] = (char)c;
	}
	out[n] = 0;
	return (int)n;
}

static int read_settings(const char *body, struct settings *s)
{
	char type[2], path[56];
	uint32_t ip;
	uint16_t port;

	memset(s, 0, sizeof *s);
	int ssid = field(body, 's', s->ssid, sizeof s->ssid);
	int key = field(body, 'p', s->key, sizeof s->key);
	if (ssid < 1 || key < 0 || field(body, 't', type, sizeof type) != 1 ||
	    field(body, 'u', s->server, sizeof s->server) < 1 || server_parse(s->server, &ip, &port, path))
		return -1;
	switch (type[0]) {
	case '0':
		s->crypt = 0;
		return 0;
	case '1': /* 5 or 13 characters, or their hexadecimal form */
		s->crypt = 0x10;
		if (key == 10 || key == 26) {
			for (int i = 0; i < key; i++)
				if (hex(s->key[i]) < 0)
					return -1;
			return 0;
		}
		return key == 5 || key == 13 ? 0 : -1;
	case '2':
	case '4':
		s->crypt = type[0] == '4' ? 0x40 : 0x20;
		return key >= 8 && key <= 63 ? 0 : -1;
	}
	return -1;
}

const char *portal_answer(const char *req, const char *body, struct settings *s, int *saved)
{
	if (strncmp(req, "POST ", 5))
		return form;
	struct settings got;
	if (read_settings(body, &got))
		return bad;
	*s = got;
	*saved = 1;
	return done;
}

void portal_apply(const struct settings *s, const uint8_t pmk[32], uint8_t *conf)
{
	strncpy((char *)conf, s->server, 40);
	conf[41] = 1; /* DHCP */
	memcpy(conf + 58, s->ssid, 32);
	conf[90] = 0; /* open system authentication */
	conf[91] = s->crypt;
	memcpy(conf + 92, s->key, 64);
	memset(conf + 175, 0, 32);
	if (s->crypt & 0x60)
		memcpy(conf + 175, pmk, 32);
	conf[207] = 0x47;
}
