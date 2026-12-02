#!/usr/bin/env python3
"""v31：直接向 /dev/usb/buspwr 發送斷電 ioctl（0xF220），實驗版。基於 build/diag/appFwBoot_a7r3_diag_v30.c。

依據（靜態分析 stock libUsbChargingApp.so）：
- 該庫的設備路徑字符串爲 /dev/usb/buspwr，它對該設備 open(O_RDWR) 後，用 ioctl 請求碼 0xF220 發送電源請求（0x554c 函數）。
- 實機進程中 libUsbChargingApp.so 沒有加載（MAP 中無此庫），所以 stock 的斷電路徑從未執行。
- v30 日誌顯示 UPM 調用返回占位值，UPM 的斷電流程沒有生效。

本版動作：在撥杆 OFF 的記錄（factor=0x0e、type=2）出現時：
  1. open("/dev/usb/buspwr", O_RDWR)，記錄 fd 與 errno；
  2. ioctl(fd, 0xF220, 0)，記錄返回值與 errno；
  3. close(fd)。只觸發一次。
保留 v29 的 next_reboot 改寫（0），v28 的直接 reboot 仍關閉。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V30 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v30.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


def main():
    s = SRC_V30.read_text(encoding="utf-8")
    assert "V31_BUSPWR" not in s, "already applied"

    # 1) 頭文件與開關
    s = must_replace(s, "static volatile int g_v28_poweroff = 0;\n",
                     "#include <fcntl.h>\n#include <sys/ioctl.h>\n"
                     "static volatile int g_v28_poweroff = 0;\n"
                     "static volatile int g_v31_buspwr = 1;\n")

    # 2) Off 記錄打印函數入口：先發送 buspwr ioctl（只一次）
    s = must_replace(s,
        "    if (b && g_v28_poweroff) {\n",
        "    if (b && g_v31_buspwr) {\n"
        "        volatile uint32_t *rq = (volatile uint32_t *)b;\n"
        "        if (rq[0] == 0x0eu && rq[1] == 2u) {\n"
        "            g_v31_buspwr = 0;\n"
        "            int v31_fd = open(\"/dev/usb/buspwr\", O_RDWR);\n"
        "            ckpt(\"V31_BUSPWR open fd=%d errno=%d\", v31_fd, v31_fd < 0 ? errno : 0);\n"
        "            if (v31_fd >= 0) {\n"
        "                int v31_rc = ioctl(v31_fd, 0xF220, 0);\n"
        "                ckpt(\"V31_BUSPWR ioctl(0xF220) rc=%d errno=%d\", v31_rc, v31_rc < 0 ? errno : 0);\n"
        "                close(v31_fd);\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    if (b && g_v28_poweroff) {\n")

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V30.name}")


if __name__ == "__main__":
    sys.exit(main())
