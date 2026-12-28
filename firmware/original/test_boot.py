"""Runs the built firmware on an emulated ARM7 from reset until the main loop has
turned a few times: memory is set up as the linker says, the boot program runs,
and the user stack stays inside its space. Peripherals are stubbed: hardware
start-up functions return at once and registers read 0. It does not test any
driver.  Usage: python3 test_boot.py <build directory>
With two more arguments, the output of ../app/build.sh next to a guard.bin and
the private key (32 raw bytes) of the server it was built for, it
starts from the guard instead: stub, unpacking, then the same checks, and the
guard's crash counter must come back to 0; and only programs that key signed
pass."""
import struct, subprocess, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, UC_HOOK_MEM_WRITE, UcError
from unicorn.arm_const import *

d = sys.argv[1]
app = sys.argv[2] if len(sys.argv) > 2 else None
image = open(d + "/Nab.bin", "rb").read()      # the program, wherever it runs
base = 0xD00E0000 if app else 0x08000000
flash = image
if app:
    flash = bytearray(b"\xFF" * 0x20000)
    for at, f in ((0, app + "/guard.bin"), (0xE000, app + "/app.bin")):
        b = open(f, "rb").read()
        flash[at:at + len(b)] = b
    flash = bytes(flash)
sym = {}
for line in subprocess.check_output(["arm-none-eabi-nm", d + "/Nab.elf"], text=True).split("\n"):
    f = line.split()
    if len(f) == 3:
        sym[f[2]] = int(f[0], 16)

IRAM, XRAM = 0x10000000, 0xD0000000
uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
for at in (0, 0x08000000):
    uc.mem_map(at, 0x20000)
    uc.mem_write(at, flash + b"\xFF" * (0x20000 - len(flash)))
uc.mem_map(IRAM, 0x4000)
uc.mem_write(IRAM, b"\xA5" * 0x4000)      # RAM is not zero at power on
uc.mem_map(XRAM, 0x100000)
uc.mem_write(XRAM, b"\xA5" * 0x100000)

def peripheral(u, access, addr, size, value, _):
    if not (addr >= 0x70000000):
        print("stray access at %#x from %#x" % (addr, u.reg_read(UC_ARM_REG_PC)))
        return False
    u.mem_map(addr & ~0xFFF, 0x1000)
    return True
uc.hook_add(UC_HOOK_MEM_UNMAPPED, peripheral)

def flash_write(u, access, addr, size, value, _):
    raise SystemExit("FAIL: write to flash at %#x from %#x" % (addr, u.reg_read(UC_ARM_REG_PC)))
for at in (0, 0x08000000):
    uc.hook_add(UC_HOOK_MEM_WRITE, flash_write, begin=at, end=at + 0x1FFFF)

# hardware start-up and polling that would wait for a chip that is not there
stubs = """init_uc_flash wdt_start init_spi init_led_rgb_driver init_i2c init_vlsi init_pwm
 stop_motor init_uart usbctrl_init usbhost_init rt2501_driver_install usbhost_events
 rt2501_receive rt2501_timer play_check rec_check set_led check_stack sysTimems
 __enable_interrupt __disable_interrupt
 putch_uart write_uc_flash get_adc_value vlsi_write_sci""".split()
if app:
    stubs.append("rt2501_state")
clock = [0]
turns = [0]
def ret(u, value):
    u.reg_write(UC_ARM_REG_R0, value)
    lr = u.reg_read(UC_ARM_REG_LR)
    u.reg_write(UC_ARM_REG_PC, lr)          # bit 0 keeps Thumb state

def stub(u, addr, size, name):
    value = 0
    if name == "sysTimems":
        clock[0] += 2000 if app else 20      # past the app's first minute
        value = clock[0]
    if name == "rt2501_state":
        value = 4                             # RT2501_S_CONNECTED
    if name == "rt2501_timer":
        turns[0] += 1
        if turns[0] == 20:
            u.emu_stop()
    ret(u, value)
for name in stubs:
    if name in sym:
        a = sym[name] & ~1
        uc.hook_add(UC_HOOK_CODE, stub, name, begin=a, end=a)

# every variable section in internal RAM, whatever the linker script calls it
ram = []
for line in subprocess.check_output(["arm-none-eabi-size", "-A", d + "/Nab.elf"], text=True).split("\n"):
    f = line.split()
    if len(f) == 3 and f[1].isdigit() and IRAM <= int(f[2]) < IRAM + 0x4000:
        ram.append((f[0], int(f[2]), int(f[1])))
