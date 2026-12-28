/* AES-128 decryption (FIPS 197) and RFC 3394 unwrap, sized for flash rather than
 * speed: a few blocks per association. */
#include <string.h>
#include "net/aes128.h"

static uint8_t sbox[256], inv[256];

static uint8_t xtime(uint8_t x) { return (uint8_t)(x << 1 ^ (x & 0x80 ? 0x1B : 0)); }

static uint8_t mul(uint8_t a, uint8_t b)
{
	uint8_t r = 0;

	for (; b; b >>= 1, a = xtime(a))
		if (b & 1)
			r ^= a;
	return r;
}

static uint8_t rot(uint8_t x, int n) { return (uint8_t)(x << n | x >> (8 - n)); }

static void tables(void)
{
	uint8_t p = 1, q = 1; /* p walks the field, q = 1/p */

	do {
		p = (uint8_t)(p ^ xtime(p)); /* times 3 */
		q ^= (uint8_t)(q << 1);      /* divided by 3 */
		q ^= (uint8_t)(q << 2);
		q ^= (uint8_t)(q << 4);
		if (q & 0x80)
			q ^= 0x09;
		sbox[p] = (uint8_t)(q ^ rot(q, 1) ^ rot(q, 2) ^ rot(q, 3) ^ rot(q, 4) ^ 0x63);
	} while (p != 1);
	sbox[0] = 0x63;
	for (int i = 0; i < 256; i++)
		inv[sbox[i]] = (uint8_t)i;
}

static void expand(const uint8_t key[16], uint8_t rk[176])
{
	uint8_t rcon = 1;

	memcpy(rk, key, 16);
	for (int i = 16; i < 176; i += 4) {
		uint8_t t[4];
		memcpy(t, rk + i - 4, 4);
		if (i % 16 == 0) {
			uint8_t first = t[0];
			t[0] = (uint8_t)(sbox[t[1]] ^ rcon);
			t[1] = sbox[t[2]];
			t[2] = sbox[t[3]];
			t[3] = sbox[first];
			rcon = xtime(rcon);
		}
		for (int j = 0; j < 4; j++)
			rk[i + j] = rk[i - 16 + j] ^ t[j];
	}
}

static void decrypt(const uint8_t rk[176], uint8_t s[16])
{
	uint8_t t[16];

	for (int i = 0; i < 16; i++)
		s[i] ^= rk[160 + i];
	for (int round = 9;; round--) {
		/* inverse ShiftRows and SubBytes; state is column-major */
		for (int i = 0; i < 16; i++)
			t[(i + 4 * (i % 4)) % 16] = inv[s[i]];
		for (int i = 0; i < 16; i++)
			s[i] = t[i] ^ rk[round * 16 + i];
		if (!round)
			return;
		for (int c = 0; c < 16; c += 4) {
			uint8_t a0 = s[c], a1 = s[c + 1], a2 = s[c + 2], a3 = s[c + 3];
			s[c]     = mul(a0, 14) ^ mul(a1, 11) ^ mul(a2, 13) ^ mul(a3, 9);
			s[c + 1] = mul(a0, 9) ^ mul(a1, 14) ^ mul(a2, 11) ^ mul(a3, 13);
			s[c + 2] = mul(a0, 13) ^ mul(a1, 9) ^ mul(a2, 14) ^ mul(a3, 11);
			s[c + 3] = mul(a0, 11) ^ mul(a1, 13) ^ mul(a2, 9) ^ mul(a3, 14);
		}
	}
}

int key_unwrap(const uint8_t kek[16], const uint8_t *in, uint32_t len, uint8_t *out)
{
	uint8_t rk[176], a[8], b[16];

	if (len < 24 || len % 8 || len > 1024)
		return -1;
	uint32_t n = len / 8 - 1;
	tables();
	expand(kek, rk);
	memcpy(a, in, 8);
	memcpy(out, in + 8, len - 8);
	for (int j = 5; j >= 0; j--)
		for (uint32_t i = n; i >= 1; i--) {
			uint32_t t = n * (uint32_t)j + i;
			memcpy(b, a, 8);
			b[6] ^= (uint8_t)(t >> 8);
			b[7] ^= (uint8_t)t;
			memcpy(b + 8, out + 8 * (i - 1), 8);
			decrypt(rk, b);
			memcpy(a, b, 8);
			memcpy(out + 8 * (i - 1), b + 8, 8);
		}
	uint8_t bad = 0;
	for (int i = 0; i < 8; i++)
		bad |= a[i] ^ 0xA6;
	if (bad) {
		memset(out, 0, len - 8);
		return -1;
	}
	return 0;
}
