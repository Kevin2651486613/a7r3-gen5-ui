#!/usr/bin/env python3
"""v17 探針（水平儀上游診斷）：在 build/diag 源碼上加入延時線程，啓動後 40 秒記錄：
PROBE_DEV  各設備節點 open 結果（compass/accel/tp/i2c 等）
PROBE_DEVNODE  /dev 下名稱含 comp/acc/sen/tp/ac 的節點
PROBE_MOD  /proc/modules 中相關內核模塊
由 REAL_OB5 真機路徑調用 g5_start_probe_sensors()。
"""
from pathlib import Path
import sys
DIAG = Path(__file__).resolve().parent / "build" / "diag" / "appFwBoot_a7r3_diag.c"
BLOCK = r'''
/* ===== v17 探針：水平儀上游（compass/accel 設備與內核模塊）診斷，啓動後 40 秒一次性記錄 ===== */
#include <dirent.h>
static void *g5_probe_sensors_thread(void *arg)
{
    static const char *const devs[] = { "/dev/compass", "/dev/blog_compass", "/dev/tp", "/dev/accel",
                                        "/dev/acc", "/dev/gsensor", "/dev/usb/sen", "/dev/i2c-0", "/dev/i2c-1" };
    unsigned i;
    DIR *d;
    int fd;
    (void)arg;
    sleep(40);
    for (i = 0; i < sizeof devs / sizeof devs[0]; i++) {
        fd = open(devs[i], O_RDONLY | O_NONBLOCK);
        ckpt("PROBE_DEV %s fd=%d errno=%d", devs[i], fd, fd >= 0 ? 0 : errno);
        if (fd >= 0) close(fd);
    }
    d = opendir("/dev");
    if (d) {
        struct dirent *de;
        int n = 0;
        while ((de = readdir(d)) && n < 40) {
            if (strstr(de->d_name, "comp") || strstr(de->d_name, "acc") || strstr(de->d_name, "sen") ||
                strstr(de->d_name, "tp") || strstr(de->d_name, "ac")) {
                ckpt("PROBE_DEVNODE %s", de->d_name);
                n++;
            }
        }
        closedir(d);
    } else {
        ckpt("PROBE_DEVNODE opendir failed errno=%d", errno);
    }
    fd = open("/proc/modules", O_RDONLY);
    if (fd >= 0) {
        static char mb[8192];
        ssize_t r = read(fd, mb, sizeof mb - 1);
        int n = 0;
        close(fd);
        if (r > 0) {
            char *line = mb;
            mb[r] = 0;
            while (line && *line && n < 40) {
                char *nl = strchr(line, '\n');
                if (nl) *nl = 0;
                if (strstr(line, "comp") || strstr(line, "acc") || strstr(line, "sen") || strstr(line, "tp") ||
                    strstr(line, "mag") || strstr(line, "ak")) {
                    ckpt("PROBE_MOD %.120s", line);
                    n++;
                }
                line = nl ? nl + 1 : NULL;
            }
            ckpt("PROBE_MOD total_bytes=%d", (int)r);
        }
    } else {
        ckpt("PROBE_MOD open failed errno=%d", errno);
    }
    return NULL;
}
static void g5_start_probe_sensors(void)
{
    pthread_t t;
    if (pthread_create(&t, NULL, g5_probe_sensors_thread, NULL) == 0) {
        pthread_detach(t);
        ckpt("PROBE_START sensor thread (40s delay)");
    } else {
        ckpt("PROBE_START pthread_create failed errno=%d", errno);
    }
}
'''
def main():
    s = DIAG.read_text(encoding="utf-8")
    assert "g5_start_probe_sensors" not in s, "already applied"
    anchor = "static void park_libobj_rm_thread(uintptr_t libobj_base)"
    assert s.count(anchor) == 1, "park anchor"
    s = s.replace(anchor, BLOCK + "\n" + anchor, 1)
    inst = "            g5_install_read_orientation_hook(ob5_base);\n"
    assert s.count(inst) == 1, "install anchor"
    s = s.replace(inst, inst + "            g5_start_probe_sensors();\n", 1)
    DIAG.write_text(s, encoding="utf-8")
    print("probe v17 applied")
if __name__ == "__main__":
    sys.exit(main())
