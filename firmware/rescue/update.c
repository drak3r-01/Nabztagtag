#include <string.h>
#include "update.h"
#include "tweetnacl/tweetnacl.h"

#define SIG 64u

int update_apply(const uint8_t *file, uint32_t len, const uint8_t pubkey[32],
                 uint8_t *work, const struct flash_ops *flash)
{
	unsigned long long mlen;

	if (len <= SIG + sizeof(struct slot_header) || len - SIG > APP_MAX || (len & 3))
		return -1;
	uint32_t n = len - SIG;
	/* TweetNaCl wants signature then message, and a separate output */
	uint8_t *sm = work, *m = work + len;
	memcpy(sm, file + n, SIG);
	memcpy(sm + SIG, file, n);
	if (crypto_sign_open(m, &mlen, sm, len, pubkey) || mlen != n)
		return -1;
	/* write the bytes that were verified, from the word-aligned copy */
	memmove(sm, m, n);
	return app_write(flash, sm, n);
}
