#!/usr/bin/env python3
"""由 ZVE10 appFwBoot_g4host.c 生成 A7R3 版真機引導器源碼（只讀輸入，輸出到 build/realshim）。
替換依據見 offset_map_a7r3.json。每條替換都斷言出現次數，不匹配即報錯。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC = Path("/path/to/ZVE10-Astra-Public/src/appFwBoot_g4host.c")
OUT = HERE / "build" / "realshim" / "appFwBoot_a7r3_real.c"

HELPERS = r'''
/* ===== A7R3 適配（見 offset_map_a7r3.json）===== */
static void *a7r3_infra_tp_instance(uintptr_t g4base)
{
    typedef void *(*get_fn_t)(void);
    return ((get_fn_t)((g4base + 0x843b38u) | 1u))();   /* InfraTp::GetInstance */
}
static void *a7r3_infra_input_instance(uintptr_t g4base)
{
    typedef void *(*get_fn_t)(void);
    return ((get_fn_t)((g4base + 0x84c004u) | 1u))();   /* InfraInput::GetInstance */
}
'''

# (old, new, expected_count)
REPL = [
    ("(libobj_base + 0x775120u)", "(libobj_base + 0x718fc0u)", 1),
    ("(libobj_base + 0x7755b0u)", "(libobj_base + 0x719450u)", 1),
    ("(libobj_base + 0x775121u)", "(libobj_base + 0x718fc1u)", 1),
    ("(libobj_base + 0x7755b1u)", "(libobj_base + 0x719451u)", 1),
    ("((g4_void_fn_t)(g4base + 0x774111u))()", "((g4_void_fn_t)(g4base + 0x717fb1u))()", 1),
    ("((g4_void_fn_t)(g4base + 0x6f923du))()", "((g4_void_fn_t)(g4base + 0x6fe325u))()", 1),
    ("uintptr_t tp_sus_va = g4base + 0x008b9e54u;", "uintptr_t tp_sus_va = g4base + 0x843c38u;", 1),
    ("const uintptr_t send_addr = g4base + 0x008c0db8u;", "const uintptr_t send_addr = g4base + 0x84ab28u;", 1),
    ("void *pTp = *(void *volatile *)(g4base + 0x014924b0u);", "void *pTp = a7r3_infra_tp_instance(g4base);", 1),
    ("void *pIn = *(void *volatile *)(g4base + 0x014924dcu);", "void *pIn = a7r3_infra_input_instance(g4base);", 1),
    ("void *pG4Tp = *(void *volatile *)(g4base + 0x014924b0u);", "void *pG4Tp = a7r3_infra_tp_instance(g4base);", 1),
    ('patch_thumb_jump_unaligned12(libobj_base + 0x11fd46u, (void *)hook_callback_direct, "libObj:InputService::callback_direct");',
     'logf_("A7R3: callback_direct hook skipped (unmapped, see offset_map_a7r3.json)");', 1),
    ('patch_thumb_jump_unaligned12(libobj_base + 0x11ece5u, (void *)hook_callback_direct, "libObj:InputService::callback_dial_signed_speed");',
     'logf_("A7R3: callback_dial_signed_speed hook skipped (unmapped)");', 1),
    ('hook_got_slot(g4base, 0x13d92b0u, (void *)hook_pthread_create_tracker, "libObj.so GOT[pthread_create]");',
     'logf_("A7R3: libObj GOT 0x13d92b0 tracker skipped (ZVE10 slot is MprIf::EnterDubbing)");', 1),
    ('patch_thumb_jump((void *)(mpr_base + 0x007eed8cu + 1u), (void *)stub_mpr_log_queue_read, "libmpr:log_queue_read");',
     'logf_("A7R3: libmpr log_queue_read guard skipped (unmapped)");', 1),
    ('hook_got_slot(mpr_base, 0x00c49994u, (void *)hook_pthread_create_tracker, "libmpr.so GOT[pthread_create]");',
     'logf_("A7R3: libmpr GOT tracker skipped (unmapped)");', 1),
    ("const uintptr_t default_off = 0x854670u;", "const uintptr_t default_off = 0x78c380u;", 1),
    ('        logf_("STUB_WARN: fallback getter var 0x148a6bc");\n        void **pGetterVar = (void **)(base + 0x148a6bcu);\n        *pGetterVar = (void *)dummy_context_getter;\n',
     '        logf_("STUB_WARN: A7R3 SetContextGetter not found; fallback write to 0x148a6bc skipped");\n', 1),
]

def main():
    s = SRC.read_text(encoding="utf-8")
    log = []
    for old, new, n in REPL:
        c = s.count(old)
        if c != n:
            sys.exit(f"count mismatch ({c} != {n}) for: {old[:80]}")
        s = s.replace(old, new)
        log.append(f"OK x{c}: {old[:70]}")
    # 插入 helper：放在第一處 "static void park_libobj_rm_thread" 之前
    anchor = "static void park_libobj_rm_thread(uintptr_t libobj_base)"
    assert s.count(anchor) == 1, "anchor"
    s = s.replace(anchor, HELPERS + "\n" + anchor, 1)
    OUT.write_text(s, encoding="utf-8")
    (HERE / "build" / "realshim" / "replacements.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines); {len(REPL)} replacements OK")

if __name__ == "__main__":
    main()
