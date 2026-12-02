#!/usr/bin/env python3
"""v24：在 v23 源碼上加入 DataScan 強制（GOT 攔截），與讀取方向 h 組合成四組輪換。

依據：libOb5 每次調用 SetData_Image_Scan（ImageSizeInfo::SetData_DataScan(h)，GOT 0x355590）時 h=0；
stock libObj 從不調用 DataScan。本版在 GOT 0x355590 上攔截，把 h 強制成 g_rot_s。

四組 (h, scan)，t=0、Channel=1 固定（t 與 Channel 已確認對 UI 無可見影響）：
  boot 0 -> (0, 1)
  boot 1 -> (1, 1)
  boot 2 -> (2, 1)
  boot 3 -> (3, 1)
計數文件：/log/astra/rotcyc24.txt（從 0 開始）。
只讀 v23 備份（build/diag/appFwBoot_a7r3_diag_v23.c），輸出 build/diag/appFwBoot_a7r3_diag.c。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V23 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v23.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


SCAN_BLOCK = r'''
/* ===== v24：DataScan 強制（libOb5 GOT 0x355590，ImageSizeInfo::SetData_DataScan(h)） ===== */
typedef void (*g5_scan_fn_t)(uintptr_t self, unsigned int h);
static g5_scan_fn_t g_scan_orig = 0;
static volatile int g_scan_logs = 0;
static void g5_hook_datascan(uintptr_t self, unsigned int h)
{
    unsigned int out = h;
    if (g_rot_force) out = g_rot_s;
    if (g_scan_logs < 64) {
        g_scan_logs++;
        ckpt("SCAN_CALL h=%u -> %u force=%d", h, out, (int)g_rot_force);
    }
    if (g_scan_orig) g_scan_orig(self, out);
}
static void g5_install_scan_hook(uintptr_t ob5_base)
{
    const char *sym = "_ZN35C_DataflowInfra_Entry_ImageSizeInfo16SetData_DataScanEh";
    void *h = dlopen("dataflowInfraFramework.so", RTLD_NOLOAD | RTLD_LAZY);
    void *orig = h ? dlsym(h, sym) : NULL;
    if (!orig) orig = dlsym(RTLD_DEFAULT, sym);
    if (!orig) { ckpt("SCAN_HOOK skipped: symbol not resolved"); return; }
    g_scan_orig = (g5_scan_fn_t)orig;
    hook_got_slot(ob5_base, 0x00355590u, (void *)g5_hook_datascan, "libOb5.so GOT[SetData_DataScan] v24");
    ckpt("SCAN_HOOK installed orig=%08lx", (unsigned long)(uintptr_t)orig);
}

'''


def main():
    s = SRC_V23.read_text(encoding="utf-8")
    assert "g5_install_scan_hook" not in s, "already applied"

    # 1) 組合表：h={0,1,2,3}，scan=1，t=0，ch=1；計數文件改爲 rotcyc24.txt
    s = must_replace(s,
        "    static const unsigned int tbl_h[4] = { 0u, 1u, 0u, 1u };\n",
        "    static const unsigned int tbl_h[4] = { 0u, 1u, 2u, 3u };\n"
        "    static const unsigned int tbl_s[4] = { 1u, 1u, 1u, 1u };\n")
    s = must_replace(s,
        "    static const unsigned int tbl_t[4] = { 0u, 0u, 1u, 1u };\n",
        "    static const unsigned int tbl_t[4] = { 0u, 0u, 0u, 0u };\n")
    s = must_replace(s, "/log/astra/rotcyc23.txt", "/log/astra/rotcyc24.txt", count=2)

    # 2) 全局變量與賦值
    s = must_replace(s, "static unsigned int g_rot_ch = 0u;\n",
        "static unsigned int g_rot_ch = 0u;\nstatic unsigned int g_rot_s = 0u;\n")
    s = must_replace(s, "    g_rot_ch = tbl_c[(unsigned)n % 4u];\n",
        "    g_rot_ch = tbl_c[(unsigned)n % 4u];\n    g_rot_s = tbl_s[(unsigned)n % 4u];\n")
    s = must_replace(s,
        '    ckpt("ROTCYC23 boot=%d h=%u t=%u ch=%u", n, g_rot_h, g_rot_t, g_rot_ch);\n',
        '    ckpt("ROTCYC24 boot=%d h=%u scan=%u t=%u ch=%u", n, g_rot_h, g_rot_s, g_rot_t, g_rot_ch);\n')

    # 3) DataScan 攔截塊：插入到 g5_install_trans_hook 之前
    s = must_replace(s, "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n",
        SCAN_BLOCK + "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n")

    # 4) 在真機安裝路徑中，於 Trans 攔截之後安裝 DataScan 攔截
    s = must_replace(s, "            g5_install_trans_hook(ob5_base);\n",
        "            g5_install_trans_hook(ob5_base);\n            g5_install_scan_hook(ob5_base);\n")

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V23.name}")


if __name__ == "__main__":
    sys.exit(main())
