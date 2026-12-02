#!/usr/bin/env python3
"""A7R3 版 SONAME 改寫（與 ZVE10 tools/build/p2_patch_soname.py 相同的 JOBS 與 .dynstr 原地替換）。
只改 .dynstr 中 SONAME 指向的字符串，不動其它字節；新名不得比原名長。
"""
import io, sys
from pathlib import Path
from elftools.elf.elffile import ELFFile

STAGE = Path(__file__).resolve().parent / "build" / "gen5_stage"
JOBS = [
    ("libObj_g5.so", "libOb5.so", "libOb5.so"),
    ("libmpr_g5.so", "libmp5.so", "libmp5.so"),
    ("libInfraFsys_g5.so", "libFsys5.so", "libFsys5.so"),
]

def soname_slot(blob):
    e = ELFFile(io.BytesIO(blob))
    dynstr = e.get_section_by_name(".dynstr")
    idx = None
    for seg in e.iter_segments():
        if seg["p_type"] == "PT_DYNAMIC":
            for t in seg.iter_tags():
                if t.entry.d_tag == "DT_SONAME":
                    idx = t.entry.d_val
    if idx is None:
        raise SystemExit("no DT_SONAME")
    base = dynstr["sh_offset"]
    old = dynstr.data()[idx:].split(b"\x00")[0]
    return base + idx, old

def main():
    for src_name, out_name, new_soname in JOBS:
        src = STAGE / src_name
        blob = bytearray(src.read_bytes())
        off, old = soname_slot(bytes(blob))
        new = new_soname.encode()
        if len(new) > len(old):
            raise SystemExit(f"{src_name}: new name longer than old")
        blob[off:off + len(old)] = new + b"\x00" * (len(old) - len(new))
        (STAGE / out_name).write_bytes(bytes(blob))
        e = ELFFile(io.BytesIO(bytes(blob)))
        got = None
        for seg in e.iter_segments():
            if seg["p_type"] == "PT_DYNAMIC":
                for t in seg.iter_tags():
                    if t.entry.d_tag == "DT_SONAME":
                        got = t.soname
        print(f"{src_name:20s} {old.decode():14s} -> {got:14s} {'OK' if got == new_soname else 'FAIL'}")

if __name__ == "__main__":
    main()
