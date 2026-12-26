@ struct slot_header (../boot/slots.h). mkslot.py fills the length and the CRC.
	.section .header, "a"
	.word	0x3142414E
	.word	0
	.word	0
	.word	1			@ version
	.word	Reset_Handler
	.word	undef_handler
	.word	swi_handler
	.word	prefetch_handler
	.word	data_handler
	.word	0
	.word	irq_handler
	.word	fiq_handler
