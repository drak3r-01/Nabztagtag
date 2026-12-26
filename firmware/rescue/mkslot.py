#!/usr/bin/env python3
"""Fill the length and CRC of a slot image:  mkslot.py in.bin out.bin"""
import struct, sys, zlib
d = bytearray(open(sys.argv[1], "rb").read())
d += b"\xff" * (-len(d) % 4)
assert d[:4] == struct.pack("<I", 0x3142414E), "no slot header"
struct.pack_into("<I", d, 4, len(d))
struct.pack_into("<I", d, 8, zlib.crc32(d[12:]))
open(sys.argv[2], "wb").write(d)
