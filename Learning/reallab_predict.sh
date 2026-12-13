#!/usr/bin/env bash
# Predictions for the lab layouts (all pairs of the lab-layout folder) with the real-lab models,
# plus the same sim evaluation on the training data's test split.
#   bash Learning/reallab_predict.sh Episodes/_reallab_lab Docs/encoder_fix/results_reallab_v1 Episodes/_reallab_v1
set -euo pipefail
cd "$(dirname "$0")/.."
LAB=${1:-Episodes/_reallab_lab}
RUNS=${2:-Docs/encoder_fix/results_reallab_v1}
TRAIN=${3:-Episodes/_reallab_v1}
[ -f "$LAB/_cache/wm_128x25.h5" ] || py -3.11 Learning/wm_cache.py --episodes "$LAB"
export PYTHONIOENCODING=utf-8
py -3.11 Learning/wm_predict.py --runs "$RUNS" --cache "$LAB/_cache/wm_128x25.h5" \
    --train-cache "$TRAIN/_cache/wm_128x25.h5" --name lab_layouts
py -3.11 Learning/wm_predict.py --runs "$RUNS" --cache "$TRAIN/_cache/wm_128x25.h5" \
    --train-cache "$TRAIN/_cache/wm_128x25.h5" --split val --name val
echo "== predictions: $RUNS/preds_lab_layouts, $RUNS/eval_lab_layouts.md, $RUNS/eval_val.md"
