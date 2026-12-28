"""The whole fallback on an emulated chip: the real guard and the real rescue
binaries, on a flash with no app and no settings. The guard starts the rescue,
which serves its setup page to a real TCP client, saves what was typed and
restarts; then it gets an address, downloads the signed app from a real HTTP server over a TAP
interface, checks it, writes it with its own flash routines, and restarts; the
guard then starts the app.

The radio is NOT emulated: associating is stubbed, and frames go straight to the
TAP interface. The flash controller is a model of the command sequences in
Violet's source. Needs root, `pip install unicorn cryptography`.
Usage: sudo python3 test_fallback.py <build dir with guard.bin> <rescue dir>
With two more arguments, old.bin and new.bin (app slots from ../../app/build.sh),
it replays a remote update instead: the old app runs, has been told to update
(the crash counter says so, as its sysFlash leaves it), and the rescue must
install the new one. The result is written to <rescue dir>/installed.bin."""
import fcntl, hashlib, http.client, http.server, os, select, socket, struct, subprocess, sys, tempfile, threading, time, urllib.parse, zlib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

guard_dir, work = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))

# --- keys, rescue, and the app the server offers
key = Ed25519PrivateKey.generate()
open(work + "/pub", "wb").write(key.public_key().public_bytes_raw())
subprocess.run([here + "/../build.sh", work, work + "/pub"], check=True, capture_output=True)
APP = 0xE000
rest = struct.pack("<I8I", 2, 0x08000000 + APP + 48, *[0x08000000 + APP + 52] * 7)
rest += struct.pack("<II", 0xEAFFFFFE, 0xEAFFFFFE) + os.urandom(30000)
slot = struct.pack("<III", 0x3142414E, 12 + len(rest), zlib.crc32(rest)) + rest
remote = sys.argv[3:5]
if remote:
    old, slot = (open(f, "rb").read() for f in remote)
update = slot + key.sign(slot)

sym, sizes = {}, {}
for line in subprocess.check_output(["arm-none-eabi-nm", "-S", work + "/rescue.elf"], text=True).split("\n"):
    f = line.split()
    if len(f) >= 3:
        sym[f[-1]] = int(f[0], 16) & ~1
    if len(f) == 4:
        sizes[f[-1]] = int(f[1], 16)

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        hits.append(self.path)
        if self.path != "/vl/fw/app.bin":
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Length", str(len(update)))
        self.end_headers()
        self.wfile.write(update)
    def log_message(self, *a): pass
hits = []

tap = os.open("/dev/net/tun", os.O_RDWR)
fcntl.ioctl(tap, 0x400454CA, struct.pack("16sH22x", b"nabtest", 0x1002))
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
SERVER, RABBIT = bytes([10, 99, 0, 1]), bytes([10, 99, 0, 2])
def address(ip):
    for req, a in ((0x8916, ip), (0x891C, bytes([255, 255, 255, 0]))):
        fcntl.ioctl(s, req, struct.pack("16sH2s4s8x", b"nabtest", 2, b"\0\0", a))
address(bytes([192, 168, 1, 2]))  # what the rabbit's own network hands out
fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"nabtest", 0x41))
server_mac = fcntl.ioctl(s, 0x8927, struct.pack("16s24x", b"nabtest"))[18:24]
httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 0), H)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
mac = bytes([2, 0, 0, 0, 0, 0x42])

# --- the flash: guard, rescue, empty app, settings never written
flash = bytearray(b"\xFF" * 0x20000)
def put(at, data): flash[at:at + len(data)] = data
put(0, open(guard_dir + "/guard.bin", "rb").read())
put(0x1000, open(work + "/rescue.bin", "rb").read())
put(0x1F000 + 300, b"not ours")
url = "10.99.0.1:%d/vl" % httpd.server_port
if remote:
    put(0xE000, old)
    conf = bytearray(4096)  # as the setup page saved it
    conf[0:len(url)] = url.encode()
    conf[41] = 1; conf[58:65] = b"Terrier"; conf[91] = 0x20; conf[207] = 0x47
    put(0x1F000, conf)
guard_and_rescue = bytes(flash[:APP])

IRAM, XRAM, RX = 0x10000000, 0xD0000000, 0xD00F0000
uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
for base in (0, 0x08000000):
    uc.mem_map(base, 0x20000)
    uc.mem_write(base, bytes(flash))
uc.mem_map(IRAM, 0x4000)
uc.mem_map(XRAM, 0x100000)
uc.mem_map(0xB7A03000, 0x1000)
uc.mem_write(0xB7A03004, struct.pack("<I", 2))  # head button not held

