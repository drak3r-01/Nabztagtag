"""Runs the built guard on an emulated ARM7: which slot it starts, and that
interrupts reach that slot's handlers. Needs `pip install unicorn`."""
import struct, sys, zlib
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_CPSR, UC_ARM_REG_LR

guard = open(sys.argv[1], "rb").read()
RESCUE, APP, IO, RAM = 0x1000, 0xE000, 0xB7A00000, 0x10000000

def slot(base):
    # entry: "b ." ; irq handler at entry+4: "b ."
    entry = base + 48
    body = struct.pack("<I8I", 1, entry, *[entry + 4] * 7) + struct.pack("<II", 0xEAFFFFFE, 0xEAFFFFFE)
    return struct.pack("<III", 0x3142414E, 12 + len(body), zlib.crc32(body)) + body

def boot(pi3_addr, button=False, crashes=None, rescue=True, app=True):
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(0, 0x20000)
    uc.mem_map(RAM, 0x4000)
    uc.mem_map(pi3_addr & ~0xFFF, 0x1000)
    uc.mem_write(0, guard)
    if rescue: uc.mem_write(RESCUE, slot(RESCUE))
    if app: uc.mem_write(APP, slot(APP))
    uc.mem_write(pi3_addr, struct.pack("<I", 0 if button else 2))
    if crashes is not None:
        uc.mem_write(RAM + 0x20, struct.pack("<II", 0x48535243, crashes))
    stop = {RESCUE + 48: "rescue", APP + 48: "app"}
    seen = []
    def hook(u, addr, size, _):
        if addr in stop:
            seen.append(stop[addr]); u.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(0, 0x20000, count=20_000_000)
    return uc, (seen[0] if seen else None), struct.unpack("<I", uc.mem_read(RAM + 0x24, 4))[0]

pi3 = int(sys.argv[2], 0)
assert boot(pi3)[1:] == ("app", 1)
assert boot(pi3, button=True)[1:] == ("rescue", 0)
assert boot(pi3, crashes=2)[1:] == ("app", 3)
assert boot(pi3, crashes=3)[1:] == ("rescue", 0)
assert boot(pi3, app=False)[1] == "rescue"
assert boot(pi3, rescue=False, button=True)[1] == "app"
assert boot(pi3, rescue=False, app=False)[1] is None

# an IRQ taken while the app runs lands in the app's handler, registers intact
uc = boot(pi3)[0]
uc.reg_write(UC_ARM_REG_CPSR, 0xD2)          # IRQ mode, as the core does
uc.reg_write(UC_ARM_REG_SP, RAM + 0x3000)
uc.reg_write(UC_ARM_REG_LR, 0x1234)
uc.emu_start(0x18, APP + 52, count=100)
assert uc.reg_read(UC_ARM_REG_PC) == APP + 52
assert uc.reg_read(UC_ARM_REG_SP) == RAM + 0x3000
assert uc.reg_read(UC_ARM_REG_LR) == 0x1234
print("ok: guard boot choices and IRQ forwarding (emulated)")
