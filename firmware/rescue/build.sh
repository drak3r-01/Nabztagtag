#!/bin/sh
# Builds the rescue slot:  build.sh <output dir> <public key file, 32 raw bytes>
# Not to be flashed: it has only run on an emulated chip.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$(mkdir -p "$1" && cd "$1" && pwd)
[ "$(wc -c <"$2")" = 32 ] || { echo "the public key must be 32 bytes" >&2; exit 1; }
printf 'static const unsigned char update_pubkey[32] = {%s};\n' \
	"$(od -An -v -tu1 "$2" | tr -s ' \n' ',' | sed 's/^,//; s/,$//')" >"$out/pubkey.h"
o=$here/../original
cd "$here"
CFLAGS="--specs=nosys.specs -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi \
 -fdata-sections -ffunction-sections -fno-exceptions -fno-delete-null-pointer-checks -DNDEBUG \
 -I$o/inc -I$o/sys/inc -I$out"
objs=
compile() { # source, extra flags
	f=$1; shift
	arm-none-eabi-gcc $CFLAGS "$@" -c "$f" -o "$out/$(echo "$f" | tr /. __).o"
	objs="$objs $out/$(echo "$f" | tr /. __).o"
}
# Violet's drivers as they are, at the optimisation level they were proven with
for f in "$o"/src/hal/led.c "$o"/src/hal/spi.c "$o"/src/main.c "$o"/src/net/*.c \
	"$o"/src/usb/*.c "$o"/src/utils/delay.c "$o"/src/utils/mem.c "$o"/src/utils/sys.c "$o"/src/utils/debug.c \
	"$o"/sys/src/irq.c; do
	case $f in
	*/main.c) compile "$f" -O1 -Dmain=violet_main ;;
	*) compile "$f" -O1 ;;
	esac
done
for s in "$o"/sys/asm/*.s; do # CRLF and "\" continuations, see original/build.sh
	tr -d '\r' <"$s" | sed -e :a -e '/\\$/{N;s/\\\n//;ba' -e '}' >"$out/$(basename "$s")"
	compile "$out/$(basename "$s")"
done
for f in main.c net.c portal.c update.c flash.c ../boot/slots.c; do
	compile "$f" -Wall -Wextra -Werror -isystem "$o/inc"
done
printf '#define WDT_KICK() do { *(volatile unsigned char *)0xB7E00000 = 0xC3; *(volatile unsigned char *)0xB7E00000 = 0x3C; } while (0)\n' >"$out/wdt.h"
compile tweetnacl/tweetnacl.c -include "$out/wdt.h"
compile header.s
arm-none-eabi-gcc --specs=nosys.specs -nostartfiles -mcpu=arm7tdmi -mthumb -mthumb-interwork \
	-T rescue.ld -Wl,--gc-sections -Wl,--wrap=sprintf -Wl,-u,main -Wl,-Map,"$out/rescue.map" $objs -lc_nano -o "$out/rescue.elf"
arm-none-eabi-objcopy -O binary "$out/rescue.elf" "$out/rescue.raw"
python3 mkslot.py "$out/rescue.raw" "$out/rescue.bin"
echo "rescue.bin: $(wc -c <"$out/rescue.bin") of $((52 * 1024)) bytes"
[ "$(wc -c <"$out/rescue.bin")" -le $((52 * 1024)) ] || { echo "the rescue does not fit its slot" >&2; exit 1; }
