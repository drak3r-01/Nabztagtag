#!/bin/sh
# Builds the app's slot: Violet's firmware linked to run from external RAM,
# packed, behind a stub that unpacks it. NOT something to flash: nothing built
# here has run on a rabbit.
# Usage: build.sh <output directory> <server's public key, 32 raw bytes>
# The app only runs programs signed with that key.
set -eu
cd "$(dirname "$0")"
mkdir -p "$1"
out=$(cd "$1" && pwd)
[ "$(wc -c <"$2")" = 32 ] || { echo "the server's public key must be 32 bytes" >&2; exit 1; }
printf 'static const unsigned char program_pubkey[32] = {%s};\n' \
	"$(od -An -v -tu1 "$2" | tr -s ' \n' ',' | sed 's/^,//; s/,$//')" >"$out/progkey.h"
# TweetNaCl kicks the watchdog through this: verifying takes seconds
printf '#define WDT_KICK() do { *(volatile unsigned char *)0xB7E00000 = 0xC3; *(volatile unsigned char *)0xB7E00000 = 0x3C; } while (0)\n' >"$out/wdt.h"
here=$(pwd)
# above the VM's memory (0xD0010000 + 800 KB, inc/vm/vmem.h)
ram=0xD00E0000
probs=0xD00DC000

sed -e "s/ORIGIN = 0x08000000, LENGTH = 124k/ORIGIN = $ram, LENGTH = 128k/" \
    -e 's/ORIGIN = 0x10000000, LENGTH = 16k/ORIGIN = 0x10000030, LENGTH = 16k - 0x30/' \
    -e 's/KEEP(\*(\.intvec))/\/* the guard owns the vectors *\//' \
    -e 's/^SECTIONS$/SECTIONS/' -e '/^SECTIONS$/{n;a\  /DISCARD/ : { *(.intvec) }
}' ../original/sys/ml67q4051.ld >"$out/app.ld"
grep -q "$ram" "$out/app.ld" && grep -q 0x10000030 "$out/app.ld" || { echo "linker script not adapted" >&2; exit 1; }
# The version, in the slot header and told to the server (&fw=), which offers an
# update to a rabbit that has a lower one.
version=${VERSION:-$(date +%s)}
sed "s/(itoa HARDWARE)::nil;;/(itoa HARDWARE)::\"\&fw=$version\"::nil;;/" ../original/boot/boot.0.0.0.13.mtl >"$out/boot.mtl"
grep -q "&fw=$version" "$out/boot.mtl" || { echo "boot program not adapted" >&2; exit 1; }
sed -i 's/then strsub content 13 len;;/then strsub content 13 len+4+64;;/' "$out/boot.mtl"
grep -q 'strsub content 13 len+4+64;;' "$out/boot.mtl" || { echo "boot program not adapted" >&2; exit 1; }
BOOT_MTL="$out/boot.mtl" LDSCRIPT="$out/app.ld" CFLAGS_EXTRA="-DNAB_APP -I$here -I$out -include $out/wdt.h" LDFLAGS_EXTRA="-Wl,--gc-sections -Wl,-u,irq_handler -Wl,-u,swi_handler -Wl,-u,fiq_handler" SRC_EXTRA="$here/progsig.c $here/../rescue/tweetnacl/tweetnacl.c" ../original/build.sh "$out/program" >/dev/null

# Violet's firmware update writes from address 0, over the guard and the rescue
if arm-none-eabi-objdump -d "$out/program/Nab.elf" | grep -E '[[:space:]]bl?x?[[:space:]].*<(__)?flash_uc[_>]'; then
	echo "something still calls flash_uc: it would brick the rabbit" >&2; exit 1
fi
python3 pack.py "$out/program/Nab.bin" "$out/packed.bin"
printf '\t.section .packed, "a"\n\t.global packed\npacked:\n\t.incbin "%s"\n' "$out/packed.bin" >"$out/packed.s"
syms=$(arm-none-eabi-nm "$out/program/Nab.elf" | awk '$3 ~ /^(Reset_Handler|undef_handler|swi_handler|prefetch_handler|data_handler|irq_handler|fiq_handler)$/ {printf " -Wl,--defsym=%s=0x%s", $3, $1}')
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -std=c11 -ffreestanding -nostdlib -Wall -Wextra -Werror \
	-T stub.ld -Wl,--defsym=APP_RAM=$ram -Wl,--defsym=APP_PROBS=$probs -Wl,--defsym=VERSION=$version $syms \
	start.s unlzma.c "$out/packed.s" -lgcc -o "$out/app.elf"
arm-none-eabi-objcopy -O binary "$out/app.elf" "$out/app.raw"
python3 ../rescue/mkslot.py "$out/app.raw" "$out/app.bin"
size=$(wc -c <"$out/app.bin")
echo "app.bin: $size of $((68 * 1024)) bytes, $(wc -c <"$out/program/Nab.bin") unpacked, version $version"
[ "$size" -le $((68 * 1024)) ] || { echo "the app does not fit its slot" >&2; exit 1; }
