/* Erase and program the chip's own flash, with the command sequences of
 * Violet's utils/mem.c. The two workers run from RAM, interrupts off. */
#include <stdint.h>
#include "ml674061.h"
#include "common.h"
#include "../boot/slots.h"

extern void __disable_interrupt(void);
extern void __enable_interrupt(void);

#define RAMFUNC __attribute__((section(".ramfunc"), noinline))
#define ALIAS 0x08000000u
#define REG8(a) (*(volatile uint8_t *)(a))
#define KEY1 REG8(ALIAS + 0x15554)
#define KEY2 REG8(ALIAS + 0x0AAA8)
#define CTL (*(volatile uint32_t *)FLACON)

static RAMFUNC int ready(void)
{
	for (uint32_t n = 1u << 22; n; n--)
		if ((CTL & 0x0E) == 0x02)
			return 0;
	return -1;
}

static RAMFUNC int do_erase(uint32_t at)
{
	CTL = 0x03;
	__asm__ volatile("nop; nop; nop");
	KEY1 = 0xAA; KEY2 = 0x55; KEY1 = 0x80; KEY1 = 0xAA; KEY2 = 0x55;
	REG8(at) = 0x30;
	__asm__ volatile("nop; nop; nop");
	int r = ready();
	CTL = 0x02;
	for (uint32_t i = 0; i < SECTOR; i += 4)
		if (*(volatile uint32_t *)(at + i) != 0xFFFFFFFFu)
			return -1;
	return r;
}

static RAMFUNC int do_program(uint32_t at, uint32_t w)
{
	CTL = 0x03;
	__asm__ volatile("nop; nop; nop");
	KEY1 = 0xAA; KEY2 = 0x55; KEY1 = 0xA0;
	for (int i = 0; i < 4; i++)
		REG8(at + i) = (uint8_t)(w >> (8 * i));
	__asm__ volatile("nop; nop; nop");
	int r = ready();
	CTL = 0x02;
	return *(volatile uint32_t *)at == w ? r : -1;
}

static int erase(uint32_t off)
{
	int r = -1;

	for (int tries = 0; r && tries < 5; tries++) {
		CLR_WDT;
		__disable_interrupt();
		r = do_erase(ALIAS + off);
		__enable_interrupt();
	}
	return r;
}

static int program(uint32_t off, uint32_t w)
{
	int r = 0;

	if (w == 0xFFFFFFFFu)
		return 0; /* erased already */
	for (int tries = 0; tries < 5; tries++) {
		CLR_WDT;
		__disable_interrupt();
		r = do_program(ALIAS + off, w);
		__enable_interrupt();
		if (!r)
			break;
	}
	return r;
}

const struct flash_ops flash = { erase, program };
