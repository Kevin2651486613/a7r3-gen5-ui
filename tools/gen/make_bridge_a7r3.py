#!/usr/bin/env python3
"""生成 A7R3 版輸入橋接頭文件 build/diag/g4host_bridge_input.h（只讀 ZVE10 源，不修改源碼）。

ZVE10 的 init_bridge_input 使用 ZVE10 偏移 0x8c22a1 (GetInstance) 與 0x8c2825 (SetCallback)，
A7R3 上 0x8c22a0 是無關代碼（crash 位點：BRIDGE_BEGIN 之後，fetch 於 anon 區）。
A7R3 libObj 導出符號：
  _ZN10InfraInput11GetInstanceEv                  -> 0x84c005 (Thumb)
  _ZN10InfraInput11SetCallbackEPiPFviP16_InfraInputEventE -> 0x84c589 (Thumb)
另外去掉 ZVE10 全局回退 *(libobj_base+0x14924dc)：A7R3 上該地址超出 libObj 映射（top 0x12dad18）。
quoted #include 會優先取同目錄的頭文件，因此 build/diag 的 .c 會使用此副本。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC = Path("/path/to/ZVE10-Astra-Public/src/g4host_bridge_input.h")
OUT = HERE / "build" / "diag" / "g4host_bridge_input.h"

REPL = [
    ("input_get_instance_fn_t pInGetInstance = (input_get_instance_fn_t)(libobj_base + 0x8c22a1u);",
     "input_get_instance_fn_t pInGetInstance = (input_get_instance_fn_t)(libobj_base + 0x84c005u); /* A7R3 InfraInput::GetInstance */"),
    ("input_set_callback_fn_t pInSetCallback = (input_set_callback_fn_t)(libobj_base + 0x8c2825u);",
     "input_set_callback_fn_t pInSetCallback = (input_set_callback_fn_t)(libobj_base + 0x84c589u); /* A7R3 InfraInput::SetCallback */"),
    ("pIn = *(void *volatile *)(libobj_base + 0x014924dcu);",
     "/* A7R3: 不使用 ZVE10 全局回退（0x14924dc 超出 libObj 映射） */"),
]

def main():
    s = SRC.read_text(encoding="utf-8")
    log = []
    for old, new in REPL:
        c = s.count(old)
        if c != 1:
            sys.exit(f"count mismatch ({c} != 1) for: {old[:70]!r}")
        s = s.replace(old, new, 1)
        log.append(f"OK: {old[:70]}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(s, encoding="utf-8")
    (HERE / "build" / "diag" / "bridge_replacements.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines), {len(REPL)} replacements")

if __name__ == "__main__":
    main()
