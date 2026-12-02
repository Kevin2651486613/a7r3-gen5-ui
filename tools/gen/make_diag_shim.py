#!/usr/bin/env python3
"""由 A7R3 真機版源碼生成帶檢查點的診斷版（只讀輸入，輸出到 build/diag）。
檢查點寫入 /log/astra/ckpt.txt（O_SYNC），崩潰信號寫入同一文件（含交接階段名、PC/LR/SP、寄存器、所在映射段）。
v3：增加 PARK 後補丁位點回讀、KEY/BRIDGE 標記、崩潰時 LR 與 /proc/self/maps 定位。
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE / "build" / "realshim" / "appFwBoot_a7r3_real.c"
OUT = HERE / "build" / "diag" / "appFwBoot_a7r3_diag.c"

PRE_INCLUDE = "#include <signal.h>\n#include <ucontext.h>\n"

BLOCK = r'''
/* ===== 診斷檢查點（ckpt）：寫入 /log/astra/ckpt.txt，O_SYNC，崩潰信號記錄 PC 與交接階段 ===== */
static void ckpt(const char *fmt, ...)
{
    char buf[256];
    va_list ap;
    int n;
    int fd;
    (void)mkdir("/log/astra", 0755);
    va_start(ap, fmt);
    n = vsnprintf(buf, sizeof buf - 2, fmt, ap);
    va_end(ap);
    if (n < 0) return;
    if (n > (int)sizeof buf - 2) n = (int)sizeof buf - 2;
    buf[n++] = '\n';
    fd = open("/log/astra/ckpt.txt", O_WRONLY | O_CREAT | O_APPEND | O_SYNC, 0644);
    if (fd >= 0) {
        (void)write(fd, buf, (size_t)n);
        close(fd);
    }
}

static void diag_maps_for(unsigned long a, char *out, size_t outn)
{
    static char mbuf[32768];
    size_t tot = 0;
    int fd;
    out[0] = 0;
    fd = open("/proc/self/maps", O_RDONLY);
    if (fd < 0) { snprintf(out, outn, "maps-open-failed"); return; }
    while (tot < sizeof mbuf - 1) {
        ssize_t r = read(fd, mbuf + tot, sizeof mbuf - 1 - tot);
        if (r <= 0) break;
        tot += (size_t)r;
    }
    close(fd);
    mbuf[tot] = 0;
    {
        char *line = mbuf;
        while (line && *line) {
            char *nl = strchr(line, '\n');
            char *end = NULL;
            unsigned long s0, e0;
            if (nl) *nl = 0;
            s0 = strtoul(line, &end, 16);
            if (end && *end == '-') {
                e0 = strtoul(end + 1, NULL, 16);
                if (a >= s0 && a < e0) { snprintf(out, outn, "%s", line); return; }
            }
            line = nl ? nl + 1 : NULL;
        }
    }
    snprintf(out, outn, "UNMAPPED");
}

/* 記錄補丁位點的前 8 字節與跳板字面量（回讀，確認寫入結果） */
static void diag_patchsite(const char *tag, uintptr_t va)
{
    unsigned char b[8];
    uint32_t lit;
    memcpy(b, (const void *)va, 8);
    memcpy(&lit, b + 4, 4);
    ckpt("PATCH %s @%08lx: %02x%02x%02x%02x %02x%02x%02x%02x lit=%08lx", tag, (unsigned long)va,
         b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7], (unsigned long)lit);
}

static void diag_sig(int sig, siginfo_t *si, void *ucv)
{
    unsigned long pc = 0, lr = 0, sp = 0, r0 = 0, r1 = 0, r2 = 0, r3 = 0;
    char mp[200], ml[200];
    unsigned long addr = si ? (unsigned long)(uintptr_t)si->si_addr : 0UL;
#if defined(__arm__)
    if (ucv) {
        ucontext_t *uc = (ucontext_t *)ucv;
        pc = uc->uc_mcontext.arm_pc;
        lr = uc->uc_mcontext.arm_lr;
        sp = uc->uc_mcontext.arm_sp;
        r0 = uc->uc_mcontext.arm_r0;
        r1 = uc->uc_mcontext.arm_r1;
        r2 = uc->uc_mcontext.arm_r2;
        r3 = uc->uc_mcontext.arm_r3;
    }
#else
    (void)ucv;
#endif
    ckpt("CRASH sig=%d tid=%ld stage=%s pc=%08lx lr=%08lx sp=%08lx addr=%08lx", sig, (long)syscall(224),
         g_real_handoff_stage, pc, lr, sp, addr);
    ckpt("REGS r0=%08lx r1=%08lx r2=%08lx r3=%08lx", r0, r1, r2, r3);
    diag_maps_for(pc, mp, sizeof mp);
    diag_maps_for(lr, ml, sizeof ml);
    ckpt("MAP pc %s", mp);
    ckpt("MAP lr %s", ml);
    signal(sig, SIG_DFL);
    raise(sig);
}

__attribute__((constructor(101))) static void diag_init_ctor(void)
{
    static const int sigs[] = { SIGSEGV, SIGBUS, SIGILL, SIGFPE, SIGABRT, SIGTRAP };
    struct sigaction sa;
    unsigned i;
    memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = diag_sig;
    sa.sa_flags = SA_SIGINFO;
    sigemptyset(&sa.sa_mask);
    for (i = 0; i < sizeof sigs / sizeof sigs[0]; i++)
        sigaction(sigs[i], &sa, NULL);
    ckpt("CTOR diag_init v3 installed");
}
'''

REPL = [
    ("    g4_handoff_real_device();\n",
     '    ckpt("HANDOFF_BEGIN");\n    g4_handoff_real_device();\n    ckpt("HANDOFF_DONE");\n', 1),
    ("    static const char *const chain[] = {\n",
     '    ckpt("CHAIN_BEGIN");\n    static const char *const chain[] = {\n', 1),
    ("        void *h = must_open(chain[i]);\n",
     '        ckpt("OPEN %s", chain[i]);\n        void *h = must_open(chain[i]);\n', 1),
    ("int Application_System_Init(void *arg)\n{\n",
     'int Application_System_Init(void *arg)\n{\n    ckpt("ASI_ENTER");\n', 1),
    ('    logf_("G3 调用 _Z4MainPv(Application_Start)");\n',
     '    ckpt("MAIN_CALL");\n    logf_("G3 调用 _Z4MainPv(Application_Start)");\n', 1),
    ("    park_libobj_rm_thread(base);\n",
     '    ckpt("PARK_BEGIN");\n    park_libobj_rm_thread(base);\n    ckpt("PARK_DONE");\n'
     '    diag_patchsite("rm_wait", base + 0x718fc0u);\n    diag_patchsite("rm_wait_sig", base + 0x719450u);\n', 1),
    ("    install_g4_key_intercept(base);\n",
     '    ckpt("KEY_BEGIN");\n    install_g4_key_intercept(base);\n    ckpt("KEY_DONE");\n', 1),
    ("    init_bridge_input(libobj_base, g_appfw_base);\n",
     '    ckpt("BRIDGE_BEGIN");\n    init_bridge_input(libobj_base, g_appfw_base);\n    ckpt("BRIDGE_DONE");\n', 1),
]

def main():
    s = SRC.read_text(encoding="utf-8")
    assert s.count("#include") >= 1
    first_inc = s.index("#include")
    s = s[:first_inc] + PRE_INCLUDE + s[first_inc:]
    anchor = "static void park_libobj_rm_thread(uintptr_t libobj_base)"
    assert s.count(anchor) == 1, "anchor park_libobj_rm_thread"
    s = s.replace(anchor, BLOCK + "\n" + anchor, 1)
    log = []
    for old, new, n in REPL:
        c = s.count(old)
        if c != n:
            sys.exit(f"count mismatch ({c} != {n}) for: {old[:60]!r}")
        s = s.replace(old, new)
        log.append(f"OK x{c}: {old.strip()[:60]}")
    OUT.write_text(s, encoding="utf-8")
    (HERE / "build" / "diag" / "diag_replacements.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(s.splitlines())} lines), {len(REPL)} checkpoint sites inserted")

if __name__ == "__main__":
    main()
