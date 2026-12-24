#!/bin/sh
# Rebuilds ../server/bootcode.bin, the program the rabbit downloads at each boot.
# Needs perl and python3. "build.sh --check" only compares with the committed file.
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
(cd sources && ../preproc.pl < main.mtl | ../preproc_remove_extra_protos.pl) > "$tmp/all.mtl"
PYTHONDONTWRITEBYTECODE=1 python3 compiler/mtl_comp.py "$tmp/all.mtl" -o "$tmp/bootcode.bin"
if [ "${1:-}" = --check ]; then
	cmp "$tmp/bootcode.bin" ../server/bootcode.bin
else
	cp "$tmp/bootcode.bin" ../server/bootcode.bin
fi
