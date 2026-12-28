/* The setup page: what it answers, and what it saves. */
#ifndef PORTAL_H
#define PORTAL_H
#include <stdint.h>

struct settings {
	char ssid[33], key[65], server[41];
	uint8_t crypt; /* 0 open, 0x10 WEP, 0x20 WPA, 0x40 WPA2 */
};

/* "a.b.c.d[:port][/prefix]" from at most 40 bytes -> address, port and the
 * update's path (room for 56 bytes). -1 if it is not one. */
int server_parse(const char *s, uint32_t *ip, uint16_t *port, char *path);

/* req: a whole HTTP request, NUL-terminated, body pointing past its headers.
 * Returns the response; sets *saved and fills s when it carried acceptable
 * settings. */
const char *portal_answer(const char *req, const char *body, struct settings *s, int *saved);

/* writes them into a copy of the configuration sector, at Violet's offsets;
 * pmk is used for WPA and WPA2 only */
void portal_apply(const struct settings *s, const uint8_t pmk[32], uint8_t *conf);
#endif
