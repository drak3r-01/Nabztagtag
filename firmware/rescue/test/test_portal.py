"""The setup page against a real Linux TCP client over a TAP interface, with
frames lost on purpose; then the address handed out, and what gets saved.
Needs root (TAP). Usage: sudo python3 test_portal.py <librescue.so>"""
import ctypes as C, fcntl, os, random, select, socket, struct, sys, threading, time, urllib.parse

lib = C.CDLL(sys.argv[1])
SEND = C.CFUNCTYPE(None, C.POINTER(C.c_uint8), C.POINTER(C.c_uint8), C.c_uint32)
random.seed(2)


class Settings(C.Structure):
    _fields_ = [("ssid", C.c_char * 33), ("key", C.c_char * 65), ("server", C.c_char * 41), ("crypt", C.c_uint8)]


tap = os.open("/dev/net/tun", os.O_RDWR)
fcntl.ioctl(tap, 0x400454CA, struct.pack("16sH22x", b"nabportal", 0x1002))
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
def ioctl_addr(req, ip):
    fcntl.ioctl(s, req, struct.pack("16sH2s4s8x", b"nabportal", 2, b"\0\0", socket.inet_aton(ip)))
ioctl_addr(0x8916, "192.168.1.2")
ioctl_addr(0x891C, "255.255.255.0")
fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"nabportal", 0x1 | 0x40))

mac = bytes([2, 0, 0, 0, 0, 0x42])
LOSS, lost, sent = 0.05, [0], []

@SEND
def send(dst, frame, n):
    f = C.string_at(frame, n)
    sent.append(f)
    if f[8 + 9:8 + 10] == b"\x11":
        return  # DHCP is checked from `sent`
    if random.random() < LOSS:
        lost[0] += 1
        return
    os.write(tap, C.string_at(dst, 6) + mac + f[6:8] + f[8:])

def deliver(frame, src):
    buf = (C.c_uint8 * len(frame)).from_buffer_copy(frame)
    lib.net_input(buf, len(frame), (C.c_uint8 * 6).from_buffer_copy(src), 1)

buf = C.create_string_buffer(4097)
lib.net_init((C.c_uint8 * 6).from_buffer_copy(mac), send, 1)
lib.net_portal(buf, 4096)

def pump(until, seconds=60):
    end = time.monotonic() + seconds
    while not until():
        assert time.monotonic() < end, "timed out"
        if select.select([tap], [], [], 0.02)[0]:
            f = os.read(tap, 2000)
            if f[12:14] not in (b"\x08\x00", b"\x08\x06"):
                continue
            if random.random() < LOSS:
                lost[0] += 1
                continue
            deliver(b"\xaa\xaa\x03\0\0\0" + f[12:], f[6:12])

# --- the address
def dhcp(kind):
    d = bytearray(240)
    d[0] = 1; d[4:8] = b"abcd"; d[28:34] = b"\x02\x11\x22\x33\x44\x55"; d[236:240] = b"\x63\x82\x53\x63"
    d += bytes([53, 1, kind, 255])
    u = struct.pack("!HHHH", 68, 67, 8 + len(d), 0) + d
    h = bytearray(struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(u), 0, 0, 64, 17, 0, b"\0" * 4, b"\xff" * 4))
    total = sum(struct.unpack("!10H", h))
    total = (total & 0xFFFF) + (total >> 16)
    h[10:12] = struct.pack("!H", ~total & 0xFFFF)
    sent.clear()
    deliver(b"\xaa\xaa\x03\0\0\0\x08\x00" + bytes(h) + u, b"\x02\x11\x22\x33\x44\x55")
    r = sent[0][8 + 28:]
    return r[0], r[4:8], socket.inet_ntoa(r[16:20]), r[240:243]

assert dhcp(1) == (2, b"abcd", "192.168.1.2", b"\x35\x01\x02")
assert dhcp(3) == (2, b"abcd", "192.168.1.2", b"\x35\x01\x05")

# --- the page
def exchange(*pieces):
    out = []
    def client():
        with socket.create_connection(("192.168.1.1", 80), timeout=40) as c:
            for piece in pieces:
                c.sendall(piece)
                time.sleep(0.3)
            data = b""
            while True:
                got = c.recv(4096)
                if not got:
                    break
                data += got
        out.append(data.decode())
    t = threading.Thread(target=client, daemon=True)
    t.start()
    pump(lambda: not t.is_alive())
    assert out, "the client failed"
    return out[0]

def post(fields, split):
    body = urllib.parse.urlencode(fields).encode()
    head = (b"POST / HTTP/1.1\r\nHost: 192.168.1.1\r\nUser-Agent: " + b"x" * 500 +
            b"\r\nContent-Type: application/x-www-form-urlencoded\r\nCONTENT-LENGTH: %d\r\n\r\n" % len(body))
    return exchange(head, body) if split else exchange(head + body)

result = Settings()
saved = lambda: lib.net_portal_result(C.byref(result))
good = {"s": "Maison & 1", "p": "mot de passe é%", "t": "4", "u": "192.168.1.10:8080/vl"}
for _ in range(4):
    page = exchange(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
    assert page.startswith("HTTP/1.0 200") and "name=u" in page and page.endswith("</form>"), page
    for bad in ({"p": "court"}, {"u": "nas.local"}, {"u": "300.1.1.1"}, {"t": "7"}, {"s": ""},
                {"s": "x" * 33}, {"u": "1.2.3.4/" + "x" * 40}):
        assert "refusé" in post({**good, **bad}, random.random() < 0.5) and not saved(), bad
assert "Enregistré" in post(good, True) and saved()
assert (result.ssid, result.key, result.server, result.crypt) == \
    (b"Maison & 1", good["p"].encode(), good["u"].encode(), 0x40)

# --- what is written: Violet's offsets, the rest of the sector untouched
conf = C.create_string_buffer(b"\x5a" * 4096, 4096)
lib.portal_apply(C.byref(result), bytes(range(32)), conf)
c = conf.raw
assert c[:21] == good["u"].encode() + b"\0" and c[41] == 1 and c[58:69] == b"Maison & 1\0"
assert c[90:92] == b"\0\x40" and c[92:92 + len(result.key) + 1] == result.key + b"\0"
assert c[175:207] == bytes(range(32)) and c[207] == 0x47
assert c[42:58] == b"\x5a" * 16 and c[208:] == b"\x5a" * (4096 - 208)

ip, port, path = C.c_uint32(), C.c_uint16(), C.create_string_buffer(56)
def parse(a):
    return lib.server_parse(a.ljust(40, b"\0"), C.byref(ip), C.byref(port), path), ip.value, port.value, path.value
assert parse(b"10.0.0.2") == (0, 0x0A000002, 80, b"/fw/app.bin")
assert parse(b"10.0.0.2:8080/vl/") == (0, 0x0A000002, 8080, b"/vl/fw/app.bin")
assert parse(b"10.0.0.2/" + b"a" * 31)[0] == 0
for a in (b"10.0.0", b"10.0.0.2:0", b"10.0.0.2x", b"10.0.0.2/a b", b""):
    assert parse(a)[0] == -1, a
print("ok: setup page served and saved over a real TCP stack with %d frames dropped" % lost[0])