for name, at, size in ram:
    assert at + size <= sym["__stack_start__"] - 0x1680, "FAIL: %s reaches the stacks" % name

def at_main(u, addr, size, _):
    if app:
        assert u.mem_read(base, len(image)) == image, "FAIL: unpacked program differs"
    for name, at, n in ram:
        if name != ".data":
            assert not any(u.mem_read(at, n)), "FAIL: %s is not zero at main" % name
    n = sym["_edata"] - sym["_data"]
    assert u.mem_read(sym["_data"], n) == image[sym["_etext"] - base:][:n], "FAIL: .data not copied"
uc.hook_add(UC_HOOK_CODE, at_main, begin=sym["main"] & ~1, end=sym["main"] & ~1)

reached = set()
for name in ("loaderInit", "interpGo", "netCb"):
    uc.hook_add(UC_HOOK_CODE, lambda u, a, s, n: reached.add(n), name, begin=sym[name] & ~1, end=sym[name] & ~1)

low = [sym["__stack_start__"]]
def stack(u, access, addr, size, value, _):
    low[0] = min(low[0], addr)
uc.hook_add(UC_HOOK_MEM_WRITE, stack, begin=sym["__bss_end__"], end=IRAM + 0x3FFF)

try:
    uc.emu_start(0, 0xFFFFFFFF, count=500_000_000)
except UcError as e:
    raise SystemExit("FAIL: %s at pc=%#x" % (e, uc.reg_read(UC_ARM_REG_PC)))
pc = uc.reg_read(UC_ARM_REG_PC)
assert turns[0] == 20, "FAIL: stuck near %#x after %d turns of the main loop" % (pc, turns[0])
assert {"loaderInit", "interpGo"} <= reached
assert low[0] >= sym["__heap_end__"], "FAIL: stacks went below their space: %#x" % low[0]
if app:
    magic, crashes = struct.unpack("<II", uc.mem_read(IRAM + 0x20, 8))
    assert (magic, crashes) == (0x48535243, 0), "FAIL: the crash counter is %d" % crashes
    print("ok: guard -> stub -> %d bytes unpacked in external RAM, crash counter cleared" % len(image))
if app:
    # only what the server's key signed may run
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.from_private_bytes(open(sys.argv[3], "rb").read())
    def call(name, *args):
        for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1), args):
            uc.reg_write(reg, v)
        uc.reg_write(UC_ARM_REG_LR, 0)
        uc.emu_start(sym[name] | 1, 0, timeout=120_000_000)
        assert uc.reg_read(UC_ARM_REG_PC) == 0, "FAIL: %s did not return" % name
        return uc.reg_read(UC_ARM_REG_R0)
    def accepted(sent):
        at = XRAM + 0xD8000            # outside the VM's memory
        uc.mem_write(at, sent)
        call("vmemPush", 1 + (call("vmemAllocString", at, len(sent)) << 1))
        return call("program_check")
    program = bytes(range(256)) * 60 + b"end"
    sign = lambda m: m[8:] + b"Mind" + key.sign(m)
    good = sign(b"NABPROG1" + program)
    assert accepted(good) == 1, "FAIL: a signed program was refused"
    flip = lambda i: good[:i] + bytes([good[i] ^ 1]) + good[i + 1:]
    for what, bad in (("altered", flip(100)), ("forged", flip(len(good) - 1)), ("cut", good[:-1]),
                      ("too short", good[:40]), ("untagged", program + b"Mind" + key.sign(program)),
                      ("unsigned", program + b"Mind")):
        assert accepted(bad) == 0, "FAIL: a program %s was accepted" % what
    assert low[0] >= sym["__heap_end__"], "FAIL: verifying overflows the stack: %#x" % low[0]
    print("ok: only programs signed by the server's key pass")
    # the server's "new firmware" order must lead to the rescue, not to the flash
    asked = []
    a = sym["reset_uc"] & ~1
    uc.hook_add(UC_HOOK_CODE, lambda u, *_: (asked.append(1), u.emu_stop()), begin=a, end=a)
    uc.reg_write(UC_ARM_REG_LR, 0)
    uc.emu_start(sym["sysFlash"] | 1, 0, count=100_000)
    assert asked and struct.unpack("<I", uc.mem_read(IRAM + 0x24, 4))[0] == 3, "FAIL: no restart into the rescue"
    print("ok: an update order restarts into the rescue")
# user stack: below the 0x480 + 0x200 bytes of the other modes' stacks
print("ok: booted, ran the boot program and 20 turns of the main loop (emulated);"
      " lowest stack address %#x, floor %#x" % (low[0], sym["__heap_end__"]))
