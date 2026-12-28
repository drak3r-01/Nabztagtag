#!/bin/sh
# Violet's Wi-Fi code on the PC, against our access point; and the key unwrap.
# Needs gcc and the Python package cryptography.
set -eu
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
O=original
gcc -g -w -fsanitize=address,undefined -fno-sanitize-recover=all -D_NAB_SIM -Itest/host \
	-I$O/inc -I$O/sys/inc test/wifi_host.c $O/src/net/*.c $O/src/usb/rt2501usb_buffer.c -o "$out/wifi_host"
# the real rt2501_tx owns the buffers it is given: our stub does not free them
ASAN_OPTIONS=detect_leaks=0 python3 test/test_wpa.py "$out/wifi_host"
gcc -std=c11 -Wall -Wextra -Werror -O1 -fPIC -shared -I$O/inc $O/src/net/aes128.c -o "$out/libunwrap.so"
python3 test/test_keywrap.py "$out/libunwrap.so"
