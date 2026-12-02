#!/usr/bin/env python3
"""v12 探針：在 build/diag 源碼上加入一次性參數記錄（logf_ → boot.log），不改變行爲。
1) g5_hook_present：前 6 次記錄 present 參數結構體前 8 個字（候選：旋轉/翻轉字段）；
2) g5_hook_appfw_draw_framebuffer：前 3 次記錄 GraphicsEngine 對象前 8 個字（候選：旋轉字段）。
"""
from pathlib import Path
import sys
DIAG = Path(__file__).resolve().parent / "build" / "diag" / "appFwBoot_a7r3_diag.c"

def main():
    s = DIAG.read_text(encoding="utf-8")
    assert "PROBE_PRESENT" not in s, "already applied"
    a1 = "    const uint32_t *p = (const uint32_t *)params;\n"
    assert s.count(a1) == 1, "present anchor"
    p1 = (a1 +
          "    { static volatile int pr_logs = 0; if (params && pr_logs < 6) { pr_logs++;\n"
          "        const uint32_t *q = (const uint32_t *)params;\n"
          "        logf_(\"PROBE_PRESENT #%d %08x %08x %08x %08x %08x %08x %08x %08x\", pr_logs, q[0], q[1], q[2], q[3], q[4], q[5], q[6], q[7]); } }\n")
    s = s.replace(a1, p1, 1)
    a2 = "static void g5_hook_appfw_draw_framebuffer(void *ge) {\n    uint32_t c = __sync_add_and_fetch(&g_draw_fb_cnt, 1);\n"
    assert s.count(a2) == 1, "drawfb anchor"
    p2 = (a2 +
          "    if (c <= 3 && ge) { const uint32_t *o = (const uint32_t *)ge;\n"
          "        logf_(\"PROBE_GE #%u %08x %08x %08x %08x %08x %08x %08x %08x\", c, o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7]); }\n")
    s = s.replace(a2, p2, 1)
    DIAG.write_text(s, encoding="utf-8")
    print("probes v12 applied")

if __name__ == "__main__":
    sys.exit(main())
