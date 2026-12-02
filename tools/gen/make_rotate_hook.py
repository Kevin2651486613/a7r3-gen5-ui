#!/usr/bin/env python3
"""在診斷源碼（build/diag/appFwBoot_a7r3_diag.c，由 make_diag_shim.py 生成）上加入 A7R3 屏幕旋轉修正。

目標：libOb5 GraphicsEngine::setScreenRotate，入口 0x10241e（Thumb，2 mod 4）。
它只是一個轉交函數：push {r7,lr}; mov r0,r1; ...; b.w 0x114020（分派函數，r0 原樣傳入）。
A7R3 是翻折屏，沒有 180° 倒置，所以請求 180° 時改爲 0°；90°/270° 保持不變。
rot 的枚舉值尚未在運行時確認，這裏假設 2 = 180°；每次請求都記錄到 ckpt，便於核實。
hook 直接調用 0x114020 轉發（無需保留原函數跳板）。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DIAG = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"

BLOCK = r'''
/* ===== A7R3 屏幕旋轉修正：翻折屏無 180° 倒置；攔截 libOb5 GraphicsEngine::setScreenRotate (0x10241e) ===== */
static uintptr_t g_rot_ob5_base = 0;
static volatile int g_rot_logs = 0;
static void g5_hook_setScreenRotate(uintptr_t self, int rot)
{
    int out = rot;
    if (g_rot_logs < 64) {
        g_rot_logs++;
        ckpt("ROT_REQ self=%08lx rot=%d", (unsigned long)self, rot);
    }
    if (rot == 2) {
        out = 0;
        ckpt("ROT_FIX 180->0");
    }
    if (g_rot_ob5_base) {
        typedef void (*impl_fn_t)(int);
        ((impl_fn_t)((g_rot_ob5_base + 0x114020u) | 1u))(out);
    }
}
static void g5_install_rotate_hook(uintptr_t ob5_base)
{
    if (!ob5_base) return;
    g_rot_ob5_base = ob5_base;
    patch_thumb_jump_unaligned12(ob5_base + 0x10241eu, (void *)g5_hook_setScreenRotate,
                                 "libOb5:GraphicsEngine::setScreenRotate");
    ckpt("ROT_HOOK installed at libOb5+0x10241e");
}
/* 方向參數：libOb5 唯一調用點 0x127fc2 傳入常量 h=1（movs r2,#1）；經 GOT 0x355390 攔截 */
typedef void (*g5_read_orient_fn_t)(uintptr_t self, unsigned int j, unsigned int h);
static g5_read_orient_fn_t g_read_orient_orig = 0;
static volatile int g_read_orient_logs = 0;
static void g5_hook_read_orientation(uintptr_t self, unsigned int j, unsigned int h)
{
    unsigned int out = h;
    if (g_read_orient_logs < 64) {
        g_read_orient_logs++;
        ckpt("ROT_READ j=%u h=%u", j, h);
    }
    if (0 && h == 1u) {
        out = 3u;
        ckpt("ROT_READ_FIX h 1->3");
    }
    if (g_read_orient_orig) g_read_orient_orig(self, j, out);
}
static void g5_install_read_orientation_hook(uintptr_t ob5_base)
{
    const char *sym = "_ZN34C_DataflowInfra_Entry_OsdImageSize30SetData_Image_Read_OrientationEjh";
    void *h = dlopen("dataflowInfraFramework.so", RTLD_NOLOAD | RTLD_LAZY);
    void *orig = h ? dlsym(h, sym) : NULL;
    if (!orig) orig = dlsym(RTLD_DEFAULT, sym);
    if (!orig) { ckpt("ROT_READ_HOOK skipped: symbol not resolved"); return; }
    g_read_orient_orig = (g5_read_orient_fn_t)orig;
    hook_got_slot(ob5_base, 0x00355390u, (void *)g5_hook_read_orientation, "libOb5.so GOT[SetData_Image_Read_Orientation]");
    ckpt("ROT_READ_HOOK installed orig=%08lx", (unsigned long)(uintptr_t)orig);
}
'''

def main():
    s = DIAG.read_text(encoding="utf-8")
    anchor = "static void park_libobj_rm_thread(uintptr_t libobj_base)"
    assert s.count(anchor) == 1, "anchor park_libobj_rm_thread"
    assert s.count("static void patch_thumb_jump_unaligned12(uintptr_t target") == 1, "helper"
    assert "g5_install_rotate_hook" not in s, "already applied"
    s = s.replace(anchor, BLOCK + "\n" + anchor, 1)
    # 真機路徑（非 ZVE10_USB_SANDBOX 分支之前）：REAL_OB5 日誌行之後；不要用 QEMU-only 的 #ifndef ZVE10_REAL_DEVICE 塊
    install_line = '            logf_("REAL_OB5: libOb5.so 基址 = 0x%lx，保留原生 GPU/LDEC/VDF 硬件通路", (unsigned long)ob5_base);\n'
    assert s.count(install_line) == 1, "install anchor (REAL_OB5 real-device path)"
    s = s.replace(install_line, install_line + "            g5_install_rotate_hook(ob5_base);\n            g5_install_read_orientation_hook(ob5_base);\n", 1)
    DIAG.write_text(s, encoding="utf-8")
    print("applied rotate hook to", DIAG)

if __name__ == "__main__":
    sys.exit(main())
