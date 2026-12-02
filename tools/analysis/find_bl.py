import sys, struct
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
path = sys.argv[1]; stubs = {int(x, 16): None for x in sys.argv[2].split(',')}
with open(path, 'rb') as f:
    e = ELFFile(f)
    text = e.get_section_by_name('.text')
    base = text['sh_addr']; data = text.data()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
def sext(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v
hits = []
for off in range(0, len(data) - 4, 2):
    hw1, hw2 = struct.unpack_from('<HH', data, off)
    if (hw1 & 0xF800) != 0xF000 or (hw2 & 0xC000) != 0xC000:
        continue
    kind = 'bl' if (hw2 & 0xD000) == 0xD000 else ('blx' if (hw2 & 0xD000) == 0xC000 else None)
    if kind is None:
        continue
    S = (hw1 >> 10) & 1; imm10 = hw1 & 0x3FF
    J1 = (hw2 >> 13) & 1; J2 = (hw2 >> 11) & 1; imm11 = hw2 & 0x7FF
    I1 = 1 - (J1 ^ S); I2 = 1 - (J2 ^ S)
    off25 = sext((S << 24) | (I1 << 23) | (I2 << 22) | (imm10 << 12) | (imm11 << 1), 25)
    addr = base + off
    pc = addr + 4
    if kind == 'blx':
        pc &= ~3
    tgt = pc + off25
    if tgt in stubs:
        hits.append((addr, kind, tgt))
print(path, 'hits:', len(hits))
for addr, kind, tgt in hits:
    print('  %s -> %08x at %08x' % (kind, tgt, addr))
