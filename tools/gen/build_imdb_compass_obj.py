#!/usr/bin/env python3
"""把 IMDB 中 compass 模塊的文件名 libcompass.so 改爲 libObj.so（A7R3 原生 compass_init/res/sus 在 libObj 導出）。
基準：build/libIMDB_g5.so（A7R3 版 IMDB）。字符串槽內就地覆寫，不改偏移；斷言唯一出現且指向 compass 記錄。
輸出：build/libIMDB_compass.so
"""
import hashlib, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = HERE / "build" / "libIMDB_g5.so"
OUT = HERE / "build" / "libIMDB_compass.so"
OLD = b"libcompass.so\x00"
NEW = b"libObj.so\x00"
def main():
    raw = bytearray(SRC.read_bytes())
    so = raw.find(OLD)
    assert so >= 0, "libcompass.so string not found"
    assert raw.find(OLD, so + 1) < 0, "libcompass.so string not unique"
    refs = [p for p in range(0, len(raw) - 3, 4) if struct.unpack_from('<I', raw, p)[0] == so]
    assert len(refs) == 1, f"expected 1 record ref, got {len(refs)}"
    base = refs[0] - 16
    tag = struct.unpack_from('<I', raw, base)[0]
    assert tag == 0x20000002, f"unexpected tag 0x{tag:08x}"
    raw[so:so + len(OLD)] = NEW + b"\x00" * (len(OLD) - len(NEW))
    OUT.write_bytes(bytes(raw))
    print(f"compass record 0x{base:04x}: libcompass.so -> libObj.so (in-place, slot {len(OLD)} B)")
    print("wrote", OUT, "sha256", hashlib.sha256(bytes(raw)).hexdigest()[:16])
if __name__ == "__main__":
    sys.exit(main())
