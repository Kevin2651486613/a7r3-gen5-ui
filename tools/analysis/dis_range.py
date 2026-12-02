import sys
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
path, start, end = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
with open(path, 'rb') as f:
    e = ELFFile(f)
    segs = [s for s in e.iter_segments() if s['p_type'] == 'PT_LOAD']
    for s in segs:
        if s['p_vaddr'] <= start < s['p_vaddr'] + s['p_filesz']:
            off = start - s['p_vaddr'] + s['p_offset']; break
    f.seek(off); code = f.read(end - start + 16)
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
for i in md.disasm(code, start):
    if i.address >= end: break
    print('%08x: %-7s %s' % (i.address, i.mnemonic, i.op_str))
