#!/bin/sh
# A remote update with the real binaries on the emulated chip: the old app has
# been told to update (test.sh covers that order), the rescue downloads and
# checks the new one, the guard starts it, and it runs. Needs what
# ../rescue/test_fallback.sh and test.sh need.
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
python3 keys.py "$out"
VERSION=1 ./build.sh "$out/old" "$out/server.pub" >/dev/null 2>&1
VERSION=2 ./build.sh "$out/new" "$out/server.pub" >/dev/null 2>&1
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -std=c11 -ffreestanding -nostdlib \
	-Wno-array-bounds -DGUARD_PI3=0xB7A03004 -T ../boot/guard.ld ../boot/start.s ../boot/guard.c ../boot/slots.c -lgcc -o "$out/guard.elf"
arm-none-eabi-objcopy -O binary "$out/guard.elf" "$out/guard.bin"
SUDO=; [ "$(id -u)" = 0 ] || SUDO=sudo
$SUDO "$(command -v python3)" ../rescue/test/test_fallback.py "$out" "$out" "$out/old/app.bin" "$out/new/app.bin"
# and the slot the rescue wrote starts and runs
cp "$out/guard.bin" "$out/new/guard.bin"
cp "$out/installed.bin" "$out/new/app.bin"
python3 ../original/test_boot.py "$out/new/program" "$out/new" "$out/server.key"
