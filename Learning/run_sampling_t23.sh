#!/bin/bash
# protocol 追記 14: Task 2・3 の 10 Hz / 1 Hz（本番と同じ plan、--epochs 100）
# 再開: もう一度このスクリプトを回すと、runs/ に結果がある run は飛ばして続きから回る（途中の run は最初からやり直し）
# 使い方: bash Learning/run_sampling_t23.sh（プロジェクトの直下で）
cd /c/UnityProjects/PerceptionTestHDRP
export PYTHONIOENCODING=utf-8
for a in "t2 _task2_v1 hz10" "t3 _task3_v1 hz10" "t2 _task2_v1 hz1" "t3 _task3_v1 hz1"; do
  set -- $a
  py -3.11 Learning/wm_encoder_study.py sweep --plan ${1}_ss5 --cache Episodes/$2/_cache/wm_128x$3.h5 --out Docs/encoder_fix/results_${1}_$3 --epochs 100 >> Docs/encoder_fix/train_${1}_$3.log 2>&1
  echo "$(date +%H:%M) $1 $3 exit $?"
done
echo ALL_DONE
