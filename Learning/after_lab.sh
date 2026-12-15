#!/usr/bin/env bash
# After the lab: finish training (resumes; finished models are skipped) -> predictions for the lab layouts
# -> real vs prediction table.  Git Bash:  bash Learning/after_lab.sh
set -euo pipefail
cd "$(dirname "$0")/.."
RUNS=${1:-Docs/encoder_fix/results_reallab_v1_339}
bash Learning/reallab_train.sh Episodes/_reallab_v1 "$RUNS"
bash Learning/reallab_predict.sh Episodes/_reallab_lab_mu040 "$RUNS" Episodes/_reallab_v1
py -3.11 RealRobot/compare_real_vs_pred.py --runs "$RUNS"
for R in Docs/encoder_fix/results_reallab_pre Docs/encoder_fix/results_reallab_v1; do py -3.11 RealRobot/compare_real_vs_pred.py --runs $R > /dev/null; done   # frozen pre-lab models (main result) and 190-pair models
echo "== done: $RUNS/real_vs_pred.md  (also results_reallab_pre = frozen pre-lab models, the main result; results_reallab_v1 = 190 pairs)"