from unicorn import UC_HOOK_MEM_UNMAPPED
def stray(u, access, addr, size, value, _):
    """Peripheral registers, mapped as they are touched; anything else is a bug."""
    if addr >= 0x70000000:
        u.mem_map(addr & ~0xFFF, 0x1000)
        return True
    print("stray access %#x from pc %#x" % (addr, u.reg_read(UC_ARM_REG_PC)))
    return False
uc.hook_add(UC_HOOK_MEM_UNMAPPED, stray)

# --- flash controller
state, dirty, erases = [], [], [0]
def flash_write(u, access, addr, size, value, _):
    off = addr - 0x08000000
    value &= 0xFF
    dirty.append((off, size))
    if state[-1:] == ["program"] or (state and state[0] == "programming"):
        if state[0] != "programming":
            state[:] = ["programming", 0]
        assert size == 1 and off >= APP, "program at %#x" % off
        flash[off] &= value
        state[1] += 1
        if state[1] == 4:
            state.clear()
        return
    step = (off, value)
    if step == (0x15554, 0xAA) or step == (0x0AAA8, 0x55):
        state.append("key")
    elif off == 0x15554 and value == 0x80:
        state.append("erase")
    elif off == 0x15554 and value == 0xA0:
        state.append("program")
    elif value == 0x30 and "erase" in state:
        assert off >= APP, "erase at %#x" % off
        if off == 0x1F000:
            installed[0] = True  # the settings: a restart follows
        flash[off:off + 0x1000] = b"\xFF" * 0x1000
        dirty.append((off, 0x1000))
        erases[0] += 1
        state.clear()
    else:
        raise AssertionError("unexpected write %#x to flash %#x" % (value, off))
uc.hook_add(UC_HOOK_MEM_WRITE, flash_write, begin=0x08000000, end=0x0801FFFF)
def restore(u, addr, size, _):
    """A command write does not change the flash: put the model's bytes back."""
    while dirty:
        off, n = dirty.pop()
        for base in (0, 0x08000000):
            u.mem_write(base + off, bytes(flash[off:off + n]))
uc.hook_add(UC_HOOK_CODE, restore, begin=IRAM, end=IRAM + 0x3FFF)

# --- what stands in for hardware
def word(a): return struct.unpack("<I", uc.mem_read(a, 4))[0]
t0 = time.monotonic()
def now(): return int((time.monotonic() - t0) * 1000) + 1
incoming, installed, modes = [], [False], []

