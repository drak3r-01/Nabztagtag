/* Flash layout of the new firmware and the rules shared by guard and rescue.
 *
 *   0x00000  guard   4 KB   picks what to run, never rewritten after install
 *   0x01000  rescue  52 KB  Wi-Fi + download + flash, never rewritten by updates
 *   0x0E000  app     68 KB  everything else, the only part an update touches
 *   0x1F000  config  4 KB   same sector as Violet's firmware
 */
#ifndef SLOTS_H
#define SLOTS_H
#include <stdint.h>

#define SECTOR      0x1000u
#define RESCUE_BASE 0x01000u
#define APP_BASE    0x0E000u
#define CONFIG_BASE 0x1F000u
#define RESCUE_MAX  (APP_BASE - RESCUE_BASE)
#define APP_MAX     (CONFIG_BASE - APP_BASE)

#define SLOT_MAGIC  0x3142414Eu /* "NAB1" */
#define MAX_CRASHES 3u

/* Start of every slot. vec[] replaces the ARM vector table: reset, undef, swi,
 * prefetch abort, data abort, unused, irq, fiq. */
struct slot_header {
	uint32_t magic;
	uint32_t length;  /* whole slot, header included, multiple of 4 */
	uint32_t crc;     /* CRC-32 of bytes 12..length */
	uint32_t version;
	uint32_t vec[8];
};

/* Internal RAM reserved by the guard; rescue and app must not use it. */
#define RAM_VECTORS 0x10000000u /* 8 words, filled by the guard */
#define RAM_CRASHES 0x10000020u /* struct crashes, survives a watchdog reset */
#define CRASH_MAGIC 0x48535243u
struct crashes { uint32_t magic, count; };

enum boot_choice { BOOT_NONE, BOOT_RESCUE, BOOT_APP };

int slot_valid(const uint8_t *slot, uint32_t max);
enum boot_choice boot_choose(const uint8_t *rescue, const uint8_t *app,
                             int button_held, uint32_t crashes);

/* Flash access, so that the writer runs unchanged on the host tests.
 * Both return 0 on success. Offsets are from the start of flash. */
struct flash_ops {
	int (*erase)(uint32_t offset);
	int (*program)(uint32_t offset, uint32_t word);
};
int app_write(const struct flash_ops *f, const uint8_t *image, uint32_t len);
#endif
