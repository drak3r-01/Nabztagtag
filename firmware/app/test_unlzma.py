"""The decoder against Python's LZMA encoder, then on damaged streams with the
buffers sized exactly, under the sanitizers.  Usage: python3 test_unlzma.py"""
import ctypes as C, lzma, os, random, subprocess, sys, tempfile

here = os.path.dirname(os.path.abspath(__file__))
FILTER = [{"id": lzma.FILTER_LZMA1, "preset": 9 | lzma.PRESET_EXTREME, "lc": 3, "lp": 0, "pb": 2}]
main = r'''
#include <stdio.h>
#include <stdlib.h>
#include "unlzma.h"
/* stdin: {u32 inlen, u32 outlen, stream}*; stdout: {i32 result, output}* */
int main(void)
{
	uint32_t h[2];
	static uint16_t probs[UNLZMA_PROBS];
	while (fread(h, 4, 2, stdin) == 2) {
		uint8_t *in = malloc(h[0] ? h[0] : 1), *out = calloc(h[1] ? h[1] : 1, 1);
		if (fread(in, 1, h[0], stdin) != h[0]) return 1;
		int32_t r = unlzma(in, h[0], out, h[1], probs);
		fwrite(&r, 4, 1, stdout);
		fwrite(out, 1, h[1], stdout);
		free(in); free(out);
	}
	return 0;
}
'''
random.seed(3)
def sample():
    n = random.choice([1, 2, 100, 5000, 70000])
    kind = random.randrange(3)
    if kind == 0:
        return os.urandom(n)
    if kind == 1:
        return bytes(random.choice(b"ab\0") for _ in range(n))
    words = [os.urandom(random.randrange(1, 40)) for _ in range(50)]
    return b"".join(random.choice(words) for _ in range(n // 10 + 1))[:n]

good = [(d, lzma.compress(d, format=lzma.FORMAT_RAW, filters=FILTER)) for d in (sample() for _ in range(40))]
good += [(d, lzma.compress(d, format=lzma.FORMAT_RAW, filters=FILTER)) for d in [open(f, "rb").read() for f in sys.argv[1:]]]
bad = []
for _ in range(600):
    d, z = random.choice(good[:40])
    z = bytearray(z)
    for _ in range(random.randrange(1, 5)):
        z[random.randrange(len(z))] = random.randrange(256)
    if random.random() < 0.3:
        z = z[:random.randrange(len(z))]
    bad.append((random.choice([len(d), len(d) // 2, len(d) + 100]), bytes(z)))

with tempfile.TemporaryDirectory() as tmp:
    open(tmp + "/main.c", "w").write(main)
    subprocess.run(["gcc", "-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover", "-Wall", "-Wextra",
                    "-Werror", "-I", here, here + "/unlzma.c", tmp + "/main.c", "-o", tmp + "/t"], check=True)
    cases = [(len(d), z) for d, z in good] + bad
    data = b"".join(len(z).to_bytes(4, "little") + n.to_bytes(4, "little") + z for n, z in cases)
    out = subprocess.run([tmp + "/t"], input=data, capture_output=True, check=True).stdout
at, refused = 0, 0
for i, (n, z) in enumerate(cases):
    result = int.from_bytes(out[at:at + 4], "little", signed=True)
    if i < len(good):
        assert result == 0 and out[at + 4:at + 4 + n] == good[i][0], "case %d" % i
    else:
        refused += result != 0
    at += 4 + n
assert at == len(out)
print("ok: %d streams unpacked exactly; %d damaged ones run cleanly, %d of them refused" % (len(good), len(bad), refused))
