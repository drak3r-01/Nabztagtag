/* Host test: cut the power at every single flash operation of an update. */
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../boot/slots.h"

static uint8_t flash[0x20000] __attribute__((aligned(4)));
static long budget, ops;
static jmp_buf cut;

static int erase(uint32_t off)
{
	assert(off >= APP_BASE && off < CONFIG_BASE && !(off % SECTOR));
	ops++;
	if (budget-- == 0) { /* half-erased sector */
		for (uint32_t i = 0; i < SECTOR; i++)
			if (rand() & 1) flash[off + i] = 0xFF;
		longjmp(cut, 1);
	}
	memset(flash + off, 0xFF, SECTOR);
	return 0;
}

static int program(uint32_t off, uint32_t w)
{
	assert(off >= APP_BASE && off < CONFIG_BASE && !(off % 4));
	ops++;
	for (int i = 0; i < 4; i++) {
		uint8_t b = w >> (8 * i);
		if (budget == 0) b |= rand(); /* half-programmed word */
		flash[off + i] &= b;
	}
	if (budget-- == 0)
		longjmp(cut, 1);
	return 0;
}

static const struct flash_ops f = { erase, program };

static uint32_t crc(const uint8_t *p, uint32_t n)
{
	uint32_t c = ~0u;
	while (n--) {
		c ^= *p++;
		for (int i = 0; i < 8; i++) c = (c >> 1) ^ (c & 1 ? 0xEDB88320u : 0);
	}
	return ~c;
}

static void make(uint8_t *img, uint32_t len, uint32_t version)
{
	struct slot_header *h = (void *)img;
	for (uint32_t i = 0; i < len; i++) img[i] = rand();
	h->magic = SLOT_MAGIC;
	h->length = len;
	h->version = version;
	h->crc = crc(img + 12, len - 12);
}

int main(void)
{
	static uint32_t old_w[APP_MAX / 4], new_w[APP_MAX / 4], res_w[2048];
	uint8_t *old = (void *)old_w, *new = (void *)new_w, *res = (void *)res_w;
	uint8_t *rescue = flash + RESCUE_BASE, *app = flash + APP_BASE;
	static const uint32_t sizes[][2] = { { 9000, 12000 }, { APP_MAX, APP_MAX }, { 20000, 48 } };
	static long cuts, n;
	static unsigned s;

	for (s = 0; s < 3; s++) {
		make(old, sizes[s][0], 1);
		make(new, sizes[s][1], 2);
		make(res, sizeof res_w, 1);
		for (n = 0;; n++) {
			memset(flash, 0xFF, sizeof flash);
			memcpy(rescue, res, sizeof res_w);
			memcpy(app, old, sizes[s][0]);
			assert(boot_choose(rescue, app, 0, 0) == BOOT_APP);
			budget = n;
			if (!setjmp(cut)) { /* n is past the last operation */
				assert(app_write(&f, new, sizes[s][1]) == 0);
				assert(boot_choose(rescue, app, 0, 0) == BOOT_APP);
				assert(!memcmp(app, new, sizes[s][1]));
				break;
			}
			cuts++;
			enum boot_choice b = boot_choose(rescue, app, 0, 0);
			/* never a half-written app: rescue, or one of the two whole images */
			if (b == BOOT_APP)
				assert(!memcmp(app, new, sizes[s][1]) || !memcmp(app, old, sizes[s][0]));
			else
				assert(b == BOOT_RESCUE);
			assert(!memcmp(rescue, res, sizeof res_w));
		}
	}

	/* bad images are refused before anything is erased */
	ops = 0;
	budget = -1;
	make(new, 5000, 3);
	new[100] ^= 1;
	assert(app_write(&f, new, 5000) == -1);
	make(new, 5000, 3);
	assert(app_write(&f, new, 4996) == -1);
	assert(app_write(&f, new, APP_MAX + 4) == -1);
	assert(ops == 0);

	/* forced rescue */
	assert(app_write(&f, new, 5000) == 0);
	assert(boot_choose(rescue, app, 1, 0) == BOOT_RESCUE);
	assert(boot_choose(rescue, app, 0, MAX_CRASHES) == BOOT_RESCUE);
	rescue[50] ^= 1;
	assert(boot_choose(rescue, app, 1, 0) == BOOT_APP);
	app[50] ^= 1;
	assert(boot_choose(rescue, app, 0, 0) == BOOT_NONE);

	printf("ok: %ld power cuts, never a half-written app\n", cuts);
	return 0;
}
