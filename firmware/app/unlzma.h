#ifndef UNLZMA_H
#define UNLZMA_H
#include <stdint.h>

/* LZMA1, lc=3 lp=0 pb=2: the only settings build.sh uses. */
#define UNLZMA_PROBS (1846 + (0x300 << 3))

/* Unpacks a raw stream into exactly `len` bytes. 0, or -1 if the stream is
 * not that. Never reads past in+inlen nor writes outside out..out+len.
 * `probs` is scratch: UNLZMA_PROBS entries. */
int unlzma(const uint8_t *in, uint32_t inlen, uint8_t *out, uint32_t len, uint16_t *probs);
#endif
