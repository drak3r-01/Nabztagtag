"""The rescue's own code against a real Linux TCP stack and HTTP server, over a
TAP interface with frames lost on purpose, then the signature check and the
flash writer. Needs root (TAP), `pip install cryptography`.
Usage: sudo python3 test_rescue.py <librescue.so>"""
import ctypes as C, fcntl, http.server, os, random, select, struct, subprocess, sys, threading, time, zlib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

lib = C.CDLL(sys.argv[1])
SEND = C.CFUNCTYPE(None, C.POINTER(C.c_uint8), C.POINTER(C.c_uint8), C.c_uint32)
random.seed(1)

# --- the update file the server will offer
body = bytes(random.getrandbits(8) for _ in range(60000))
rest = struct.pack("<I8I", 7, *[0xE000 + 48] * 8) + body
slot = struct.pack("<III", 0x3142414E, 12 + len(rest), zlib.crc32(rest)) + rest
key = Ed25519PrivateKey.generate()
pk = key.public_key().public_bytes_raw()
update = slot + key.sign(slot)

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/fw.bin":
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Length", str(len(update)))
        self.end_headers()
        self.wfile.write(update)
    def log_message(self, *a): pass

tap = os.open("/dev/net/tun", os.O_RDWR)
fcntl.ioctl(tap, 0x400454CA, struct.pack("16sH22x", b"nabtest", 0x1002))  # TAP, no packet info
SERVER, RABBIT = bytes([10, 99, 0, 1]), bytes([10, 99, 0, 2])
fcntl_sock = __import__("socket")
s = fcntl_sock.socket(fcntl_sock.AF_INET, fcntl_sock.SOCK_DGRAM)
def ioctl_addr(req, ip):
    fcntl.ioctl(s, req, struct.pack("16sH2s4s8x", b"nabtest", 2, b"\0\0", ip))
ioctl_addr(0x8916, SERVER)                      # SIOCSIFADDR
ioctl_addr(0x891C, bytes([255, 255, 255, 0]))   # SIOCSIFNETMASK
fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"nabtest", 0x1 | 0x40))  # up
server_mac = fcntl.ioctl(s, 0x8927, struct.pack("16s24x", b"nabtest"))[18:24]
httpd = http.server.ThreadingHTTPServer(("10.99.0.1", 0), H)
threading.Thread(target=httpd.serve_forever, daemon=True).start()

mac = bytes([2, 0, 0, 0, 0, 0x42])
LOSS = 0.03
lost = [0]

def ipsum(b):
    s = sum(struct.unpack("!%dH" % (len(b) // 2), b))
    while s >> 16: s = (s & 0xFFFF) + (s >> 16)
    return ~s & 0xFFFF

def deliver(frame, src):
    buf = (C.c_uint8 * len(frame)).from_buffer_copy(frame)
    lib.net_input(buf, len(frame), (C.c_uint8 * 6).from_buffer_copy(src), now())

pending = []
def dhcp(ip):
    """The DHCP server of the test, answering the rabbit's own messages."""
    udp = ip[20:]; d = udp[8:]
    kind = d[d.index(b"\x63\x82\x53\x63") + 6]
    reply = bytearray(240)
    reply[0] = 2; reply[4:8] = d[4:8]; reply[16:20] = RABBIT; reply[28:34] = mac
    reply[236:240] = b"\x63\x82\x53\x63"
    reply += bytes([53, 1, 2 if kind == 1 else 5, 1, 4, 255, 255, 255, 0, 54, 4]) + SERVER + b"\xff"
    u = struct.pack("!HHHH", 67, 68, 8 + len(reply), 0) + reply
    h = bytearray(struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(u), 0, 0, 64, 17, 0, SERVER, b"\xff" * 4))
    h[10:12] = struct.pack("!H", ipsum(bytes(h)))
    pending.append(b"\xaa\xaa\x03\0\0\0\x08\x00" + bytes(h) + u)

@SEND
def send(dst, frame, n):
    f = C.string_at(frame, n)
    if random.random() < LOSS:
        lost[0] += 1; return
    ethertype, p = f[6:8], f[8:]
    if ethertype == b"\x08\x00" and p[9] == 17 and p[22:24] == b"\x00\x43":
        return dhcp(p)
    os.write(tap, C.string_at(dst, 6) + mac + ethertype + p)

t0 = time.monotonic()
def now(): return int((time.monotonic() - t0) * 1000) + 1

lib.net_ip.restype = C.c_uint32
lib.net_init((C.c_uint8 * 6).from_buffer_copy(mac), send, 12345)

def run(until, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        lib.net_poll(now())
        while pending:
            deliver(pending.pop(0), server_mac)
        if select.select([tap], [], [], 0.02)[0]:
            f = os.read(tap, 2000)
            if f[:6] not in (mac, b"\xff" * 6) or f[12:14] not in (b"\x08\x00", b"\x08\x06"):
                continue
            if random.random() < LOSS:
                lost[0] += 1; continue
            deliver(b"\xaa\xaa\x03\0\0\0" + f[12:], f[6:12])
        r = until()
        if r: return r
    raise SystemExit("FAIL: timed out")

run(lambda: lib.net_ip())
assert lib.net_ip() == int.from_bytes(RABBIT, "big")

def get(path, cap=70000):
    buf, n = C.create_string_buffer(cap), C.c_uint32()
    lib.net_get(C.c_uint32(int.from_bytes(SERVER, "big")), C.c_uint16(httpd.server_port), path, buf, cap)
    result = run(lambda: lib.net_get_result(C.byref(n)))
    return result, buf.raw[:n.value]

assert get(b"/missing")[0] == -1
assert get(b"/fw.bin", cap=1000)[0] == -1
for _ in range(5):
    result, data = get(b"/fw.bin")
    assert result == 1 and data == update, (result, len(data))

work = C.create_string_buffer(2 * len(update))
def apply(f, k=pk):
    return lib.test_update(f, len(f), k, work)
bad = bytearray(update); bad[1000] ^= 1
assert apply(bytes(bad)) == -1 and lib.test_erases() == 0
assert apply(update[:-4]) == -1 and lib.test_erases() == 0
assert apply(update, Ed25519PrivateKey.generate().public_key().public_bytes_raw()) == -1 and lib.test_erases() == 0
assert apply(data) == 0 and lib.test_valid()
lib.test_app.restype = C.c_void_p
assert C.string_at(lib.test_app(), len(slot)) == slot
print("ok: DHCP and 5 downloads of %d bytes over a real TCP stack with %d frames dropped;"
      " signed update written, altered or foreign ones refused" % (len(update), lost[0]))
