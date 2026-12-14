#!/usr/bin/env bash
# Mark one layout's cube corners with the fingertips, no prompts (Taro at the e-stop, with tape and pen).
#   bash mark_layout.sh 03
cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot
L=$1
for i in 10 9 8 7 6 5 4 3 2 1; do echo "ARM MOVES in $i s (layout $L corners)"; sleep 1; done
for c in c0 c1 c2 c3; do
  echo "===== corner $c"
  python3 point_ref.py $c --layout $L --yes || { echo "STOPPED at corner $c"; exit 1; }
  for i in $(seq 20 -1 1); do echo "  MARK corner $c now  ($i s)"; sleep 1; done
done
echo "===== arm up to 200 mm"
python3 point_ref.py c3 --layout $L --yes --height 200
echo "DONE: place the box on the 4 marks"
