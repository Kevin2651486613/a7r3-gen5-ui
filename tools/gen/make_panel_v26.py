#!/usr/bin/env python3
"""v26：面板狀態強制爲正常態（實驗），在 v25 源碼上生成（只讀 build/diag/appFwBoot_a7r3_diag_v25.c）。

依據（v25 實機探針）：
- appFw 狀態函數 0x2ae6b64 入口 obj+0xfc = 2（開機初值）。該函數只有在 fc==4 時才重算狀態（讀取 +0x104..0x118），
  fc!=4 時直接把 fc 送入 vdf_set_panel_reverse。因此開機時 DSP 收到的是狀態 2。
- vdf_set_panel_reverse（0x2b27400）對狀態 2 置位載荷字節 c、d（翻轉標誌）；狀態 0 的載荷全零（正常態）。
- 所以 UI 側的面板狀態是 2（翻轉），與 A7R3 上畫面 180°/左右鏡像吻合。

本版動作：
1. 狀態函數入口：若 obj+0xfc==2，改寫爲 0（正常態）。
2. vdf_set_panel_reverse 入口：若 in.state!=0，改寫爲 0（載荷全零）。
3. 讀取方向 h 按 (1,0,1,0) 輪換（計數 /log/astra/rotcyc26.txt），t=0、Channel=1 固定；
   在面板正常態下觀察哪一個 h 能得到正立（ZV-1M2 的 OSD 常量 h=1 應對應正常面板）。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V25 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v25.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


def main():
    s = SRC_V25.read_text(encoding="utf-8")
    assert "V26_FORCE" not in s, "already applied"

    # 全局開關
    s = must_replace(s, "typedef uintptr_t (*v25_fn4_t)(uintptr_t, uintptr_t, uintptr_t, uintptr_t);\n",
        "typedef uintptr_t (*v25_fn4_t)(uintptr_t, uintptr_t, uintptr_t, uintptr_t);\n"
        "static volatile int g_v26_panel_normal = 1;\n")

    # 1) 狀態函數入口：fc==2 -> 0
    s = must_replace(s,
        "    return v25_orig_state ? v25_orig_state(a, b, c, d) : 0;\n",
        "    if (g_v26_panel_normal) {\n"
        "        volatile uint32_t *fcp = (volatile uint32_t *)(a + 0xfc);\n"
        "        if (*fcp == 2u) {\n"
        "            *fcp = 0u;\n"
        "            ckpt(\"V26_FORCE_FC 2->0 obj=%08x\", (unsigned)a);\n"
        "        }\n"
        "    }\n"
        "    return v25_orig_state ? v25_orig_state(a, b, c, d) : 0;\n")

    # 2) VDF 面板反轉入口：in.state -> 0
    s = must_replace(s,
        "    return v25_orig_rev ? v25_orig_rev(a, b, c, d) : 0;\n",
        "    if (g_v26_panel_normal) {\n"
        "        volatile uint32_t *stp = (volatile uint32_t *)a;\n"
        "        if (*stp != 0u) {\n"
        "            ckpt(\"V26_FORCE_REV state %u->0\", (unsigned)*stp);\n"
        "            *stp = 0u;\n"
        "        }\n"
        "    }\n"
        "    return v25_orig_rev ? v25_orig_rev(a, b, c, d) : 0;\n")

    # 3) 讀取方向輪換 (1,0,1,0)，計數文件改爲 rotcyc26.txt
    s = must_replace(s, "    g_rot_force = 0;\n", "    g_rot_force = 1;\n")
    s = must_replace(s, "    static const unsigned int tbl_h[4] = { 0u, 1u, 2u, 3u };\n",
                        "    static const unsigned int tbl_h[4] = { 1u, 0u, 1u, 0u };\n")
    s = must_replace(s, "/log/astra/rotcyc24.txt", "/log/astra/rotcyc26.txt", count=2)
    s = must_replace(s, 'ckpt("ROTCYC24 boot=%d h=%u scan=%u t=%u ch=%u"',
                        'ckpt("ROTCYC26 boot=%d h=%u scan=%u t=%u ch=%u"')

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V25.name}")


if __name__ == "__main__":
    sys.exit(main())
