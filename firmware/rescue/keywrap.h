/* AES-128 key unwrap (RFC 3394): how a WPA2 access point sends the group key.
 * Not yet used by the Wi-Fi driver. */
#ifndef KEYWRAP_H
#define KEYWRAP_H
#include <stdint.h>

/* in: len bytes, a multiple of 8, at least 24. out: len - 8 bytes.
 * 0 if the integrity check holds, -1 otherwise (out is then zeroed). */
int key_unwrap(const uint8_t kek[16], const uint8_t *in, uint32_t len, uint8_t *out);
#endif
