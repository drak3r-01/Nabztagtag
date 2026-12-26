@ Guard vectors. ARM7TDMI cannot move its vector table, so every exception goes
@ through a trampoline that jumps to the handler of the slot that was started.
	.syntax unified
	.section .vectors, "ax"
	.arm
	.global _start
_start:
	b	reset
	b	t_undef
	b	t_swi
	b	t_pabt
	b	t_dabt
	b	.
	b	t_irq
	b	t_fiq

	.macro	tramp name, n
\name:
	sub	sp, sp, #4
	stmfd	sp!, {r0}
	ldr	r0, =0x10000000 + 4 * \n
	ldr	r0, [r0]
	str	r0, [sp, #4]
	ldmfd	sp!, {r0, pc}
	.endm

	tramp	t_undef, 1
	tramp	t_swi, 2
	tramp	t_pabt, 3
	tramp	t_dabt, 4
	tramp	t_irq, 6
	tramp	t_fiq, 7

reset:
	msr	cpsr_c, #0xD3		@ supervisor mode, interrupts off
	ldr	sp, =0x10004000
	ldr	r0, =guard_main
	mov	lr, pc
	bx	r0
	ldr	r1, =0x10000000		@ r0 = entry point of the chosen slot
	bx	r0
