#!/usr/bin/env python3
"""等長替換：/dev/compass -> /mnt/compass，/dev/blog_compass -> /mnt/blog_compass（/dev 只讀，/mnt 可寫）。
輸入：libOb5.so（gen5_renamed）、libObj.so（A7R3 原廠 nflasha15 /lib，只讀取）。
輸出：build/prod/compassfix/libOb5.so、libObj.so。每個字符串斷言 NUL 結尾、唯一出現、長度相同。
"""
import subprocess, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
OUT = HERE / "build" / "prod" / "compassfix"
STOCK = "/path/to/a7r3_env_min/fw/stock/nflasha15.stock.bin"
PAIRS = [(b"/dev/compass\x00", b"/mnt/compass\x00"), (b"/dev/blog_compass\x00", b"/mnt/blog_compass\x00")]
def patch(raw: bytearray, name: str):
    for old, new in PAIRS:
        assert len(old) == len(new), "length mismatch"
        n = raw.count(old)
        assert n == 1, f"{name}: {old!r} occurs {n} times"
        raw[raw.find(old):raw.find(old) + len(old)] = new
    return raw
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ob5 = bytearray((HERE / "build" / "gen5_renamed" / "libOb5.so").read_bytes())
    (OUT / "libOb5.so").write_bytes(bytes(patch(ob5, "libOb5.so")))
    dst = OUT / "libObj_stock.so"
    subprocess.run(["debugfs", "-R", f"dump /lib/libObj.so {dst}", STOCK], capture_output=True, text=True, check=True)
    obj = bytearray(dst.read_bytes()); dst.unlink()
    (OUT / "libObj.so").write_bytes(bytes(patch(obj, "libObj.so")))
    for n in ("libOb5.so", "libObj.so"):
        print(n, "patched sha256", hashlib.sha256((OUT / n).read_bytes()).hexdigest()[:16])
if __name__ == "__main__":
    sys.exit(main())
