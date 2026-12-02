import sys, struct
from elftools.elf.elffile import ELFFile
path = sys.argv[1]; targets = [int(x, 0) for x in sys.argv[2:]]
raw = open(path, 'rb').read()
with open(path, 'rb') as f:
    e = ELFFile(f)
    text = e.get_section_by_name('.text'); base = text['sh_addr']; data = text.data()
hits = {t: [] for t in targets}
n = len(data)
for p in range(0, n - 4, 2):
    hw = struct.unpack_from('<H', data, p)[0]
    cand = []
    if (hw & 0xF800) == 0xA000:
        cand.append((base + p, ((base + p + 4) & ~3) + (hw & 0xFF) * 4))
    if (hw & 0xFF78) == 0x4478:
        rdn = (hw & 7) | (((hw >> 7) & 1) << 3)
        for back in range(2, 10, 2):
            q = p - back
            if q < 0: break
            hwq = struct.unpack_from('<H', data, q)[0]
            if (hwq & 0xF800) == 0x4800 and ((hwq >> 8) & 7) == (rdn & 7) and rdn < 8:
                litoff = ((base + q + 4) & ~3) + (hwq & 0xFF) * 4 - base
                v = struct.unpack_from('<I', data, litoff)[0]
                cand.append((base + p, (v + base + p + 4) & 0xffffffff))
                break
    for addr, tgt in cand:
        if tgt in hits:
            hits[tgt].append(addr)
for t in targets:
    print(hex(t), 'refs:', [hex(a) for a in hits[t]][:10])
