#!/bin/sh
# Builds the guard and runs test/test_fallback.py. Same needs as test.sh, plus
# the Python package unicorn.
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -std=c11 -ffreestanding -nostdlib \
	-Wno-array-bounds -DGUARD_PI3=0xB7A03004 -T ../boot/guard.ld ../boot/start.s ../boot/guard.c ../boot/slots.c -lgcc -o "$out/guard.elf"
arm-none-eabi-objcopy -O binary "$out/guard.elf" "$out/guard.bin"
SUDO=; [ "$(id -u)" = 0 ] || SUDO=sudo
$SUDO "$(command -v python3)" test/test_fallback.py "$out" "$out"
