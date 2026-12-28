/* Is this the program the server's key signed? Violet's virtual machine does
 * not protect memory, so whoever chooses its program owns the rabbit.
 * p: program, "Mind", 64 bytes of Ed25519 signature over "NABPROG1" + program.
 * The tag keeps a signature made for anything else from passing here.
 * work: PROGSIG_WORK(n) bytes, the verifier's stack included: it needs more
 * than what is left of the 4 KB user stack this deep in the interpreter. */
#include <stdint.h>
#include <string.h>
#include "../rescue/tweetnacl/tweetnacl.h"
#include "progsig.h"

/* TweetNaCl wants it to link; only its key generation calls it */
void randombytes(unsigned char *p, unsigned long long n);
void randombytes(unsigned char *p, unsigned long long n) { (void)p; (void)n; for (;;) ; }

/* interrupt handlers borrow the user stack too, so the new one takes them as well */
static __attribute__((used, noinline)) int verify(const uint8_t *p, uint32_t n, const uint8_t pk[32], uint8_t *work)
{
	unsigned long long mlen;

	if (n <= 68 || memcmp(p + n - 68, "Mind", 4))
		return 0;
	uint32_t len = n - 68, smlen = len + 72;
	memcpy(work, p + n - 64, 64);
	memcpy(work + 64, "NABPROG1", 8);
	memcpy(work + 72, p, len);
	return !crypto_sign_open(work + smlen, &mlen, work, smlen, pk);
}

/* verify() with its stack at `top` */
__attribute__((naked)) static int on_stack(const uint8_t *p, uint32_t n, const uint8_t pk[32], uint8_t *work, uintptr_t top)
{
	__asm__ volatile(
		"push {r4, r5, lr}\n\t"
		"ldr r4, [sp, #12]\n\t"
		"mov r5, sp\n\t"
		"mov sp, r4\n\t"
		"bl verify\n\t"
		"mov sp, r5\n\t"
		"pop {r4, r5}\n\t"
		"pop {r1}\n\t"
		"bx r1\n\t");
}

int program_signed(const uint8_t *p, uint32_t n, const uint8_t pk[32], uint8_t *work)
{
	return on_stack(p, n, pk, work, ((uintptr_t)work + PROGSIG_WORK(n)) & ~(uintptr_t)7);
}
