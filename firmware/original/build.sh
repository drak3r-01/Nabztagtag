#!/bin/sh
# Builds Violet's firmware (as ported to GCC by RedoXyde) with a current
# compiler. This is the starting point of the new firmware, NOT something to
# flash: nothing built here has run on a rabbit.
# Needs gcc-arm-none-eabi with newlib, and python3.
set -eu
cd "$(dirname "$0")"
out=${1:-$(mktemp -d)}
mkdir -p "$out"

# the boot program, embedded as a byte array
PYTHONDONTWRITEBYTECODE=1 python3 ../../bytecode/compiler/mtl_comp.py "${BOOT_MTL:-boot/boot.0.0.0.13.mtl}" -o "$out/boot.bin"
python3 - "$out" <<'PY'
import sys
d = open(sys.argv[1] + "/boot.bin", "rb").read()
# the compiler writes the 13-byte "amber..." header of a downloaded program; the VM
# wants the program alone
assert d[:5] == b"amber"
d = d[13:]
open(sys.argv[1] + "/dumpbc.c", "w").write(
    '#include <stdint.h>\n'
    'const uint8_t dumpbc[] __attribute__((section(".bytecode.boot"), aligned(4))) = {%s};\n'
    % ",".join(map(str, d)))
PY

# the flags of RedoXyde's Makefile, without the debug options
CFLAGS="--specs=nosys.specs -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi \
 -fdata-sections -ffunction-sections -fno-exceptions -fno-delete-null-pointer-checks -DWPA3 -Iinc -Isys/inc ${CFLAGS_EXTRA:-}"
objs=
for f in src/*.c src/*/*.c sys/src/*.c "$out/dumpbc.c" sys/asm/*.s ${SRC_EXTRA:-}; do
	o="$out/$(basename "$f").o"
	case $f in
	*.s)	# Windows line endings break line continuations for GNU as
		tr -d '\r' <"$f" | sed -e :a -e '/\\$/{N;s/\\\n//;ba' -e '}' >"$out/$(basename "$f")"
		f="$out/$(basename "$f")" ;;
	esac
	arm-none-eabi-gcc $CFLAGS -c "$f" -o "$o"
	objs="$objs $o"
done
arm-none-eabi-gcc --specs=nosys.specs -nostartfiles -mcpu=arm7tdmi -mthumb -mthumb-interwork \
	-T "${LDSCRIPT:-sys/ml67q4051.ld}" ${LDFLAGS_EXTRA:-} -Wl,-Map,"$out/Nab.map" $objs -lc_nano -o "$out/Nab.elf"
arm-none-eabi-objcopy -O binary "$out/Nab.elf" "$out/Nab.bin"
echo "Nab.bin: $(wc -c <"$out/Nab.bin") of $((124 * 1024)) bytes"
