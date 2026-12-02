#!/usr/bin/env python3
"""v25：一次性加入全部診斷探針（基於 v24 源碼；不強制任何組合，觀察原生行爲）。

覆蓋的假設與探針：
A. libOb5 ImageSizeInfo 設置函數 0x53820（入口探針，記錄是否執行、this、lr）。
B. libOb5 第二個 DataScan 所在函數 0x590d0（入口探針）。
C. libOb5 全部 OsdImageSize / ImageSizeInfo / YcStateInfo / DisplayInfo 的 Set 類 GOT 槽位（逐槽記錄參數與 lr，並原樣轉發返回值）。
D. appFw 狀態函數 0x2ae6b64（記錄 obj+0x104..0x118、obj+0xfc）、面板狀態包裝 0x2887adc（obj+0x224）、
   vdf_set_panel_reverse 0x2b27400（in.state 與指針）、vdf_set_panel_out 0x2b2761c（in 的 4 個字段）。
E. libObj 顯示信息包裝 0xcf1320（記錄 self+0x1be 標誌）；YC 鏈 0xcf1394 因前導 PC 相對 bl 不掛探針。
F. G4ISP VDF_ACK_STUB：記錄全部 0x0059000e 隊列消息（前 400 條）及前 16 字節載荷（見 build/diag/g4host_bridge_isp.h）。
G. 原有探針保留：ROT_READ（讀取方向）、TRANS_SITE（flags/bpp）、SCAN_CALL、ROT_REQ（setScreenRotate）。

不覆蓋（說明）：G-sensor 讀取路徑（MPR_CMD_GSENSOR_GET_VALUE 的發送函數未定位）、關機路徑、
DataScan/Mirror 以外的 SetData_Mirror（僅 dataflow 自身定義，沒有外部調用者，無法攔截）。
"""
from pathlib import Path
import re
import struct
import sys

from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
SRC_V24 = BUILD / "diag" / "appFwBoot_a7r3_diag_v24.c"
OUT = BUILD / "diag" / "appFwBoot_a7r3_diag.c"
HDR_SRC = Path("/path/to/ZVE10-Astra-Public/src/g4host_bridge_isp.h")
HDR_OUT = BUILD / "diag" / "g4host_bridge_isp.h"
LIB_OB5 = BUILD / "gen5_stage" / "libOb5.so"
LIB_APPFW = BUILD / "gen5_stage" / "appFw.so"
LIB_OBJ = BUILD / "prod" / "libObj.so"

SKIP_SLOTS = {0x00355390, 0x00355750, 0x00355590}  # 已有攔截：Read_Orientation / Trans_Type / DataScan
NAME_PREFIXES = ("_ZN34C_DataflowInfra_Entry_OsdImageSize", "_ZN35C_DataflowInfra_Entry_ImageSizeInfo",
                 "_ZN33C_DataflowInfra_Entry_YcStateInfo", "_ZN33C_DataflowInfra_Entry_DisplayInfo",
                 "_ZN40C_DataflowInfra_Entry_RightImageSizeInfo", "_ZN26C_DataflowInfra_StdData_YC")


def must_replace(s, old, new, count=1):
    n = s.count(old)
    assert n == count, f"anchor count {n} != {count}: {old[:70]!r}"
    return s.replace(old, new)


def got_set_slots():
    """返回 [(got_off, name)]：libOb5 中 Set 類導入符號的 GOT 槽位。"""
    out = {}
    with open(LIB_OB5, 'rb') as f:
        e = ELFFile(f)
        for sec in e.iter_sections():
            if sec.name in ('.rel.plt', '.rel.dyn'):
                syms = e.get_section(sec['sh_link'])
                for r in sec.iter_relocations():
                    if r['r_info_sym']:
                        n = syms.get_symbol(r['r_info_sym']).name
                        if n.startswith(NAME_PREFIXES) and ('SetData_' in n or 'SetEntry_' in n):
                            out.setdefault(r['r_offset'], n)
    return sorted((o, n) for o, n in out.items() if o not in SKIP_SLOTS)


