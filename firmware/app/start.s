@ The app's slot: its header, a few instructions that unpack the program into
@ external RAM, then the packed program. The guard has set the supervisor stack
@ and left interrupts off; the program's own start-up does the rest.
@ The handler addresses come from the unpacked program (build.sh).
	.syntax unified
	.section .header, "a"
	.word	0x3142414E		@ struct slot_header (../boot/slots.h)
	.word	0			@ length and CRC: ../rescue/mkslot.py
	.word	0
	.word	VERSION
	.word	start
	.word	undef_handler
	.word	swi_handler
	.word	prefetch_handler
	.word	data_handler
	.word	0
	.word	irq_handler
	.word	fiq_handler

	.section .text.start, "ax"
	.arm
	.global start
start:
	@ external memory controller, as sys/asm/init.s does
	ldr	r0, =0x78100000
	mov	r1, #0xA0
	str	r1, [r0]		@ BWC: SRAM 16 bits
	mov	r1, #2
	str	r1, [r0, #8]		@ RAMAC
	mov	r1, #1
	str	r1, [r0, #12]		@ IO0AC
	ldr	r0, =packed		@ { u32 size unpacked, u32 size packed, data }
	ldr	r1, [r0], #4
	ldr	r2, [r0], #4
	mov	r3, r1			@ unlzma(in, inlen, out, len, probs)
	mov	r1, r2
	ldr	r2, =APP_RAM
	ldr	r4, =APP_PROBS
	sub	sp, sp, #8
	str	r4, [sp]
	ldr	r12, =unlzma
	mov	lr, pc
	bx	r12
	add	sp, sp, #8
	cmp	r0, #0
1:	bne	1b			@ cannot happen to an image build.sh has checked
	ldr	r0, =Reset_Handler
	bx	r0
