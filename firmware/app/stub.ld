ENTRY(start)
SECTIONS
{
  . = 0x0800E000;	/* APP_BASE, boot/slots.h */
  .text : { KEEP(*(.header)) *(.text .text.* .rodata .rodata.* .glue_7t .glue_7 .v4_bx) . = ALIGN(4); KEEP(*(.packed)) }
  .bss : { *(.data .data.* .bss .bss.*) }
  ASSERT(SIZEOF(.bss) == 0, "the stub cannot have variables")
}