def check_prologue(path, va, label, nbytes=8):
    """確認 va 處前 nbytes 字節是完整指令且不含 PC 相對指令（跳板會搬移這些字節）。"""
    with open(path, 'rb') as f:
        e = ELFFile(f)
        segs = [s for s in e.iter_segments() if s['p_type'] == 'PT_LOAD']
        for s in segs:
            if s['p_vaddr'] <= va < s['p_vaddr'] + s['p_filesz']:
                f.seek(va - s['p_vaddr'] + s['p_offset'])
                code = f.read(nbytes + 8)
                break
        else:
            raise SystemExit(f"{label}: va {va:#x} not mapped")
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    ins = list(md.disasm(code, va))
    covered = 0
    for i in ins:
        if covered >= nbytes:
            break
        assert i.address == va + covered, f"{label}: instruction boundary mismatch"
        covered += i.size
        ops = (i.mnemonic + ' ' + i.op_str).lower()
        assert not (re.search(r'\bpc\b', ops) or ops.startswith(('b ', 'bl', 'blx', 'adr', 'cbz', 'cbnz'))), \
            f"{label}: PC-relative instruction in first {nbytes} bytes: {ops}"
    assert covered >= nbytes, f"{label}: prologue shorter than {nbytes}"
    return covered


def gen_got_probes(slots):
    parts = []
    names = []
    for i, (off, name) in enumerate(slots):
        names.append((i, off, name))
        parts.append(f'''
static uintptr_t v25_gh_orig_{i} = 0;
static volatile int v25_gh_cnt_{i} = 0;
static uintptr_t v25_gh_{i}(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{{
    (void)d;
    if (v25_gh_cnt_{i} < 16) {{
        v25_gh_cnt_{i}++;
        ckpt("V25_SET {i} a=%08x b=%08x c=%08x lr=%08x",
             (unsigned)a, (unsigned)b, (unsigned)c, (unsigned)(uintptr_t)__builtin_return_address(0));
    }}
    if (!v25_gh_orig_{i}) return 0;
    return ((uintptr_t (*)(uintptr_t, uintptr_t, uintptr_t))v25_gh_orig_{i})(a, b, c);
}}''')
    install_lines = []
    for i, off, name in names:
        install_lines.append(f'''    v25_gh_orig_{i} = (uintptr_t)v25_sym(h, "{name}");
    if (v25_gh_orig_{i}) hook_got_slot(ob5_base, 0x{off:08x}u, (void *)v25_gh_{i}, "libOb5 v25 {name[-40:]}");''')
    install = "\n".join(install_lines)
    return "\n".join(parts), install, len(names)


