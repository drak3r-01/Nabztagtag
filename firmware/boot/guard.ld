ENTRY(_start)
MEMORY { FLASH (rx) : ORIGIN = 0, LENGTH = 4k }
SECTIONS
{
	.text : { KEEP(*(.vectors)) *(.text*) *(.rodata*) *(.glue_7*) *(.v4_bx) } >FLASH
	.data : { *(.data*) *(.bss*) } >FLASH
	ASSERT(SIZEOF(.data) == 0, "the guard must not have .data or .bss")
}
