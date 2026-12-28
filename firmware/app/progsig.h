#ifndef PROGSIG_H
#define PROGSIG_H
#include <stdint.h>

/* message and its copy for TweetNaCl, then the stack it runs on */
#define PROGSIG_WORK(n) (2 * ((n) + 4) + 8192)

int program_signed(const uint8_t *p, uint32_t n, const uint8_t pk[32], uint8_t *work);
#endif
