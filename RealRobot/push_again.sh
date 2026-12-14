#!/usr/bin/env bash
# One real push with no prompts, after a 10 s countdown (Taro at the e-stop, filming).
#   bash push_again.sh <scene> <cand> <record-name>
cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot
for i in 10 9 8 7 6 5 4 3 2 1; do echo "ARM MOVES in $i s"; sleep 1; done
python3 run_plan.py --mode real --yes --cand ../Episodes/_reallab_lab_mu040/$1/candidates/$2 --record logs/$3 $4
