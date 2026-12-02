#!/usr/bin/env bash
# 刷寫 nflasha15（/usr）：注入 stage1 → bootstrap（stage2）→ 確認 partition-size → fastboot flash → reboot
# 用法：flash_image.sh <usr_prod_diag.ext2> <usr_prod_diag.json>
# 注意：只在用戶明確回覆「刷寫」後執行。失敗即中止，不盲目重啓。
set -u
IMG="$1"; JS="$2"
TOOLKIT="${TOOLKIT:-/path/to/a7r3-toolkit/fastboot}"
PY="${PY:-/path/to/tools/venv/bin/python}"
FB="${FB:-/path/to/tools/platform-tools/fastboot}"
B0="${B0:-/path/to/a7r3-toolkit/linux/session/a7r3-run-06/raw-backup-20261127-011944-d8b491f9/nflashaB0.read1.bin}"
EXP=$($PY -I -c "import json,sys;print(json.load(open(sys.argv[1]))['sha256'])" "$JS")
GOT=$(sha256sum "$IMG" | cut -d' ' -f1)
[ "$EXP" = "$GOT" ] || { echo "SHA MISMATCH expected=$EXP actual=$GOT"; exit 1; }
cd "$TOOLKIT" || exit 1
echo "== 1 stage1 inject"
$PY pico/inject_payload.py --port /dev/ttyACM0 --boot0 "$B0" --file prebuilt/stage1.bin --duration 15 --record-gap 0.002 2>&1 | tail -n 1
[ ${PIPESTATUS[0]} -eq 0 ] || { echo "inject failed - abort"; exit 1; }
sleep 3
echo "== 2 bootstrap (stage2; Access denied 時重試)"
OK=0
for t in 1 2 3; do $PY host/bootstrap.py --seconds 150 2>&1 | tail -n 1; [ ${PIPESTATUS[0]} -eq 0 ] && { OK=1; break; }; sleep 3; done
[ $OK -eq 1 ] || { echo "bootstrap failed - abort"; exit 1; }
echo "== 3 confirm nflasha15 size"
PS=$($FB getvar partition-size:nflasha15 2>&1 | tr -d '\r' | grep -o '0x[0-9a-fA-F]*' | head -n 1)
echo "partition-size:nflasha15 = $PS"
[ "$PS" = "0x12c00000" ] || { echo "stage2 check failed - abort"; exit 1; }
echo "== 4 flash nflasha15"
timeout 300 $FB flash nflasha15 "$IMG" 2>&1 | tail -n 2
[ ${PIPESTATUS[0]} -eq 0 ] || { echo "flash failed - do not reboot blindly"; exit 1; }
echo "== 5 reboot (撥杆需在 ON)"
timeout 60 $FB reboot 2>&1 | tail -n 1
for i in $(seq 1 40); do lsusb | grep -q '054c:096f' && break; sleep 2; done
lsusb | grep -iE '054c|18d1|2e8a' | sed 's/Bus [0-9]* Device [0-9]*: //'
