#!/bin/sh
# Violet's Wi-Fi code on the PC, against our access point; and the key unwrap.
# Needs gcc and the Python package cryptography.
set -eu
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
O=original
host() { # extra flags and sources
	gcc -g -w -fsanitize=address,undefined -fno-sanitize-recover=all -D_NAB_SIM -Itest/host \
		-I$O/inc -I$O/sys/inc test/wifi_host.c $O/src/net/*.c $O/src/usb/rt2501usb_buffer.c "$@"
}
host -o "$out/wifi_host"               # as the rescue is built
host -DWPA3 -DWPA3_NOISE_RAM=host_noise -include test/host_noise.h $O/src/wpa3/*.c -o "$out/wifi_host3" # as the application is
# the real rt2501_tx owns the buffers it is given: our stub does not free them
export PYTHONDONTWRITEBYTECODE=1 ASAN_OPTIONS=detect_leaks=0
python3 test/test_wpa.py "$out/wifi_host"
WPA3=1 python3 test/test_wpa.py "$out/wifi_host3"
for t in sae p256 sha256 cmac; do # the arithmetic, against the standards' own values
	gcc -std=c11 -g -w -fsanitize=address,undefined -fno-sanitize-recover=all -I$O/inc -Itest/wpa3 \
		test/wpa3/test_$t.c $O/src/wpa3/p256.c $O/src/wpa3/sae.c $O/src/wpa3/sha256.c $O/src/wpa3/cmac.c \
		-o "$out/$t"
	"$out/$t" >"$out/$t.log" || { cat "$out/$t.log"; exit 1; }
	echo "ok $t vectors"
done
gcc -std=c11 -Wall -Wextra -Werror -O1 -fPIC -shared -I$O/inc $O/src/net/aes128.c -o "$out/libunwrap.so"
python3 test/test_keywrap.py "$out/libunwrap.so"
# the owner's signing tool: a signature that verifies, a key never overwritten
python3 sign.py keygen "$out"
printf 'NAB1 a slot' >"$out/slot"
python3 sign.py sign "$out/update.key" "$out/slot" "$out/signed"
python3 -c 'import sys; from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey as K
d = open(sys.argv[1] + "/signed", "rb").read(); K.from_public_bytes(open(sys.argv[1] + "/update.pub", "rb").read()).verify(d[-64:], d[:-64])' "$out"
if python3 sign.py keygen "$out" 2>/dev/null; then echo "a key was overwritten" >&2; exit 1; fi
echo "ok signing tool"
