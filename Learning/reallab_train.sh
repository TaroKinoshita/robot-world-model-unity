#!/usr/bin/env bash
# Real-lab Task 1 (experiment_plan_20261214_ja.md §7): exclusions -> cache -> 4 models x seed 0-4.
# Same training settings as results_main_v1v2_ckpt (protocol: main_ss5, max 40 epochs, early stopping).
#   bash Learning/reallab_train.sh Episodes/_reallab_v1 Docs/encoder_fix/results_reallab_v1
set -euo pipefail
cd "$(dirname "$0")/.."
DATA=${1:-Episodes/_reallab_v1}
OUT=${2:-Docs/encoder_fix/results_reallab_v1}
CACHE=$DATA/_cache/wm_128x25.h5
echo "== $(date -u '+%F %T') UTC  data $DATA  out $OUT"
py -3.11 Learning/make_exclusions.py "$DATA"
if [ -f "$CACHE" ]; then echo "cache exists: $CACHE (delete it to rebuild)"; else py -3.11 Learning/wm_cache.py --episodes "$DATA"; fi
py -3.11 Learning/wm_encoder_study.py sweep --plan main_ss5 --cache "$CACHE" --out "$OUT" --epochs 40
echo "== $(date -u '+%F %T') UTC  training done"
