#!/usr/bin/env python3
"""v22：在 v21 診斷源碼上加入「方向 × 翻轉」組合輪換測試（只讀 v21 備份，輸出 build/diag/appFwBoot_a7r3_diag.c）。

背景（已從 libOb5 反匯編確認）：
- 0x127fc2：SetData_Image_Read_Orientation(this+4, j, h)，h 爲常量 1（stock A7R3 libObj 同樣常量 1）。
- 0x127fb8：SetData_Image_Trans_Type(this+4, j, t)，t 來自 /tmp/dn_trans_type（不存在則由標誌位推導，現場 t=0）。
- A7R3 dataflow：Read_Orientation 寫入 entry+j*0x18+0x2f，Trans_Type 寫入 entry+j*0x18+0x2e。

本版做法：每次開機從 /log/astra/rotcyc.txt 取計數 n，寫回 n+1，使用組合 (h, t) = 表[n % 4]，
同時攔截 Read_Orientation 與 Trans_Type（GOT 0x355390 / 0x355750），把 h、t 強制成該組合，
並在 ckpt 中記錄 ROTCYC / ROT_READ / TRANS 行，便於對照螢幕結果。
組合表 t 均爲 1：(h=0,t=1)、(h=1,t=1)、(h=2,t=1)、(h=3,t=1)。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC_V21 = HERE / "build" / "diag" / "appFwBoot_a7r3_diag_v21.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"

OLD_READ_FIX = (
    "    if (0 && h == 1u) {\n"
    "        out = 3u;\n"
    "        ckpt(\"ROT_READ_FIX h 1->3\");\n"
    "    }\n"
)
NEW_READ_FIX = (
    "    if (g_rot_force) {\n"
    "        out = g_rot_h;\n"
    "    }\n"
)

GLOBALS_ANCHOR = "/* 方向參數：libOb5 唯一調用點 0x127fc2 傳入常量 h=1（movs r2,#1）；經 GOT 0x355390 攔截 */\n"

GLOBALS_BLOCK = r'''/* ===== v22：方向 × 翻轉組合輪換（每次開機取一組，強制 h/t，記錄到 ckpt） ===== */
static volatile int g_rot_force = 0;
static unsigned int g_rot_h = 0u;
static unsigned int g_rot_t = 0u;
static void g5_rot_pick_combo(void)
{
    static const unsigned int tbl_h[4] = { 0u, 1u, 2u, 3u };
    static const unsigned int tbl_t[4] = { 1u, 1u, 1u, 1u };
    char b[32];
    int n = 0;
    int fd;
    ssize_t r;
    unsigned int k;
    fd = open("/log/astra/rotcyc.txt", O_RDONLY);
    if (fd >= 0) {
        r = read(fd, b, sizeof b - 1);
        close(fd);
        if (r > 0) {
            b[r] = 0;
            for (k = 0; b[k] >= '0' && b[k] <= '9' && k < 9; k++)
                n = n * 10 + (b[k] - '0');
        }
    }
    {
        char o[32];
        int l = snprintf(o, sizeof o, "%d\n", n + 1);
        fd = open("/log/astra/rotcyc.txt", O_WRONLY | O_CREAT | O_TRUNC | O_SYNC, 0644);
        if (fd >= 0) {
            (void)write(fd, o, (size_t)l);
            close(fd);
        }
    }
    g_rot_h = tbl_h[(unsigned)n % 4u];
    g_rot_t = tbl_t[(unsigned)n % 4u];
    g_rot_force = 1;
    ckpt("ROTCYC boot=%d force h=%u t=%u", n, g_rot_h, g_rot_t);
}

'''

TRANS_BLOCK = r'''
/* 翻轉參數：libOb5 調用點 0x127fb8 傳入 t（來自 /tmp/dn_trans_type 或標誌位）；經 GOT 0x355750 攔截 */
typedef void (*g5_trans_fn_t)(uintptr_t self, unsigned int j, unsigned int t);
static g5_trans_fn_t g_trans_orig = 0;
static volatile int g_trans_logs = 0;
static void g5_hook_trans_type(uintptr_t self, unsigned int j, unsigned int t)
{
    unsigned int out = t;
    if (g_rot_force) out = g_rot_t;
    if (g_trans_logs < 64) {
        g_trans_logs++;
        ckpt("TRANS j=%u t=%u -> %u", j, t, out);
    }
    if (g_trans_orig) g_trans_orig(self, j, out);
}
static void g5_install_trans_hook(uintptr_t ob5_base)
{
    const char *sym = "_ZN34C_DataflowInfra_Entry_OsdImageSize24SetData_Image_Trans_TypeEjh";
    void *h = dlopen("dataflowInfraFramework.so", RTLD_NOLOAD | RTLD_LAZY);
    void *orig = h ? dlsym(h, sym) : NULL;
    if (!orig) orig = dlsym(RTLD_DEFAULT, sym);
    if (!orig) { ckpt("TRANS_HOOK skipped: symbol not resolved"); return; }
    g_trans_orig = (g5_trans_fn_t)orig;
    hook_got_slot(ob5_base, 0x00355750u, (void *)g5_hook_trans_type, "libOb5.so GOT[SetData_Image_Trans_Type]");
    ckpt("TRANS_HOOK installed orig=%08lx", (unsigned long)(uintptr_t)orig);
}
'''

OLD_INSTALL = "            g5_install_read_orientation_hook(ob5_base);\n"
NEW_INSTALL = (
    "            g5_rot_pick_combo();\n"
    "            g5_install_read_orientation_hook(ob5_base);\n"
    "            g5_install_trans_hook(ob5_base);\n"
)

# 翻轉 hook 放在讀取方向 hook 的安裝函數之後（同一 BLOCK 尾部）
TRANS_ANCHOR = "static void g5_install_read_orientation_hook(uintptr_t ob5_base)"


def main():
    s = SRC_V21.read_text(encoding="utf-8")
    assert "g5_install_trans_hook" not in s, "already applied"

    assert s.count(OLD_READ_FIX) == 1, "read-orientation fix block"
    s = s.replace(OLD_READ_FIX, NEW_READ_FIX, 1)

    assert s.count(GLOBALS_ANCHOR) == 1, "globals anchor"
    s = s.replace(GLOBALS_ANCHOR, GLOBALS_BLOCK + GLOBALS_ANCHOR, 1)

    # 組合選擇函數需要在讀取 hook 之前定義（GLOBALS_BLOCK 已在其前）；翻轉 hook 放在讀取安裝函數之後
    assert s.count(TRANS_ANCHOR) == 1, "trans anchor"
    idx = s.index(TRANS_ANCHOR)
    end = s.index("\n}\n", idx) + len("\n}\n")
    s = s[:end] + TRANS_BLOCK + s[end:]

    assert s.count(OLD_INSTALL) == 1, "install anchor"
    s = s.replace(OLD_INSTALL, NEW_INSTALL, 1)

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines) from {SRC_V21.name}")


if __name__ == "__main__":
    sys.exit(main())
