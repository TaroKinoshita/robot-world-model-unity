#!/usr/bin/env bash
# Real-lab Task 1, "predictions frozen before the lab" on this PC (instead of RunPod; Taro 2026-12-14).
# At the given UTC time: snapshot the finished pairs -> exclusions -> cache (memo) -> 4 models x seed 0-4
# -> predictions for the lab layouts and val -> sha256 manifest with the time (FROZEN.txt).
# Unity keeps generating meanwhile (the snapshot uses junctions, so nothing is copied or stopped).
#   bash Learning/reallab_local_pre.sh 202612140600
set -euo pipefail
cd "$(dirname "$0")/.."
START=${1:-202612140600}          # UTC, yyyymmddHHMM
SRC=Episodes/_reallab_v1
PRE=Episodes/_reallab_v1_pre
OUT=Docs/encoder_fix/results_reallab_pre
LAB=Episodes/_reallab_lab_mu040
until [ "$(date -u +%Y%m%d%H%M)" -ge "$START" ]; do sleep 30; done
echo "== $(date -u '+%F %T') UTC  snapshot"
py -3.11 Learning/reallab_snapshot.py "$SRC" "$PRE"
bash Learning/reallab_train.sh "$PRE" "$OUT"
bash Learning/reallab_predict.sh "$LAB" "$OUT" "$PRE"
{
  echo "frozen_utc: $(date -u '+%F %T')"
  echo "train_data: $PRE ($(py -3.11 -c "import json;print(len(json.load(open('$PRE/snapshot.json',encoding='utf-8'))['pairs']))" 2>/dev/null || echo '?') pairs)"
  echo "git_head: $(git rev-parse HEAD)"
  echo "sha256 of every file in $OUT and of the two caches:"
  (cd "$OUT" && find . -type f ! -name FROZEN.txt -print0 | sort -z | xargs -0 sha256sum)
  sha256sum "$PRE/_cache/wm_128x25.h5" "$LAB/_cache/wm_128x25.h5"
} > "$OUT/FROZEN.txt"
echo "== $(date -u '+%F %T') UTC  PRE_DONE  -> $OUT/FROZEN.txt"