def ipsum(b):
    s = sum(struct.unpack("!%dH" % (len(b) // 2), b))
    while s >> 16: s = (s & 0xFFFF) + (s >> 16)
    return ~s & 0xFFFF

def send(f, dst):
    ethertype, p = f[6:8], f[8:]
    if ethertype == b"\x08\x00" and p[9] == 17 and p[22:24] == b"\x00\x43":  # DHCP
        d = p[28:]
        kind = d[d.index(b"\x63\x82\x53\x63") + 6]
        r = bytearray(240)
        r[0] = 2; r[4:8] = d[4:8]; r[16:20] = RABBIT; r[28:34] = mac; r[236:240] = b"\x63\x82\x53\x63"
        r += bytes([53, 1, 2 if kind == 1 else 5, 1, 4, 255, 255, 255, 0, 54, 4]) + SERVER + b"\xff"
        udp = struct.pack("!HHHH", 67, 68, 8 + len(r), 0) + r
        h = bytearray(struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0, SERVER, b"\xff" * 4))
        h[10:12] = struct.pack("!H", ipsum(bytes(h)))
        incoming.append((b"\xaa\xaa\x03\0\0\0\x08\x00" + bytes(h) + udp, server_mac))
    else:
        os.write(tap, dst + mac + ethertype + p)

def ret(value=0):
    uc.reg_write(UC_ARM_REG_R0, value)
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

def receive():
    if not incoming and select.select([tap], [], [], 0.001)[0]:
        f = os.read(tap, 2000)
        if f[:6] in (mac, b"\xff" * 6) and f[12:14] in (b"\x08\x00", b"\x08\x06"):
            incoming.append((b"\xaa\xaa\x03\0\0\0" + f[12:], f[6:12]))
    if not incoming:
        return ret(0)
    data, src = incoming.pop(0)
    uc.mem_write(RX, struct.pack("<II", 0, len(data)) + src + mac + data)
    ret(RX)

def stub(u, addr, size, name):
    if name == "rt2501_receive":
        receive()
    elif name == "rt2501_send":
        send(bytes(u.mem_read(u.reg_read(UC_ARM_REG_R0), u.reg_read(UC_ARM_REG_R1))),
             bytes(u.mem_read(u.reg_read(UC_ARM_REG_R2), 6)))
        ret(1)
    elif name == "usbhost_events":
        u.mem_write(sym["counter_timer"], struct.pack("<I", now()))  # the timer interrupt
        ret()
    elif name == "rt2501_driver_install":
        u.mem_write(sym["rt2501_mac"], mac)  # the real driver reads it from the radio
        ret(0)
    elif name == "rescue_join":
        ret(0)
    elif name == "__disable_interrupt":
        lr = u.reg_read(UC_ARM_REG_LR) & ~1
        if installed[0] and any(sym[f] <= lr < sym[f] + sizes[f] for f in ("main", "setup_page") if f in sizes):
            u.emu_stop()  # main() or the setup page now waits for the watchdog to restart the chip
        else:
            ret()
    elif name == "rt2501_setmode":
        ssid = u.reg_read(UC_ARM_REG_R1)
        modes.append((u.reg_read(UC_ARM_REG_R0), bytes(u.mem_read(ssid, 14)) if ssid else b""))
        ret()
    else:
        if name == "update_apply":
            installed[0] = True
            return
        ret()
for name in """wdt_start init_spi init_led_rgb_driver set_led usbctrl_init usbhost_init
        rt2501_driver_install usbhost_events rt2501_timer rt2501_receive rt2501_send hcd_free
        disable_ohci_irq enable_ohci_irq __enable_interrupt __disable_interrupt rescue_join
        update_apply rt2501_setmode""".split():
    if name in sym:
        uc.hook_add(UC_HOOK_CODE, stub, name, begin=sym[name], end=sym[name])
    else:
        assert name in ("set_led", "rt2501_timer", "disable_ohci_irq", "enable_ohci_irq"), name + " was inlined away"

started = []
def app_entry(u, addr, size, _):
    started.append(addr); u.emu_stop()
uc.hook_add(UC_HOOK_CODE, app_entry, begin=0x08000000 + APP + 48, end=0x08000000 + APP + 48)

def run(seconds=240):
    pc, end = 0, time.monotonic() + seconds
    uc.reg_write(UC_ARM_REG_CPSR, 0xD3)
    while time.monotonic() < end:
        uc.emu_start(pc, 0xFFFFFFFF, count=2_000_000)
        if started or (installed[0] and uc.reg_read(UC_ARM_REG_PC) in (sym["__disable_interrupt"],)):
            return
        pc = uc.reg_read(UC_ARM_REG_PC) | (1 if uc.reg_read(UC_ARM_REG_CPSR) & 0x20 else 0)
    raise SystemExit("FAIL: timed out at %#x, requests %s" % (uc.reg_read(UC_ARM_REG_PC), hits))

if remote:
    address(SERVER)
    uc.mem_write(IRAM + 0x20, struct.pack("<II", 0x48535243, 3))
    saved = bytes(conf)
else:
    typed = {"s": "Terrier", "p": "carotte et foin", "t": "4", "u": url}
    answers = []
    def visitor():
        for _ in range(60):  # until the rabbit is up, as a phone that rejoins
            c = http.client.HTTPConnection("192.168.1.1", timeout=200)
            try:
                c.request("POST", "/", urllib.parse.urlencode(typed))
                break
            except OSError:
                time.sleep(1)
        answers.append(c.getresponse().read().decode())
    t = threading.Thread(target=visitor, daemon=True)
    t.start()
    run()
    t.join(10)
    assert answers and "Enregistré" in answers[0], "the setup page did not answer"
    assert modes[0][1] == b"Nabaztag-0042\0" and len(modes) == 2, modes
    conf = bytes(flash[0x1F000:])
    assert conf[:len(url) + 1] == url.encode() + b"\0" and conf[41] == 1 and conf[58:66] == b"Terrier\0"
    assert conf[91] == 0x40 and conf[92:108] == b"carotte et foin\0" and conf[207] == 0x47
    assert conf[175:207] == hashlib.pbkdf2_hmac("sha1", b"carotte et foin", b"Terrier", 4096, 32)
    assert conf[300:308] == b"not ours", "bytes we do not know about were lost"
    assert bytes(flash[:APP]) == guard_and_rescue and not hits
    address(SERVER)
    installed[0] = False

run()
assert installed[0] and not started, "the rescue did not get as far as installing"
assert bytes(flash[APP:APP + len(slot)]) == slot, "app slot is not what was signed"
assert bytes(flash[:APP]) == guard_and_rescue, "guard or rescue changed"
assert bytes(flash[0x1F000:]) == (saved if remote else bytes(conf)), "settings changed"

# the watchdog fires: reset, internal RAM kept
installed[0] = False
run()
assert started, "the guard did not start the new app"
if not remote:
    print("ok: guard -> rescue -> setup page, saved -> restart -> DHCP, HTTP, signature, %d sectors written -> restart -> guard -> app (emulated chip)" % (erases[0] - 1))
else:
    open(work + "/installed.bin", "wb").write(flash[APP:APP + len(slot)])
    print("ok: told to update -> rescue -> DHCP, HTTP, signature, %d sectors written -> guard -> new app (emulated chip)" % erases[0])