def build_block(slots):
    got_funcs, got_install, n_got = gen_got_probes(slots)
    block = r'''
/* ===== v25 全量診斷探針 ===== */
typedef uintptr_t (*v25_fn4_t)(uintptr_t, uintptr_t, uintptr_t, uintptr_t);
static volatile int v25_cnt_setup = 0, v25_cnt_scanfn = 0, v25_cnt_chain = 0, v25_cnt_wrap = 0;
static volatile int v25_cnt_stateobj = 0, v25_cnt_wrapper = 0, v25_cnt_rev = 0, v25_cnt_out = 0;
static v25_fn4_t v25_orig_setup = 0, v25_orig_scanfn = 0, v25_orig_chain = 0, v25_orig_wrap = 0;
static v25_fn4_t v25_orig_state = 0, v25_orig_wrapper = 0, v25_orig_rev = 0, v25_orig_out = 0;

static void *v25_sym(void *h, const char *name)
{
    void *p = h ? dlsym(h, name) : NULL;
    if (!p) p = dlsym(RTLD_DEFAULT, name);
    return p;
}

static uintptr_t v25_hook_setup(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_setup < 16) {
        v25_cnt_setup++;
        ckpt("V25_ENTRY SETUP53820 this=%08x a1=%08x a2=%08x lr=%08x", (unsigned)a, (unsigned)b, (unsigned)c,
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_setup ? v25_orig_setup(a, b, c, d) : 0;
}
static uintptr_t v25_hook_scanfn(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_scanfn < 16) {
        v25_cnt_scanfn++;
        ckpt("V25_ENTRY SCANFN590D0 a0=%08x a1=%08x lr=%08x", (unsigned)a, (unsigned)b,
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_scanfn ? v25_orig_scanfn(a, b, c, d) : 0;
}
static uintptr_t v25_hook_chain(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_chain < 16) {
        v25_cnt_chain++;
        volatile uint8_t *f = (volatile uint8_t *)(a + 0x1be);
        ckpt("V25_ENTRY LIBOBJ_CHAIN cf1394 self=%08x flag1be=%u lr=%08x", (unsigned)a, (unsigned)*f,
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_chain ? v25_orig_chain(a, b, c, d) : 0;
}
static uintptr_t v25_hook_wrap(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_wrap < 16) {
        v25_cnt_wrap++;
        volatile uint8_t *f = (volatile uint8_t *)(a + 0x1be);
        ckpt("V25_ENTRY LIBOBJ_WRAP cf1320 self=%08x flag1be=%u lr=%08x", (unsigned)a, (unsigned)*f,
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_wrap ? v25_orig_wrap(a, b, c, d) : 0;
}
static uintptr_t v25_hook_state(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_stateobj < 32) {
        v25_cnt_stateobj++;
        volatile uint32_t *o = (volatile uint32_t *)a;
        ckpt("V25_ENTRY APPFW_STATE obj=%08x +104=%08x +108=%08x +10c=%08x +110=%08x +114=%08x +118=%08x fc=%08x lr=%08x",
             (unsigned)a, (unsigned)o[0x104/4], (unsigned)o[0x108/4], (unsigned)o[0x10c/4], (unsigned)o[0x110/4],
             (unsigned)o[0x114/4], (unsigned)o[0x118/4], (unsigned)o[0xfc/4],
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_state ? v25_orig_state(a, b, c, d) : 0;
}
static uintptr_t v25_hook_wrapper(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_wrapper < 32) {
        v25_cnt_wrapper++;
        volatile uint32_t *o = (volatile uint32_t *)a;
        ckpt("V25_ENTRY APPFW_PANELWRAP obj=%08x +224=%08x lr=%08x", (unsigned)a, (unsigned)o[0x224/4],
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_wrapper ? v25_orig_wrapper(a, b, c, d) : 0;
}
static uintptr_t v25_hook_rev(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_rev < 32) {
        v25_cnt_rev++;
        volatile uint32_t *o = (volatile uint32_t *)a;
        ckpt("V25_ENTRY VDF_PANEL_REVERSE in=%08x state=%08x out=%08x lr=%08x", (unsigned)a, (unsigned)o[0],
             (unsigned)b, (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_rev ? v25_orig_rev(a, b, c, d) : 0;
}
static uintptr_t v25_hook_out(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d)
{
    if (v25_cnt_out < 32) {
        v25_cnt_out++;
        volatile uint8_t *p8 = (volatile uint8_t *)a;
        volatile uint32_t *p32 = (volatile uint32_t *)a;
        volatile uint16_t *p16 = (volatile uint16_t *)a;
        ckpt("V25_ENTRY VDF_PANEL_OUT in=%08x b0=%u w4=%08x h8=%u w12=%08x out=%08x lr=%08x", (unsigned)a,
             (unsigned)p8[0], (unsigned)p32[1], (unsigned)p16[4], (unsigned)p32[3], (unsigned)b,
             (unsigned)(uintptr_t)__builtin_return_address(0));
    }
    return v25_orig_out ? v25_orig_out(a, b, c, d) : 0;
}

''' + got_funcs + r'''

static void g5_v25_install_libob5(uintptr_t ob5_base)
{
    void *h = dlopen("dataflowInfraFramework.so", RTLD_NOLOAD | RTLD_LAZY);
    ckpt("V25 install libOb5 base=%08lx dataflow=%p", (unsigned long)ob5_base, h);
    v25_orig_setup = (v25_fn4_t)make_thumb_trampoline_8(ob5_base + 0x53820u, (void *)v25_hook_setup, "libOb5:SETUP53820 v25");
    v25_orig_scanfn = (v25_fn4_t)make_thumb_trampoline_8(ob5_base + 0x590d0u, (void *)v25_hook_scanfn, "libOb5:SCANFN590D0 v25");
''' + got_install + r'''
    {
        uintptr_t lo = g_libobj_base_real;
        if (lo) {
            /* 0xcf1394 前 8 字節含 PC 相對 bl，不能搬移，故不掛入口探針 */
            v25_orig_wrap = (v25_fn4_t)make_thumb_trampoline_8(lo + 0xcf1320u, (void *)v25_hook_wrap, "libObj:DISPWRAP cf1320 v25");
        } else {
            ckpt("V25 libObj base not set; libObj probes skipped");
        }
    }
}

static void g5_v25_install_appfw(uintptr_t app_base)
{
    if (!app_base) return;
    v25_orig_state = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x2ae6b64u, (void *)v25_hook_state, "appFw:STATE2ae6b64 v25");
    v25_orig_wrapper = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x2887adcu, (void *)v25_hook_wrapper, "appFw:PANELWRAP2887adc v25");
    v25_orig_rev = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x2b27400u, (void *)v25_hook_rev, "appFw:VDFREV2b27400 v25");
    v25_orig_out = (v25_fn4_t)make_thumb_trampoline_8(app_base + 0x2b2761cu, (void *)v25_hook_out, "appFw:VDFOUT2b2761c v25");
    ckpt("V25 appFw probes installed base=%08lx", (unsigned long)app_base);
}
'''
    return block, n_got


