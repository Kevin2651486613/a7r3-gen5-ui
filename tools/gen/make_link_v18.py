#!/usr/bin/env python3
"""v18：在真機路徑啓動時建立 /dev/compass、/dev/blog_compass -> compswap 符號鏈接（compass 內核驅動的真實節點）。
原廠 /dev 下只有 compswap，libObj/libcompassutil 讀取 /dev/compass；我們的接管流程沒有建這個鏈接。
"""
from pathlib import Path
import sys
DIAG = Path(__file__).resolve().parent / "build" / "diag" / "appFwBoot_a7r3_diag.c"
BLOCK = r'''
/* ===== v18：建立 compass 設備鏈接（compswap 是內核 compass 驅動的真實節點）===== */
static void g5_make_compass_link(void)
{
    static const char *const links[] = { "/mnt/compass", "/mnt/blog_compass" };
    struct stat st;
    unsigned i;
    if (stat("/dev/compswap", &st) != 0) {
        ckpt("V18_LINK /dev/compswap missing errno=%d", errno);
        return;
    }
    for (i = 0; i < sizeof links / sizeof links[0]; i++) {
        int rc;
        (void)unlink(links[i]);
        rc = symlink("/dev/compswap", links[i]);
        ckpt("V18_LINK %s -> /dev/compswap rc=%d errno=%d", links[i], rc, rc ? errno : 0);
    }
}
'''
def main():
    s = DIAG.read_text(encoding="utf-8")
    assert "g5_make_compass_link" not in s, "already applied"
    anchor = "static void park_libobj_rm_thread(uintptr_t libobj_base)"
    assert s.count(anchor) == 1, "park anchor"
    s = s.replace(anchor, BLOCK + "\n" + anchor, 1)
    inst = "            g5_start_probe_sensors();\n"
    assert s.count(inst) == 1, "install anchor"
    s = s.replace(inst, inst + "            g5_make_compass_link();\n", 1)
    if "#include <sys/stat.h>" not in s:
        s = "#include <sys/stat.h>\n" + s
    DIAG.write_text(s, encoding="utf-8")
    print("v18 link block applied")
if __name__ == "__main__":
    sys.exit(main())
