#include "slots.h"

static uint32_t crc32(const uint8_t *p, uint32_t n)
{
	uint32_t c = 0xFFFFFFFFu;

	while (n--) {
		c ^= *p++;
		for (int i = 0; i < 8; i++)
			c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1)));
	}
	return ~c;
}

int slot_valid(const uint8_t *slot, uint32_t max)
{
	const struct slot_header *h = (const void *)slot;

	if (h->magic != SLOT_MAGIC || h->length < sizeof *h ||
	    h->length > max || (h->length & 3))
		return 0;
	return crc32(slot + 12, h->length - 12) == h->crc;
}

enum boot_choice boot_choose(const uint8_t *rescue, const uint8_t *app,
                             int button_held, uint32_t crashes)
{
	int r = slot_valid(rescue, RESCUE_MAX);

	if (r && (button_held || crashes >= MAX_CRASHES))
		return BOOT_RESCUE;
	if (slot_valid(app, APP_MAX))
		return BOOT_APP;
	return r ? BOOT_RESCUE : BOOT_NONE;
}

static int put_sector(const struct flash_ops *f, const uint8_t *image,
                      uint32_t len, uint32_t at)
{
	for (uint32_t i = at; i < at + SECTOR && i < len; i += 4) {
		uint32_t w = image[i] | (uint32_t)image[i + 1] << 8 |
		             (uint32_t)image[i + 2] << 16 |
		             (uint32_t)image[i + 3] << 24;
		if (f->program(APP_BASE + i, w))
			return -1;
	}
	return 0;
}

/* image must be in RAM and word aligned; its signature is the caller's job.
 * The header sector is erased first and written last, so an interrupted write
 * never leaves something the guard would run. */
int app_write(const struct flash_ops *f, const uint8_t *image, uint32_t len)
{
	if (len > APP_MAX || len < sizeof(struct slot_header) ||
	    ((const struct slot_header *)(const void *)image)->length != len ||
	    !slot_valid(image, APP_MAX))
		return -1;
	for (uint32_t at = 0; at < len; at += SECTOR)
		if (f->erase(APP_BASE + at))
			return -2;
	for (uint32_t at = SECTOR; at < len; at += SECTOR)
		if (put_sector(f, image, len, at))
			return -3;
	return put_sector(f, image, len, 0) ? -3 : 0;
}
