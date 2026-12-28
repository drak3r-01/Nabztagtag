#!/bin/sh
# Tests of the rescue's portable code. Needs gcc, gcc-arm-none-eabi, root or
# sudo (for a TAP interface) and the Python package cryptography.
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
W="-std=c11 -Wall -Wextra -Werror"
gcc $W -g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all net.c portal.c test/fuzz_net.c -o "$out/fuzz"
"$out/fuzz"
# TweetNaCl is not ours to tidy: no -Werror for it
gcc -std=c11 -O2 -fPIC -c tweetnacl/tweetnacl.c -o "$out/tweetnacl.o"
gcc $W -O1 -fPIC -shared net.c portal.c update.c ../boot/slots.c test/harness.c "$out/tweetnacl.o" -o "$out/librescue.so"
SUDO=; [ "$(id -u)" = 0 ] || SUDO=sudo
$SUDO "$(command -v python3)" test/test_rescue.py "$out/librescue.so"
$SUDO "$(command -v python3)" test/test_portal.py "$out/librescue.so"
# how much of the rescue's 52 KB this takes on the real chip
for f in net.c portal.c update.c ../boot/slots.c tweetnacl/tweetnacl.c; do
	arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -ffunction-sections \
		-fdata-sections -c "$f" -o "$out/arm_$(basename "$f" .c).o"
done
printf 'void _start(void){} void randombytes(void){}\n' > "$out/s.c"
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -Os -c "$out/s.c" -o "$out/s.o"
arm-none-eabi-gcc -mcpu=arm7tdmi -mthumb -mthumb-interwork -nostartfiles -Wl,--gc-sections \
	-Wl,-e,_start -Wl,-u,net_init -Wl,-u,net_input -Wl,-u,net_poll -Wl,-u,net_get \
	-Wl,-u,net_get_result -Wl,-u,net_ip -Wl,-u,net_portal -Wl,-u,portal_apply -Wl,-u,update_apply "$out"/*arm_*.o "$out/s.o" \
	--specs=nosys.specs -lc_nano -o "$out/size.elf"
echo "network + signature + flash rules on ARM7: $(arm-none-eabi-size "$out/size.elf" | awk 'NR==2{print $1+$2}') bytes of code"
