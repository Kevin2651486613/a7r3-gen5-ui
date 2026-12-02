#!/usr/bin/env python3
"""v23：在 v22 源碼上加入描述符探針與 Channel 強制（只讀 v22 備份，輸出 build/diag/appFwBoot_a7r3_diag.c）。

目的：
1. 記錄 Trans_Type 調用點 caller 的描述符標誌（desc-0x10，flags）與 bpp（desc-0x14，int16），
   以及 t 的原始值、強制後的值。
2. 增加 Channel 強制（SetData_Image_Channel(j, h)），對應 stock libObj 中由 flags bit10 得到的 h。
3. 輪換 4 組 (h, t, ch)，每次冷啓動取一組，記錄到 ckpt（ROTCYC23 行 + TRANS_SITE 行）。

實現要點：caller 在調用 SetData_Image_Trans_Type 時 r4 仍是描述符指針；GOT 桩入口的 asm 把 r4 轉存到 r3，
再交給 C 函數 g5_trans_site_c(self, j, t, desc)。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V22 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v22.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


TRANS_SITE_BLOCK = r'''
/* ===== v23：Trans_Type 調用點探針（asm 桩取 caller 的 r4 = 描述符） ===== */
typedef void (*g5_chan_fn_t)(uintptr_t self, unsigned int j, unsigned int h);
static g5_chan_fn_t g_chan_orig = 0;
static volatile int g_site_logs = 0;
extern void g5_trans_hook_asm(void);
__attribute__((used)) void g5_trans_site_c(uintptr_t self, unsigned int j, unsigned int t, uintptr_t desc)
{
    unsigned int flags = 0u;
    int16_t b16 = 0;
    unsigned int out = t;
    if (desc) {
        memcpy(&flags, (const void *)(desc - 0x10), 4);
        memcpy(&b16, (const void *)(desc - 0x14), 2);
    }
    if (g_site_logs < 64) {
        g_site_logs++;
        ckpt("TRANS_SITE j=%u t=%u flags=%08x bpp=%d desc=%08x force=%d",
             j, t, flags, (int)b16, (unsigned int)desc, (int)g_rot_force);
    }
    if (g_rot_force) {
        out = g_rot_t;
        if (g_chan_orig) g_chan_orig(self, j, g_rot_ch);
    }
    if (g_trans_orig) g_trans_orig(self, j, out);
}
__asm__(
    ".pushsection .text\n"
    ".syntax unified\n"
    ".thumb\n"
    ".global g5_trans_hook_asm\n"
    ".type g5_trans_hook_asm, %function\n"
    ".thumb_func\n"
    "g5_trans_hook_asm:\n"
    "    mov r3, r4\n"
    "    push {r4, lr}\n"
    "    bl g5_trans_site_c\n"
    "    pop {r4, pc}\n"
    ".popsection\n"
);

'''


def main():
    s = SRC_V22.read_text(encoding="utf-8")
    assert "g5_trans_site_c" not in s, "already applied"

    # 1) 組合表：h×t×ch，全部 ch=1 用於測試 Channel；路徑改爲 rotcyc23，從 0 開始
    s = must_replace(s,
        "    static const unsigned int tbl_h[4] = { 0u, 1u, 2u, 3u };\n",
        "    static const unsigned int tbl_h[4] = { 0u, 1u, 0u, 1u };\n")
    s = must_replace(s,
        "    static const unsigned int tbl_t[4] = { 1u, 1u, 1u, 1u };\n",
        "    static const unsigned int tbl_t[4] = { 0u, 0u, 1u, 1u };\n"
        "    static const unsigned int tbl_c[4] = { 1u, 1u, 1u, 1u };\n")
    s = must_replace(s, "/log/astra/rotcyc.txt", "/log/astra/rotcyc23.txt", count=2)
    s = must_replace(s, "static unsigned int g_rot_t = 0u;\n",
        "static unsigned int g_rot_t = 0u;\nstatic unsigned int g_rot_ch = 0u;\n")
    s = must_replace(s, "    g_rot_t = tbl_t[(unsigned)n % 4u];\n",
        "    g_rot_t = tbl_t[(unsigned)n % 4u];\n    g_rot_ch = tbl_c[(unsigned)n % 4u];\n")
    s = must_replace(s, '    ckpt("ROTCYC boot=%d force h=%u t=%u", n, g_rot_h, g_rot_t);\n',
        '    ckpt("ROTCYC23 boot=%d h=%u t=%u ch=%u", n, g_rot_h, g_rot_t, g_rot_ch);\n')

    # 2) 探針塊插入到 g5_install_trans_hook 之前
    s = must_replace(s, "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n",
        TRANS_SITE_BLOCK + "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n")

    # 3) Channel 符號解析（在 g_trans_orig 賦值之後）
    s = must_replace(s, "    g_trans_orig = (g5_trans_fn_t)orig;\n",
        "    g_trans_orig = (g5_trans_fn_t)orig;\n"
        "    {\n"
        "        const char *csym = \"_ZN34C_DataflowInfra_Entry_OsdImageSize21SetData_Image_ChannelEjh\";\n"
        "        void *hc = h ? dlsym(h, csym) : NULL;\n"
        "        if (!hc) hc = dlsym(RTLD_DEFAULT, csym);\n"
        "        g_chan_orig = (g5_chan_fn_t)hc;\n"
        "        ckpt(\"CHAN_ORIG resolved=%08lx\", (unsigned long)(uintptr_t)hc);\n"
        "    }\n")

    # 4) GOT 槽改指向 asm 桩
    s = must_replace(s,
        '    hook_got_slot(ob5_base, 0x00355750u, (void *)g5_hook_trans_type, "libOb5.so GOT[SetData_Image_Trans_Type]");\n',
        '    hook_got_slot(ob5_base, 0x00355750u, (void *)g5_trans_hook_asm, "libOb5.so GOT[SetData_Image_Trans_Type] v23");\n')

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V22.name}")


if __name__ == "__main__":
    sys.exit(main())
