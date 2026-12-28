/* A small LZMA decoder, after the reference decoder of the LZMA specification
 * (public domain): the app is larger than its slot, so it is stored packed. */
#include "unlzma.h"

struct rc { const uint8_t *in, *end; uint32_t range, code; };

static void norm(struct rc *r)
{
	if (r->range < 1u << 24) {
		r->range <<= 8;
		r->code = r->code << 8 | (r->in < r->end ? *r->in++ : 0);
	}
}

static uint32_t bit(struct rc *r, uint16_t *p)
{
	norm(r);
	uint32_t bound = (r->range >> 11) * *p;
	if (r->code < bound) {
		r->range = bound;
		*p += (2048 - *p) >> 5;
		return 0;
	}
	r->range -= bound;
	r->code -= bound;
	*p -= *p >> 5;
	return 1;
}

static uint32_t tree(struct rc *r, uint16_t *p, int bits)
{
	uint32_t m = 1;
	for (int i = 0; i < bits; i++)
		m = m << 1 | bit(r, p + m);
	return m - (1u << bits);
}

/* least significant bit first; p[1] is the root */
static uint32_t reverse(struct rc *r, uint16_t *p, int bits)
{
	uint32_t m = 1, s = 0;
	for (int i = 0; i < bits; i++) {
		uint32_t b = bit(r, p + m);
		m = m << 1 | b;
		s |= b << i;
	}
	return s;
}

static uint32_t length(struct rc *r, uint16_t *p, uint32_t pos)
{
	if (!bit(r, p))
		return tree(r, p + 2 + (pos << 3), 3);
	if (!bit(r, p + 1))
		return 8 + tree(r, p + 130 + (pos << 3), 3);
	return 16 + tree(r, p + 258, 8);
}

/* where each table starts in probs */
enum {
	IS_MATCH = 0, IS_REP = 192, IS_G0 = 204, IS_G1 = 216, IS_G2 = 228, IS_LONG = 240,
	SLOT = 432, SPEC = 688, ALIGN = 803, LEN = 819, REP_LEN = 1333, LIT = 1847
};
_Static_assert(LIT + (0x300 << 3) <= UNLZMA_PROBS + 1, "table size");

int unlzma(const uint8_t *in, uint32_t inlen, uint8_t *out, uint32_t len, uint16_t *probs)
{
	struct rc r = { in + 5, in + inlen, 0xFFFFFFFFu, 0 };
	uint32_t n = 0, state = 0, rep0 = 0, rep1 = 0, rep2 = 0, rep3 = 0, l;

	if (inlen < 5 || in[0])
		return -1;
	for (int i = 1; i < 5; i++)
		r.code = r.code << 8 | in[i];
	for (uint32_t i = 0; i < UNLZMA_PROBS; i++)
		probs[i] = 1024;

	while (n < len) {
		uint32_t pos = n & 3;
		if (!bit(&r, probs + IS_MATCH + (state << 4) + pos)) {
			uint16_t *lit = probs + LIT - 1 + 0x300 * (n ? out[n - 1] >> 5 : 0);
			uint32_t s = 1;
			if (state >= 7) { /* guided by the byte a match would have given */
				uint32_t m = out[n - rep0 - 1];
				while (s < 0x100) {
					uint32_t want = (m >> 7) & 1, got;
					m <<= 1;
					got = bit(&r, lit + ((1 + want) << 8) + s);
					s = s << 1 | got;
					if (got != want)
						break;
				}
			}
			while (s < 0x100)
				s = s << 1 | bit(&r, lit + s);
			out[n++] = (uint8_t)s;
			state = state < 4 ? 0 : state < 10 ? state - 3 : state - 6;
			continue;
		}
		if (bit(&r, probs + IS_REP + state)) {
			if (!bit(&r, probs + IS_G0 + state)) {
				if (!bit(&r, probs + IS_LONG + (state << 4) + pos)) {
					if (rep0 >= n)
						return -1;
					out[n] = out[n - rep0 - 1];
					n++;
					state = state < 7 ? 9 : 11;
					continue;
				}
			} else {
				uint32_t d;
				if (!bit(&r, probs + IS_G1 + state)) {
					d = rep1;
				} else {
					if (!bit(&r, probs + IS_G2 + state)) {
						d = rep2;
					} else {
						d = rep3;
						rep3 = rep2;
					}
					rep2 = rep1;
				}
				rep1 = rep0;
				rep0 = d;
			}
			l = length(&r, probs + REP_LEN, pos);
			state = state < 7 ? 8 : 11;
		} else {
			rep3 = rep2;
			rep2 = rep1;
			rep1 = rep0;
			l = length(&r, probs + LEN, pos);
			state = state < 7 ? 7 : 10;
			uint32_t slot = tree(&r, probs + SLOT + ((l < 3 ? l : 3) << 6), 6);
			if (slot < 4) {
				rep0 = slot;
			} else {
				int bits = (int)(slot >> 1) - 1;
				rep0 = (2 | (slot & 1)) << bits;
				if (slot < 14) {
					rep0 += reverse(&r, probs + SPEC + rep0 - slot - 1, bits);
				} else {
					uint32_t direct = 0;
					for (int i = 0; i < bits - 4; i++) {
						norm(&r);
						r.range >>= 1;
						uint32_t one = r.code >= r.range;
						r.code -= r.range & (0u - one);
						direct = direct << 1 | one;
					}
					rep0 += (direct << 4) + reverse(&r, probs + ALIGN, 4);
				}
			}
		}
		l += 2;
		if (rep0 >= n || l > len - n)
			return -1; /* includes the end marker, which comes too early */
		for (; l; l--, n++)
			out[n] = out[n - rep0 - 1];
	}
	return 0;
}
