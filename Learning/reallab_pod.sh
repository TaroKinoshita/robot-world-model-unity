#!/usr/bin/env bash
# Runs ON THE RUNPOD POD (RTX 4090, PyTorch image). Real-lab Task 1, pre-lab models:
# train main_ss5 (4 reps x seed 0-4, max 40 epochs) on the frozen snapshot, then predict the lab layouts.
# Same settings as reallab_train.sh / reallab_predict.sh; two workers walk the plan from both ends
# (each run seeds itself, so a run is the same whichever worker does it; done runs are skipped).
# Expects /workspace/proj with Learning/, Episodes/_reallab_v1_pre/{_cache/wm_128x25.h5,excluded_pairs.json}
# and Episodes/_reallab_lab_mu040/_cache/wm_128x25.h5.  Writes /workspace/proj/results_pod.tar.gz
set -euo pipefail
cd /workspace/proj
TRAIN=Episodes/_reallab_v1_pre/_cache/wm_128x25.h5
LAB=Episodes/_reallab_lab_mu040/_cache/wm_128x25.h5
OUT=Docs/encoder_fix/results_reallab_pre
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 PYTHONIOENCODING=utf-8
pip install -q h5py >/dev/null 2>&1 || true
python -c "import torch, h5py, numpy; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0), 'h5py', h5py.__version__, 'numpy', numpy.__version__)" | tee pod_env.txt
sed 's/    P = plan(args.plan, args.epochs)/    P = plan(args.plan, args.epochs)[::-1]/' Learning/wm_encoder_study.py > Learning/wm_encoder_study_rev.py
grep -q 'plan(args.plan, args.epochs)\[::-1\]' Learning/wm_encoder_study_rev.py
mkdir -p "$OUT"
echo "== $(date -u '+%F %T') UTC train start" | tee -a pod_log.txt
python Learning/wm_encoder_study.py sweep --plan main_ss5 --cache "$TRAIN" --out "$OUT" --epochs 40 > w1.log 2>&1 &
P1=$!
sleep 60
python Learning/wm_encoder_study_rev.py sweep --plan main_ss5 --cache "$TRAIN" --out "$OUT" --epochs 40 > w2.log 2>&1 &
P2=$!
wait $P1 $P2
# the forward worker writes the summary; run once more so it covers the runs the reverse worker made
python Learning/wm_encoder_study.py sweep --plan main_ss5 --cache "$TRAIN" --out "$OUT" --epochs 40 > w3.log 2>&1
echo "== $(date -u '+%F %T') UTC train done; runs: $(ls $OUT/runs/*.json | wc -l)" | tee -a pod_log.txt
python Learning/wm_predict.py --runs "$OUT" --cache "$LAB" --train-cache "$TRAIN" --name lab_layouts > p1.log 2>&1
python Learning/wm_predict.py --runs "$OUT" --cache "$TRAIN" --train-cache "$TRAIN" --split val --name val > p2.log 2>&1
echo "== $(date -u '+%F %T') UTC predictions done" | tee -a pod_log.txt
cp pod_env.txt pod_log.txt w1.log w2.log w3.log p1.log p2.log "$OUT"/
tar czf results_pod.tar.gz "$OUT"
sha256sum results_pod.tar.gz | tee -a pod_log.txt
echo ALL_DONE | tee -a pod_log.txt
