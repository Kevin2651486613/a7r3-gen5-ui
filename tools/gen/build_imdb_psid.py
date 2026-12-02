#!/usr/bin/env python3
"""v16 實驗：在 v15 的 IMDB（build/libIMDB_g5.so）上，把 Application_System_Init 記錄的 me_psid 從 0x83 改回 A7R3 原廠 0x07fb0083。
記錄通過 appFwBoot.so 字符串的指針反查（f_ptr 在 +16，me_psid 在 +12），斷言 tag=0x20000004 且當前 psid=0x83。
輸出：build/libIMDB_psid.so。
"""
import hashlib, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = HERE / "build" / "libIMDB_g5.so"
OUT = HERE / "build" / "libIMDB_psid.so"
def main():
    raw = bytearray(SRC.read_bytes())
    so = raw.find(b"appFwBoot.so\x00")
    assert so >= 0, "appFwBoot.so string not found"
    refs = [p for p in range(0, len(raw) - 3, 4) if struct.unpack_from('<I', raw, p)[0] == so]
    APPFW_REC = 0x67E4   # 與 build_imdb_g5.py 的 APPFW_REC 一致（Application_System_Init）
    cand = [r for r in refs if r - 16 == APPFW_REC]
    assert len(cand) == 1, f"Application_System_Init record 0x{APPFW_REC:04x} not among refs {[hex(r) for r in refs]}"
    base = APPFW_REC
    tag = struct.unpack_from('<I', raw, base)[0]
    psid = struct.unpack_from('<I', raw, base + 12)[0]
    assert tag == 0x20000004, f"unexpected tag 0x{tag:08x}"
    assert psid == 0x00000083, f"unexpected me_psid 0x{psid:08x} (expected 0x83)"
    struct.pack_into('<I', raw, base + 12, 0x07FB0083)
    print(f"Application_System_Init rec 0x{base:04x}: me_psid 0x{psid:08x} -> 0x07fb0083")
    OUT.write_bytes(bytes(raw))
    print("wrote", OUT, "sha256", hashlib.sha256(bytes(raw)).hexdigest()[:16])
if __name__ == "__main__":
    sys.exit(main())
