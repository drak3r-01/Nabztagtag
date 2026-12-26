/***********************************************************************/
/*  This file is part of the ARM Compiler package                      */
/*  Copyright KEIL ELEKTRONIK GmbH 1992-2007                           */
/***********************************************************************/
/*                                                                     */
/*  TARGET.LD:  Linker Script File                                     */
/*                                                                     */
/***********************************************************************/
MEMORY
{
  IntROM  (rx) : ORIGIN = 0x08001000, LENGTH = 52k  /* the rescue slot, boot/slots.h */
  IntRAM  (rw) : ORIGIN = 0x10000030, LENGTH = 16k - 0x30  /* the guard keeps the start */
  ExtROM  (rx) : ORIGIN = 0xC8000000, LENGTH = 0k
  ExtRAM  (rx) : ORIGIN = 0xD0000000, LENGTH = 1024k
}

ENTRY(Reset_Handler)

SECTIONS
{
  /DISCARD/ : { *(.intvec) }   /* the guard owns the vectors */

  .text :
  {
    KEEP(*(.header))
    *(.startup.*)
    *(.text .text.*)
    *(.glue_7t) *(.glue_7) *(.v4_bx)
  } >IntROM

  .rodata : { *(.rodata .rodata.*) } >IntROM

  .bytecode : { KEEP(*(.bytecode.*)) } >IntROM
  . = ALIGN(4);
  _etext = . ;                     /* init.s copies .data word by word from here */
  PROVIDE (etext = .);

  .data : AT (_etext)
  {
    _data = . ;
    *(.data .data.*)
    *(.ramfunc .ramfunc.*)
    SORT(CONSTRUCTORS)
    . = ALIGN(4);
    _edata = . ;
  } >IntRAM
  PROVIDE (edata = .);

  /* Two 4 KB scratch buffers that would not fit beside the stacks in the 16 KB
     of internal RAM. External RAM below the USB pool (0xD0008000). Not zeroed. */
  .extbss (NOLOAD) :
  {
    *(.bss.audioFifoPlay)
    *(.bss.buffer_temp)
  } >ExtRAM
  ASSERT(SIZEOF(.extbss) <= 0x8000, ".extbss overlaps the USB pool")

  .bss (NOLOAD):
  {
    . = ALIGN(4);
    __bss_start = . ;
    __bss_start__ = . ;
    *(.bss .bss.*)
    *(COMMON)
    . = ALIGN(4);
    __bss_end__ = . ;
  } >IntRAM

  /* Stacks, 0x1680 bytes from the top (sys/asm/init.s) */
  PROVIDE(__stack_start__ = ALIGN(ORIGIN(IntRAM)+LENGTH(IntRAM),8));
  PROVIDE(__stack_end__ = ALIGN(__stack_start__ - 0x1680 +8 ,8));
  ASSERT(__bss_end__ <= __stack_start__ - 0x1680, "RAM variables reach the stacks")

  PROVIDE(__heap_start__ = __bss_end__);
  PROVIDE(__heap_end__ = ALIGN(__stack_end__ - 0x100  ,8));

  . = __bss_end__;
  _end = .;
  PROVIDE (end = .);

  /* Stabs debugging sections.  */
  .stab          0 : { *(.stab) }
  .stabstr       0 : { *(.stabstr) }
  .stab.excl     0 : { *(.stab.excl) }
  .stab.exclstr  0 : { *(.stab.exclstr) }
  .stab.index    0 : { *(.stab.index) }
  .stab.indexstr 0 : { *(.stab.indexstr) }
  .comment       0 : { *(.comment) }
  /* DWARF debug sections.
     Symbols in the DWARF debugging sections are relative to the beginning
     of the section so we begin them at 0.  */
  /* DWARF 1 */
  .debug          0 : { *(.debug) }
  .line           0 : { *(.line) }
  /* GNU DWARF 1 extensions */
  .debug_srcinfo  0 : { *(.debug_srcinfo) }
  .debug_sfnames  0 : { *(.debug_sfnames) }
  /* DWARF 1.1 and DWARF 2 */
  .debug_aranges  0 : { *(.debug_aranges) }
  .debug_pubnames 0 : { *(.debug_pubnames) }
  /* DWARF 2 */
  .debug_info     0 : { *(.debug_info .gnu.linkonce.wi.*) }
  .debug_abbrev   0 : { *(.debug_abbrev) }
  .debug_line     0 : { *(.debug_line) }
  .debug_frame    0 : { *(.debug_frame) }
  .debug_str      0 : { *(.debug_str) }
  .debug_loc      0 : { *(.debug_loc) }
  .debug_macinfo  0 : { *(.debug_macinfo) }
  /* SGI/MIPS DWARF 2 extensions */
  .debug_weaknames 0 : { *(.debug_weaknames) }
  .debug_funcnames 0 : { *(.debug_funcnames) }
  .debug_typenames 0 : { *(.debug_typenames) }
  .debug_varnames  0 : { *(.debug_varnames) }
}

