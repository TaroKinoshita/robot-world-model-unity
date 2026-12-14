#!/usr/bin/env bash
# PLANNING-ONLY check of the 16 lab runs (8 layouts x wrist_down/wrist_up) on the REAL driver: nothing moves.
cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot
E=../Episodes/_reallab_lab_mu040
while read L S C1 C2; do
  for C in $C1 $C2; do
    echo "=== layout $L  $S/$C"
    python3 run_plan.py --cand $E/$S/candidates/$C --mode real --stop-after check 2>&1 | grep -E "branch|fingertips|checks|REFUSED|  - |TCP"
  done
done <<'T'
01 scene_0003 c000 c001
02 scene_0001 c002 c003
03 scene_0011 c000 c001
04 scene_0005 c000 c001
05 scene_0015 c000 c001
06 scene_0009 c002 c003
07 scene_0019 c000 c001
08 scene_0013 c000 c001
T
