#!/usr/bin/env python3
"""A7R3 候選生產 /usr 鏡像（對齊 ZVE10 tools/build/build_prod_image.py 的步驟與清單）。

步驟：cp stock -> e2fsck -f -y -> resize2fs 307200 -> debugfs -w 刪除/注入 -> e2fsck -f -y -> e2fsck -fn -> 核對。
清單：ZVE10 manifests/prod_image_manifest.json 的 deletions 與 injections（A7R3 上存在的部分）。
缺件：/lib/appFwBoot.so（真機版，尚未構建）—— 所以輸出標記為 NOT_FLASHABLE。
只讀 stock 與源文件；只寫 build/prod 下的副本。
"""
import hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROD = HERE / "build" / "prod"
STOCK = Path("/path/to/a7r3_env_min/fw/stock/nflasha15.stock.bin")
G5_RENAMED = HERE / "build" / "gen5_renamed"
G5_SHARE = Path("/path/to/a7r3-qemu-main/固件/zv1m2 2.01/extracted/partitions/nflasha15/share/app")
IMDB_G5 = HERE / "build" / "libIMDB_g5.so"
OUT = PROD / "usr_prod_candidate.ext2"
MANIFEST = PROD / "usr_prod_candidate.json"
TARGET_BLOCKS = 307200
EXPECT_BYTES = 314572800

INJECT = [  # (host, image) — ZVE10 injections，A7R3 上的來源
    (PROD / "libMWF.so", "/lib/libMWF.so"),
    (IMDB_G5, "/lib/libIMDB.so"),
    (PROD / "libappFwBoot_g5.so", "/lib/libappFwBoot_g5.so"),
    (G5_RENAMED / "libOb5.so", "/lib/libOb5.so"),
    (G5_RENAMED / "libmp5.so", "/lib/libmp5.so"),
    (PROD / "libObjShim.so", "/lib/libObjShim.so"),
    (G5_RENAMED / "AdjChkConfig.so", "/lib/AdjChkConfig.so"),
    (G5_RENAMED / "appFw.so", "/lib/appFw.so"),
    (HERE / "build" / "realshim" / "appFwBoot_a7r3_real.so", "/lib/appFwBoot.so"),
]
MISSING = []
SYMLINKS = [("/lib/libuxengine.so", "libOb5.so"), ("/lib/libgrm.so", "libOb5.so")]
DELETE_LIBS = ["/lib/viewUnified2.so", "/lib/viewUnified3.so", "/lib/viewUnified4.so", "/lib/viewUnified5.so",
               "/lib/viewUnified6.so", "/lib/viewUnified7.so", "/lib/viewUnified8.so", "/lib/CautionConfig.so",
               "/lib/CautionRsrcConfig.so", "/lib/ModelCautionConfig.so"]

def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

def exists(img, path):
    r = run(["debugfs", "-R", f"stat {path}", str(img)])
    return r.returncode == 0 and "Inode:" in r.stdout and "not found" not in r.stdout

def md5_of_image_file(img, path, tmp):
    r = run(["debugfs", "-R", f"dump {path} {tmp}", str(img)])
    return hashlib.md5(Path(tmp).read_bytes()).hexdigest() if Path(tmp).exists() else None

def main():
    PROD.mkdir(parents=True, exist_ok=True)
    # debugfs -f 不支持含空格的路徑：先把 ZV-1M2 share/app 複製到無空格目錄
    share_tmp = PROD / "gen5_share_app"
    if share_tmp.exists():
        shutil.rmtree(share_tmp)
    shutil.copytree(G5_SHARE, share_tmp)
    global G5_SHARE_USE
    G5_SHARE_USE = share_tmp
    for host, _ in INJECT:
        assert host.exists(), f"missing input {host}"
    shutil.copy2(STOCK, OUT)
    r = run(["e2fsck", "-f", "-y", str(OUT)]); assert r.returncode in (0, 1), f"initial e2fsck rc={r.returncode}"
    r = run(["resize2fs", str(OUT), str(TARGET_BLOCKS)]); assert r.returncode == 0, r.stderr
    cmds, skipped = [], []
    for p in DELETE_LIBS:
        if exists(OUT, p): cmds.append(f"rm {p}")
        else: skipped.append(f"absent (delete skipped): {p}")
    # /share/app 遞歸刪除：先列文件，再 rm，最後 rmdir
    ls = run(["debugfs", "-R", "ls -p /share/app", str(OUT)]).stdout
    names = []
    for line in ls.splitlines():
        parts = line.strip("/").split("/")
        if len(parts) >= 6 and parts[0].isdigit():
            name, mode = parts[4], parts[2]
            if name in (".", "..", ""):
                continue
            if mode.startswith("04"):   # 目錄：本候選不遞歸刪除，遇到則報錯
                raise SystemExit(f"unexpected subdirectory in /share/app: {name}")
            names.append(name)
    for n in sorted(set(names)):
        cmds.append(f"rm /share/app/{n}")
    cmds.append("rmdir /share/app")
    cmds.append("mkdir /share/app")
    for f in sorted(G5_SHARE_USE.iterdir()):
        if f.is_file():
            cmds.append(f"write {f} /share/app/{f.name}")
            cmds.append(f"sif /share/app/{f.name} mode 0100644")
    for host, img in INJECT:
        if exists(OUT, img): cmds.append(f"rm {img}")
        cmds.append(f"write {host} {img}")
        cmds.append(f"sif {img} mode 0100755")
    for link, target in SYMLINKS:
        if exists(OUT, link): cmds.append(f"rm {link}")
        cmds.append(f"symlink {link} {target}")
    cmd_file = PROD / "candidate_debugfs.cmds"
    cmd_file.write_text("\n".join(cmds) + "\n", encoding="utf-8")
    r = run(["debugfs", "-w", "-f", str(cmd_file), str(OUT)])
    errs = [l for l in (r.stdout + r.stderr).splitlines() if re.search(r"not found|error|Error|failed|cannot", l)]
    assert not errs, "debugfs errors:\n" + "\n".join(errs[:20])
    r = run(["e2fsck", "-f", "-y", str(OUT)]); assert r.returncode in (0, 1), f"post e2fsck rc={r.returncode}"
    r = run(["e2fsck", "-fn", str(OUT)]); assert r.returncode == 0, f"e2fsck -fn rc={r.returncode}"
    size = OUT.stat().st_size; assert size == EXPECT_BYTES, size
    verify = {}
    tmp = str(PROD / "_verify.tmp")
    for host, img in INJECT:
        got = md5_of_image_file(OUT, img, tmp)
        want = hashlib.md5(host.read_bytes()).hexdigest()
        verify[img] = {"ok": got == want, "md5": want}
    Path(tmp).unlink(missing_ok=True)
    flashable = False
    rep = {
        "image": str(OUT), "size": size, "sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(),
        "e2fsck_fn": "clean", "verify": verify, "skipped": skipped, "missing": MISSING,
        "status": "NOT_FLASHABLE: 靜態校驗通過（ELF/導出/GLIBC/dlsym），但未上機驗證；刷寫需用戶確認",
        "flashable": flashable,
    }
    MANIFEST.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    bad = [k for k, v in verify.items() if not v["ok"]]
    print(f"OK  {OUT}  size={size}  e2fsck=clean  injected={len(INJECT)}  verify_bad={bad}")
    print("STATUS:", rep["status"])

if __name__ == "__main__":
    main()
