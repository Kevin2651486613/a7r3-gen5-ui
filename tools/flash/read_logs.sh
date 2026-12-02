#!/usr/bin/env bash
# 讀取 /log（nflasha11，FAT）中的 ckpt.txt、boot.log、boot.prev.log。讀取會重置相機，之後停在 stage2，需要自行決定是否 reboot。
# 用法：read_logs.sh <輸出目錄>
# 依賴：fetch_nflasha11_v23.py 的 OUT 路徑需改爲 <輸出目錄>/nflasha11.bin；讀完即刪除原始 500 MB 鏡像（只保留文本）。
set -u
OUTDIR="${1:?usage: read_logs.sh <outdir>}"; mkdir -p "$OUTDIR"
TOOLKIT="${TOOLKIT:-/path/to/a7r3-toolkit/fastboot}"
PY="${PY:-/path/to/tools/venv/bin/python}"
B0="${B0:-/path/to/a7r3-toolkit/linux/session/a7r3-run-06/raw-backup-20261127-011944-d8b491f9/nflashaB0.read1.bin}"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLKIT" || exit 1
$PY pico/inject_payload.py --port /dev/ttyACM0 --boot0 "$B0" --file prebuilt/stage1.bin --duration 15 --record-gap 0.002 2>&1 | tail -n 1
[ ${PIPESTATUS[0]} -eq 0 ] || { echo "inject failed"; exit 1; }
sleep 3
OK=0; for t in 1 2 3; do $PY host/bootstrap.py --seconds 150 2>&1 | tail -n 1; [ ${PIPESTATUS[0]} -eq 0 ] && { OK=1; break; }; sleep 3; done
[ $OK -eq 1 ] || { echo "bootstrap failed"; exit 1; }
# fetch 偶爾在 bootstrap 後超時，重試一次即可
for t in 1 2 3; do $PY "$HERE/fetch_nflasha11_v23.py" "$OUTDIR/nflasha11.bin" 2>&1 | tail -n 1; [ -f "$OUTDIR/nflasha11.bin" ] && break; sleep 3; done
[ -f "$OUTDIR/nflasha11.bin" ] || { echo "fetch failed"; exit 1; }
$PY "$HERE/parse_ckpt_boot3.py" "$OUTDIR/nflasha11.bin" 2>&1 | grep -v -i 'warn\|declare_namespace' | tail -n 3
rm -f "$OUTDIR/nflasha11.bin"
echo "文本已提取到 $OUTDIR；原始鏡像已刪除。相機停在 stage2，需 fastboot reboot 並確認撥杆位置。"
