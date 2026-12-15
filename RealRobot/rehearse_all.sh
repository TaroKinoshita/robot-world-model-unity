#!/usr/bin/env bash
# URSim rehearsal of every lab layout with run_layout.sh (no waiting, 2 s marking, fake gripper).
cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot
for L in ${@:-01 02 04 05 06 07 08}; do
  AUTO=1 MARK_S=2 EXTRA=--gripper=ros bash run_layout.sh $L > /dev/null 2>&1
  f=$(ls -t logs/layout_${L}_*.log | head -1)
  r=$(grep -cE "^    done" $f); bad=$(grep -E "STOPPED|REFUSED|RETURN: no|FAILED|DID NOT" $f | head -2 | tr '\n' ' ')
  echo "layout $L: $(grep -q "layout $L DONE" $f && echo DONE || echo NOT-DONE)  moves-done $r  $bad  ($f)" | tee -a logs/rehearse_all.txt
done
