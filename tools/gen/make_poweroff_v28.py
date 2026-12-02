#!/usr/bin/env python3
"""v28：關機修復（實驗）——在 v27 源碼上生成（只讀 build/diag/appFwBoot_a7r3_diag_v27.c）。

依據（v27 實機日誌）：
- R3 撥杆撥到 OFF 後，日誌出現 [Off Factor] factor:0e type:02 next_reboot:02（按下事件 key 0x00000002 之後 ~31 ms）。
- 之後 UI 繼續運行，沒有關機，也沒有重啓。說明關機動作沒有執行，只寫了記錄。
- v27 探針記錄到 Off Factor 打印函數的調用者與 factor=0x0e、type=2、next=2。

本版動作：
在 Off Factor 打印函數（appFw 0x1d1aa7c）的入口，若記錄 factor==0x0e 且 type==2，則：
  1. 寫入 ckpt（O_SYNC，先於關機調用，保證日誌落盤）；
  2. sync()；
  3. reboot(RB_POWER_OFF)，並記錄返回值與 errno（成功則相機斷電，不返回）。
只觸發一次（g_v28_poweroff 置 0）。不改動閃存，不改動分區。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V27 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v27.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


def main():
    s = SRC_V27.read_text(encoding="utf-8")
    assert "V28_POWEROFF" not in s, "already applied"

    # 1) 頭文件：關機系統調用（放在 v27 塊之前，文件作用域）
    s = must_replace(s, "/* ===== v27：關機路徑探針（appFw 入口蹦床） ===== */\n",
        "#include <sys/reboot.h>\n#include <unistd.h>\n#include <errno.h>\n"
        "static volatile int g_v28_poweroff = 1;\n"
        "/* ===== v27：關機路徑探針（appFw 入口蹦床） ===== */\n")

    # 2) Off Factor 打印函數入口：factor==0x0e 且 type==2 時執行關機
    s = must_replace(s,
        "    return v27_orig_logger ? v27_orig_logger(a, b, c, d) : 0;\n",
        "    if (b && g_v28_poweroff) {\n"
        "        volatile uint32_t *rr = (volatile uint32_t *)b;\n"
        "        if (rr[0] == 0x0eu && rr[1] == 2u) {\n"
        "            g_v28_poweroff = 0;\n"
        "            ckpt(\"V28_POWEROFF request factor=0e type=2 -> sync + reboot(RB_POWER_OFF)\");\n"
        "            sync();\n"
        "            int v28_rc = reboot(RB_POWER_OFF);\n"
        "            ckpt(\"V28_POWEROFF reboot returned rc=%d errno=%d\", v28_rc, errno);\n"
        "        }\n"
        "    }\n"
        "    return v27_orig_logger ? v27_orig_logger(a, b, c, d) : 0;\n")

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V27.name}")


if __name__ == "__main__":
    sys.exit(main())
