#!/usr/bin/env python3
"""v20 探針：啓動後 45 秒記錄 /dev 全部節點名與本進程全部線程名（找 UDIF 加速度設備與 psm_acc 線程）。只讀，不改變行爲。"""
from pathlib import Path
import sys
DIAG = Path(__file__).resolve().parent / "build" / "diag" / "appFwBoot_a7r3_diag.c"
BLOCK = r'''
/* ===== v20 探針：全部 /dev 節點名與本進程線程名（找 UDIF 加速度設備與 psm_acc 線程）===== */
static void *g5_probe_all_thread(void *arg)
{
    DIR *d;
    int n = 0;
    (void)arg;
    sleep(45);
    d = opendir("/dev");
    if (d) {
        struct dirent *de;
        while ((de = readdir(d)) && n < 400) {
            ckpt("PROBE_DEVALL %s", de->d_name);
            n++;
        }
        closedir(d);
    } else {
        ckpt("PROBE_DEVALL opendir failed errno=%d", errno);
    }
    d = opendir("/proc/self/task");
    if (d) {
        struct dirent *de;
        n = 0;
        while ((de = readdir(d)) && n < 120) {
            char path[64], comm[64];
            int fd;
            ssize_t r;
            if (de->d_name[0] == '.') continue;
            snprintf(path, sizeof path, "/proc/self/task/%s/comm", de->d_name);
            fd = open(path, O_RDONLY);
            comm[0] = 0;
            if (fd >= 0) {
                r = read(fd, comm, sizeof comm - 1);
                close(fd);
                if (r > 0) { comm[r] = 0; if (comm[r - 1] == '\n') comm[r - 1] = 0; }
            }
            ckpt("PROBE_THREAD %s %s", de->d_name, comm);
            n++;
        }
        closedir(d);
    }
    return NULL;
}
static void g5_start_probe_all(void)
{
    pthread_t t;
    if (pthread_create(&t, NULL, g5_probe_all_thread, NULL) == 0) pthread_detach(t);
}
'''
def main():
    s = DIAG.read_text(encoding="utf-8")
    assert "g5_start_probe_all" not in s, "already applied"
    anchor = "static void park_libobj_rm_thread(uintptr_t libobj_base)"
    assert s.count(anchor) == 1
    s = s.replace(anchor, BLOCK + "\n" + anchor, 1)
    inst = "            g5_make_compass_link();\n"
    assert s.count(inst) == 1, "install anchor"
    s = s.replace(inst, inst + "            g5_start_probe_all();\n", 1)
    DIAG.write_text(s, encoding="utf-8")
    print("probe v20 applied")
if __name__ == "__main__":
    sys.exit(main())
