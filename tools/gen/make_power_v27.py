#!/usr/bin/env python3
"""v27：關機路徑探針 + 去掉讀取方向輪換（原生 h=1）+ 保留面板正常態（v26 的 fc 2->0、state->0）。

基於 build/diag/appFwBoot_a7r3_diag_v26.c（由 make_panel_v26.py 生成的版本）。

關機探針（appFw，全部經入口蹦床，前 8 字節已用 capstone 確認無 PC 相對指令）：
  0x1d1aa7c  Off Factor 打印函數（記錄 lr、self、記錄的 factor/type/next）
  0x1d1b046  通用記錄函數（記錄 lr、self、記錄內容）——20 個調用點，用於定位 factor=0x0e 的來源
  0x1d1cb3c  關機動作函數（記錄 lr、self、flag；其後調用 0x1c8f71c）
  0x1d1cbd0  關機標誌設置函數（記錄 lr、self、flag 字節）
  0x1c8f71c  關機執行函數（記錄 lr、self）
  0x184f410  電源控制函數（process_power_on，記錄 lr、self、參數）
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V26 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v26.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


BLOCK = r'''
/* ===== v27：關機路徑探針（appFw 入口蹦床） ===== */
static volatile int v27_cnt_logger = 0, v27_cnt_rec = 0, v27_cnt_off = 0, v27_cnt_flag = 0, v27_cnt_exec = 0, v27_cnt_ctrl = 0;
static v25_fn4_t v27_orig_logger = 0, v27_orig_rec = 0, v27_orig_off = 0, v27_orig_flag = 0, v27_orig_exec = 0, v27_orig_ctrl = 0;

static uintptr_t v27_hook_logger(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v27_cnt_logger < 64) {
        v27_cnt_logger++;
        uintptr_t lr = (uintptr_t)__builtin_return_address(0);
        if (b) {
            volatile uint32_t *r = (volatile uint32_t *)b;
            ckpt("V27_LOGGER lr=%08x self=%08x f=%08x t=%08x n=%08x", (unsigned)lr, (unsigned)a,
                 (unsigned)r[0], (unsigned)r[1], (unsigned)r[2]);
        } else {
            ckpt("V27_LOGGER lr=%08x self=%08x rec=0", (unsigned)lr, (unsigned)a);
        }
    }
    return v27_orig_logger ? v27_orig_logger(a, b, c, d) : 0;
}
static uintptr_t v27_hook_rec(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v27_cnt_rec < 64) {
        v27_cnt_rec++;
        ckpt("V27_REC lr=%08x self=%08x rec=%08x", (unsigned)(uintptr_t)__builtin_return_address(0),
             (unsigned)a, (unsigned)b);
    }
    return v27_orig_rec ? v27_orig_rec(a, b, c, d) : 0;
}
static uintptr_t v27_hook_off(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v27_cnt_off < 32) {
        v27_cnt_off++;
        ckpt("V27_OFFACT lr=%08x self=%08x flag=%08x", (unsigned)(uintptr_t)__builtin_return_address(0),
             (unsigned)a, (unsigned)b);
    }
    return v27_orig_off ? v27_orig_off(a, b, c, d) : 0;
}
static uintptr_t v27_hook_flag(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v27_cnt_flag < 32) {
        v27_cnt_flag++;
        ckpt("V27_OFFFLAG lr=%08x self=%08x flag=%08x", (unsigned)(uintptr_t)__builtin_return_address(0),
             (unsigned)a, (unsigned)(b & 0xffu));
    }
    return v27_orig_flag ? v27_orig_flag(a, b, c, d) : 0;
}
static uintptr_t v27_hook_exec(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v27_cnt_exec < 32) {
        v27_cnt_exec++;
        ckpt("V27_EXEC lr=%08x self=%08x", (unsigned)(uintptr_t)__builtin_return_address(0), (unsigned)a);
    }
    return v27_orig_exec ? v27_orig_exec(a, b, c, d) : 0;
}
static uintptr_t v27_hook_ctrl(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v27_cnt_ctrl < 32) {
        v27_cnt_ctrl++;
        ckpt("V27_CTRL lr=%08x self=%08x arg=%08x", (unsigned)(uintptr_t)__builtin_return_address(0),
             (unsigned)a, (unsigned)b);
    }
    return v27_orig_ctrl ? v27_orig_ctrl(a, b, c, d) : 0;
}

static void g5_v27_install_power(uintptr_t app_base)
{
    if (!app_base) return;
    v27_orig_logger = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x1d1aa7cu, (void *)v27_hook_logger, "appFw:OFFLOG1d1aa7c v27");
    v27_orig_rec = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x1d1b046u, (void *)v27_hook_rec, "appFw:REC1d1b046 v27");
    v27_orig_off = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x1d1cb3cu, (void *)v27_hook_off, "appFw:OFFACT1d1cb3c v27");
    v27_orig_flag = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x1d1cbd0u, (void *)v27_hook_flag, "appFw:OFFFLAG1d1cbd0 v27");
    v27_orig_exec = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x1c8f71cu, (void *)v27_hook_exec, "appFw:EXEC1c8f71c v27");
    v27_orig_ctrl = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x184f410u, (void *)v27_hook_ctrl, "appFw:CTRL184f410 v27");
    ckpt("V27 power probes installed base=%08lx", (unsigned long)app_base);
}

'''


def main():
    s = SRC_V26.read_text(encoding="utf-8")
    assert "g5_v27_install_power" not in s, "already applied"

    # 1) 去掉讀取方向輪換：原生 h=1
    s = must_replace(s, "    g_rot_force = 1;\n", "    g_rot_force = 0;\n")

    # 2) 關機探針塊（位於 v25 塊之後）
    s = must_replace(s, "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n",
                     BLOCK + "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n")

    # 3) 安裝：appFw 掛鉤路徑中，v25 探針之後
    s = must_replace(s, "        g5_v25_install_appfw(app_base);\n",
                     "        g5_v25_install_appfw(app_base);\n        g5_v27_install_power(app_base);\n")

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V26.name}")


if __name__ == "__main__":
    sys.exit(main())
