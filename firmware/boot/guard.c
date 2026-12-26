/* The only code that is never rewritten: choose a slot and start it.
 * No .data, no .bss, no clock or memory controller setup. */
#include "slots.h"

/* Head button: port D bit 1, low when pressed (common.h: PI3, BIT_1). */
#define PI3 (*(volatile uint32_t *)GUARD_PI3)

uint32_t guard_main(void)
{
	volatile struct crashes *c = (volatile void *)RAM_CRASHES;
	volatile uint32_t *vectors = (volatile void *)RAM_VECTORS;

	if (c->magic != CRASH_MAGIC) { /* cold boot */
		c->magic = CRASH_MAGIC;
		c->count = 0;
	}
	enum boot_choice b = boot_choose((const uint8_t *)RESCUE_BASE,
	                                 (const uint8_t *)APP_BASE,
	                                 !(PI3 & 2), c->count);
	while (b == BOOT_NONE)
		;
	/* The app sets count back to 0 once it has reached the server. */
	c->count = b == BOOT_APP ? c->count + 1 : 0;

	const struct slot_header *h =
		(const void *)(b == BOOT_APP ? APP_BASE : RESCUE_BASE);
	for (int i = 0; i < 8; i++)
		vectors[i] = h->vec[i];
	return h->vec[0];
}
