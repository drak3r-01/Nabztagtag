#!/bin/sh
# Builds the guard and runs the tests. Needs gcc, gcc-arm-none-eabi and the
# Python package unicorn.   Usage: build.sh [directory to keep guard.bin in]
set -eu
if [ $# -gt 0 ]; then
	out=$(mkdir -p "$1" && cd "$1" && pwd)
else
	out=$(mktemp -d)
	trap 'rm -rf "$out"' EXIT
fi
cd "$(dirname "$0")"
# address of the head button's input port, from Violet's chip header
PI3=0xB7A03004
gcc -std=c11 -Wall -Wextra -Werror -O1 -fsanitize=address,undefined \
	boot/slots.c test/test_slots.c -o "$out/test_slots"
"$out/test_slots"
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -std=c11 -Wall -Wextra -Werror \
	-ffreestanding -nostdlib -Wno-array-bounds -DGUARD_PI3="$PI3" \
	-T boot/guard.ld boot/start.s boot/guard.c boot/slots.c -lgcc -o "$out/guard.elf"
arm-none-eabi-objcopy -O binary "$out/guard.elf" "$out/guard.bin"
echo "guard: $(wc -c < "$out/guard.bin") of 4096 bytes"
python3 test/test_guard.py "$out/guard.bin" "$PI3"
