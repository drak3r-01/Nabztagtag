/* What the Python tests need beside the rescue's own code. */
#include <stdlib.h>
#include <string.h>
#include "../update.h"

void randombytes(unsigned char *p, unsigned long long n) { while (n--) *p++ = (unsigned char)rand(); }

static uint8_t app[APP_MAX];
static int erases;
static int erase(uint32_t off) { erases++; memset(app + off - APP_BASE, 0xFF, SECTOR); return 0; }
static int program(uint32_t off, uint32_t w) { memcpy(app + off - APP_BASE, &w, 4); return 0; }
static const struct flash_ops ops = { erase, program };

int test_update(const uint8_t *file, uint32_t len, const uint8_t *pk, uint8_t *work)
{
	erases = 0;
	return update_apply(file, len, pk, work, &ops);
}
int test_erases(void) { return erases; }
const uint8_t *test_app(void) { return app; }
int test_valid(void) { return slot_valid(app, APP_MAX); }
