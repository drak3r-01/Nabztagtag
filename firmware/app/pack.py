"""Packs the program for the stub:  pack.py program.bin packed.bin"""
import lzma, struct, sys
d = open(sys.argv[1], "rb").read()
z = lzma.compress(d, format=lzma.FORMAT_RAW,
                  filters=[{"id": lzma.FILTER_LZMA1, "preset": 9 | lzma.PRESET_EXTREME, "lc": 3, "lp": 0, "pb": 2}])
open(sys.argv[2], "wb").write(struct.pack("<II", len(d), len(z)) + z)