def main():
    s = SRC_V24.read_text(encoding="utf-8")
    assert "g5_v25_install_libob5" not in s, "already applied"

    # 1) 原生行爲：關閉強制輪換（只保留探針）
    s = must_replace(s, "    g_rot_force = 1;\n", "    g_rot_force = 0;\n")

    # 2) 生成 libOb5 Set 類 GOT 探針與入口探針（插入到 trans 之前）
    prologue_checks = [
        (LIB_OB5, 0x53820, "libOb5 setup 0x53820"),
        (LIB_OB5, 0x590d0, "libOb5 scanfn 0x590d0"),
        (LIB_APPFW, 0x2ae6b64, "appFw state 0x2ae6b64"),
        (LIB_APPFW, 0x2887adc, "appFw wrapper 0x2887adc"),
        (LIB_APPFW, 0x2b27400, "appFw vdf reverse 0x2b27400"),
        (LIB_APPFW, 0x2b2761c, "appFw vdf out 0x2b2761c"),
        (LIB_OBJ, 0xcf1320, "libObj wrapper 0xcf1320"),
    ]
    for p, va, label in prologue_checks:
        n = check_prologue(p, va, label)
        print(f"prologue ok: {label} ({n} bytes)")

    slots = got_set_slots()
    block, n_got = build_block(slots)
    s = must_replace(s, "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n",
                     block + "static void g5_install_trans_hook(uintptr_t ob5_base)\n{\n")

    # 3) 安裝點：libOb5（真機 REAL_OB5 路徑，DataScan 之後）與 appFw（__assert_fail 掛鉤之後）
    s = must_replace(s, "            g5_install_scan_hook(ob5_base);\n",
                     "            g5_install_scan_hook(ob5_base);\n            g5_v25_install_libob5(ob5_base);\n")
    s = must_replace(s,
        '        hook_got_slot(app_base, 0x0377b408u, (void *)astra_assert_ignore, "appFw.so GOT[__assert_fail]");\n',
        '        hook_got_slot(app_base, 0x0377b408u, (void *)astra_assert_ignore, "appFw.so GOT[__assert_fail]");\n'
        '        g5_v25_install_appfw(app_base);\n')

    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines); GOT probes: {n_got}")

    # 4) G4ISP VDF 隊列消息全量記錄的頭文件副本（放在 build/diag，引號包含優先於 ZVE10 源碼）
    h = HDR_SRC.read_text(encoding="utf-8")
    old_cond = "        if (g_g4isp_ctx.vdf_ack_count <= 20 || (g_g4isp_ctx.vdf_ack_count % 50) == 0) {\n"
    old_log = ('            logf_("G4ISP: [VDF_ACK_STUB #%u] 拦截队列 0x0059000e (subsys=0x%04x, cmd=0x%04x, param_id=0x%x) -> 伪造成功回执放行",\n'
               '                  g_g4isp_ctx.vdf_ack_count, subsys, cmd, param_id);\n')
    new_cond = "        if (g_g4isp_ctx.vdf_ack_count <= 400u) {\n"
    new_log = ('            uint32_t v25_pw[4] = {0u, 0u, 0u, 0u};\n'
               '            if (req != NULL && req_len >= 16u) memcpy(v25_pw, req, 16);\n'
               '            logf_("G4ISP: [VDF_ACK_STUB #%u] 拦截队列 0x0059000e (subsys=0x%04x, cmd=0x%04x, param_id=0x%x) p=%08x %08x %08x %08x -> 伪造成功回执放行",\n'
               '                  g_g4isp_ctx.vdf_ack_count, subsys, cmd, param_id, v25_pw[0], v25_pw[1], v25_pw[2], v25_pw[3]);\n')
    h = must_replace(h, old_cond, new_cond)
    h = must_replace(h, old_log, new_log)
    HDR_OUT.write_text(h, encoding="utf-8")
    print(f"wrote {HDR_OUT}")


if __name__ == "__main__":
    sys.exit(main())
