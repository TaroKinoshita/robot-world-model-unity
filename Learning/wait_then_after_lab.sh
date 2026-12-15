#!/usr/bin/env bash
# wait until all 20 models of the 339-pair run are trained (tab c107), then predictions + real-vs-pred tables
cd "$(dirname "$0")/.."
R=Docs/encoder_fix/results_reallab_v1_339/runs
until [ $(ls $R/*.json | wc -l) -ge 20 ]; do echo "$(date +%H:%M) models done: $(ls $R/*.json | wc -l)/20"; sleep 60; done
sleep 20
bash Learning/after_lab.sh 2>&1 | tee Docs/encoder_fix/after_lab_339.log
