#!/usr/bin/env python3
"""v29：關機修復——撤掉 v28 的直接 reboot，並把撥杆 OFF 記錄的 next_reboot 改爲 0（OFF 候選）。

基於 build/diag/appFwBoot_a7r3_diag_v28.c。

依據：
- v28 的 reboot(RB_POWER_OFF) 讓內核停機，沒有經過 UPM（upm.ko 含 BF_KEY_POWER_SLIDE 與 off sequence），
  之後硬件/看門狗重啓（撥到 OFF 後「關機然後重啓」）。
- v27 日誌：撥杆 OFF 的記錄爲 factor=0x0e、type=2、next_reboot=2；next_reboot 對應 spinal/high-speed next boot（ON/OFF）枚舉。
  OFF 的枚舉值未能靜態確定，這裏取 0 作爲候選（枚舉通常 OFF 在前）。
- 記錄函數 0x1d1b046 的入口：若 rec.factor==0x0e 且 rec.type==2，則把 rec.next 改爲 0 後再調用原函數。
  0x1d1b046 地址 2 mod 4，使用 unaligned12 蹦床；前 12 字節已用 capstone 確認無 PC 相對指令。

v28 的直接 reboot 已通過 g_v28_poweroff=0 關閉（代碼保留，不再執行）。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V28 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v28.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


BLOCK = r'''
/* ===== v29：撥杆 OFF 記錄 next_reboot 改爲 0（記錄函數 0x1d1b046 入口，unaligned12 蹦床） ===== */
static volatile int v29_cnt = 0;
static v25_fn4_t v29_orig_rec = 0;
static uintptr_t v29_hook_rec(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (b) {
        volatile uint32_t *r = (volatile uint32_t *)b;
        if (r[0] == 0x0eu && r[1] == 2u && r[2] != 0u) {
            if (v29_cnt < 16) {
                v29_cnt++;
                ckpt("V29_NEXT_OFF rec next %u->0 self=%08x", (unsigned)r[2], (unsigned)a);
            }
            r[2] = 0u;
        }
    }
    return v29_orig_rec ? v29_orig_rec(a, b, c, d) : 0;
}
static void g5_v29_install(uintptr_t app_base)
{
    if (!app_base) return;
    v29_orig_rec = (v25_fn4_t)make_thumb_trampoline_unaligned12(app_base + 0x1d1b046u, (void *)v29_hook_rec, "appFw:REC1d1b046 v29");
    ckpt("V29 next-off hook installed orig=%p", (void *)v29_orig_rec);
}

'''


def main():
    s = SRC_V28.read_text(encoding="utf-8")
    assert "g5_v29_install" not in s, "already applied"

    # 1) 撤掉 v28 直接 reboot（保留代碼，置 0 不再執行）
    s = must_replace(s, "static volatile int g_v28_poweroff = 1;\n",
                     "static volatile int g_v28_poweroff = 0;\n")

    # 2) v29 塊插入到 v25 之後（與 v27 同一位置）
    s = must_replace(s, "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n",
                     BLOCK + "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n")

    # 3) 安裝：v27 關機探針之後
    s = must_replace(s, "        g5_v27_install_power(app_base);\n",
                     "        g5_v27_install_power(app_base);\n        g5_v29_install(app_base);\n")

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V28.name}")


if __name__ == "__main__":
    sys.exit(main())
