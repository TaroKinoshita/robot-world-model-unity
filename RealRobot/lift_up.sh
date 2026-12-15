#!/usr/bin/env bash
cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot
for i in $(seq 10 -1 1); do echo "  ARM goes straight UP in $i s"; sleep 1; done
python3 lift_up.py --up ${1:-0.15} --yes 2>&1 | grep -vE "WARN|Possible|TF_OLD"
