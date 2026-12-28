#!/bin/sh
# The decoder, the app's build, and its start from the guard on an emulated chip.
# Needs gcc-arm-none-eabi with newlib, and pip install unicorn.
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
python3 keys.py "$out"
VERSION=1234567 ./build.sh "$out" "$out/server.pub"
# the header and the request to the server carry the same version
[ "$(od -An -tu4 -j12 -N4 "$out/app.bin" | tr -d ' ')" = 1234567 ]
grep -q '&fw=1234567' "$out/program/Nab.bin"
python3 test_unlzma.py "$out/program/Nab.bin"
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -std=c11 -ffreestanding -nostdlib \
	-Wno-array-bounds -DGUARD_PI3=0xB7A03004 -T ../boot/guard.ld ../boot/start.s ../boot/guard.c ../boot/slots.c -lgcc -o "$out/guard.elf"
arm-none-eabi-objcopy -O binary "$out/guard.elf" "$out/guard.bin"
python3 ../original/test_boot.py "$out/program" "$out" "$out/server.key"
