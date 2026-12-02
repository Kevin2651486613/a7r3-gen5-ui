#!/usr/bin/env python3
"""以 ZV-1M2 原版 libIMDB.so 爲基準生成 A7R3 用 IMDB（只禁用 6 個無用模塊，與 ZVE10 語義一致）。
ZV-1M2 的 Application_System_Init 已指向 appFwBoot.so（psid 0x83），故不做 testcmd 重定向。
記錄偏移通過字符串反查：字符串偏移處被指針引用，記錄基址 = 指針位置 - 16（f_ptr 在 +16），mode 在 +8。
輸出：build/libIMDB_zv1m2.so。
"""
import hashlib, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = Path("/path/to/a7r3-qemu-main/固件/zv1m2 2.01/extracted/partitions/nflasha15/lib/libIMDB.so")
OUT = HERE / "build" / "libIMDB_zv1m2.so"
DISABLE = [b"/kmod/sata_drv.ko", b"libInfraEthernetService.so", b"libgps_rsrc.so", b"libgps.so", b"libfan.so", b"/usr/local/lib/libVssApp.so"]
TAGS_OK = {0x10000001, 0x20000002, 0x20000004}
def main():
    raw = bytearray(SRC.read_bytes())
    print("base", SRC.name, len(raw), "bytes sha256", hashlib.sha256(raw).hexdigest()[:16])
    for name in DISABLE:
        so = raw.find(name); assert so >= 0, f"string not found: {name!r}"
        refs = [p for p in range(0, len(raw) - 3, 4) if struct.unpack_from('<I', raw, p)[0] == so]
        assert len(refs) == 1, f"{name!r}: expected 1 record ref, got {len(refs)}"
        base = refs[0] - 16
        tag = struct.unpack_from('<I', raw, base)[0]
        assert tag in TAGS_OK, f"{name!r}: unexpected tag 0x{tag:08x} at 0x{base:04x}"
        old = struct.unpack_from('<I', raw, base + 8)[0]
        struct.pack_into('<I', raw, base + 8, 0)
        print(f"disable {name.decode():30s} rec 0x{base:04x} tag 0x{tag:08x} mode 0x{old:08x} -> 0")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(bytes(raw))
    print("wrote", OUT, "sha256", hashlib.sha256(bytes(raw)).hexdigest()[:16])
if __name__ == "__main__":
    sys.exit(main())
