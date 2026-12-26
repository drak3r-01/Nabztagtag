"""key_unwrap against the RFC 3394 vector and Python's implementation.
Usage: python3 test_keywrap.py <library>"""
import ctypes as C, os, random, sys
from cryptography.hazmat.primitives.keywrap import aes_key_wrap

lib = C.CDLL(sys.argv[1])

def unwrap(kek, data):
    out = C.create_string_buffer(max(len(data) - 8, 1))
    return lib.key_unwrap(kek, data, len(data), out), out.raw[:max(len(data) - 8, 0)]

kek = bytes(range(16))
assert unwrap(kek, bytes.fromhex("1FA68B0A8112B447AEF34BD8FB5A7B829D3E862371D2CFE5")) == \
    (0, bytes.fromhex("00112233445566778899AABBCCDDEEFF"))
random.seed(3)
for _ in range(2000):
    kek, key = os.urandom(16), os.urandom(8 * random.randint(2, 30))
    wrapped = bytearray(aes_key_wrap(kek, key))
    assert unwrap(kek, bytes(wrapped)) == (0, key)
    wrapped[random.randrange(len(wrapped))] ^= 1 << random.randrange(8)
    assert unwrap(kek, bytes(wrapped)) == (-1, bytes(len(key)))
for bad in (16, 23, 25, 1032):
    assert unwrap(kek, bytes(bad))[0] == -1
print("ok: key unwrap matches RFC 3394 and 2000 random cases; altered data is refused")
