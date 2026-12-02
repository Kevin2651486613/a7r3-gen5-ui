#!/usr/bin/env python3
"""A7R3 版 libIMDB_g5.so 生成（對齊 ZVE10 tools/build/generate_hybrid_imdb.py，偏移取自 A7R3 stock libIMDB）。

輸入：stock nflasha15 中的 /lib/libIMDB.so（只讀，sha 見 EXPECT_SHA）
輸出：build/libIMDB_g5.so（不修改輸入）
改動（與 ZVE10 相同的語義，偏移為 A7R3 的記錄基址）：
  1. 字符串槽 0x464d：libtestcmd_scn.so -> appFwBoot.so
  2. testcmd 記錄 0x6afc：mode(+8) -> 0
  3. appFw 記錄 0x67e4（Application_System_Init）：me_psid(+12) 0x07fb0083 -> 0x00000083，f_ptr(+16) -> 0x464d
  4. 禁用 6 個模塊：mode(+8) -> 0，psid 不動：sata_drv 0x570c、EthernetService 0x6398、gps_rsrc 0x64cc、
     gps 0x64f8、fan 0x66b0、vssapp 0x683c
"""
import hashlib
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else None
OUT = HERE / "build" / "libIMDB_g5.so"
EXPECT_SIZE = 31468
EXPECT_SHA = "13e20aac16fb469fd518c47430803344"   # md5 of A7R3 stock /lib/libIMDB.so（與 sha 無關，名稱沿用）

STR_OFF = 0x464D
TESTCMD_REC = 0x6AFC
APPFW_REC = 0x67E4
DISABLE = [
    ("sata_drv", 0x570C, b"/kmod/sata_drv.ko"),
    ("EthernetService", 0x6398, b"libInfraEthernetService.so"),
    ("gps_rsrc", 0x64CC, b"libgps_rsrc.so"),
    ("gps", 0x64F8, b"libgps.so"),
    ("fan", 0x66B0, b"libfan.so"),
    ("vssapp", 0x683C, b"/usr/local/lib/libVssApp.so"),
]

def cstr(buf, off):
    return buf[off:].split(b"\x00", 1)[0]

def main():
    if SRC is None:
        sys.exit("usage: build_imdb_g5.py <A7R3 libIMDB.so>")
    raw = bytearray(SRC.read_bytes())
    md5 = hashlib.md5(raw).hexdigest()
    assert len(raw) == EXPECT_SIZE, f"size {len(raw)} != {EXPECT_SIZE}"
    assert md5 == EXPECT_SHA, f"md5 {md5} != {EXPECT_SHA}"

    assert cstr(raw, STR_OFF) == b"libtestcmd_scn.so", "string slot mismatch"
    new = b"appFwBoot.so\x00"
    raw[STR_OFF:STR_OFF + len(new)] = new

    tag, ver, mode, psid, fp, ip = struct.unpack_from("<6I", raw, TESTCMD_REC)
    assert tag == 0x20000002 and fp == STR_OFF, f"testcmd record mismatch tag={tag:#x} f={fp:#x}"
    struct.pack_into("<I", raw, TESTCMD_REC + 8, 0)

    tag, ver, mode, psid, fp, ip = struct.unpack_from("<6I", raw, APPFW_REC)
    assert tag == 0x20000004 and psid == 0x07FB0083, f"appFw record mismatch tag={tag:#x} psid={psid:#x}"
    struct.pack_into("<I", raw, APPFW_REC + 12, 0x00000083)
    struct.pack_into("<I", raw, APPFW_REC + 16, STR_OFF)

    for name, off, exp in DISABLE:
        assert cstr(raw, struct.unpack_from("<I", raw, off + 16)[0]) == exp, f"{name} file mismatch"
        struct.pack_into("<I", raw, off + 8, 0)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(bytes(raw))
    print(f"OK  {OUT}  size={len(raw)}  sha256={hashlib.sha256(raw).hexdigest()}")

if __name__ == "__main__":
    main()
