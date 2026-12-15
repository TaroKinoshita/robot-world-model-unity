#!/usr/bin/env bash
# One lab layout from start to end. Taro only places the box and the cylinder and presses Enter.
#   bash run_layout.sh 03            (the arm moves after 10 s countdowns; Taro at the e-stop)
# 1. fingertips mark the box corners (c0..c3) and the cylinder edge (y0..y3): tape under each, 20 s
# 2. arm to the start pose of the first push (before anything is on the table)
# 3. Enter after placing -> camera check -> push wrist_down -> back to start around the cylinder -> camera record
# 4. Enter after putting both back -> camera check -> push wrist_up -> back -> camera record
set -u
cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot
L=$1
read _ S MP WD WU < <(grep "^$L " <<'T'
01 scene_0003 mp0 c000 c001
02 scene_0001 mp1 c002 c003
03 scene_0011 mp0 c000 c001
04 scene_0005 mp0 c000 c001
05 scene_0015 mp0 c000 c001
06 scene_0009 mp1 c002 c003
07 scene_0019 mp0 c000 c001
08 scene_0013 mp0 c000 c001
T
)
[ -n "${S:-}" ] || { echo "unknown layout $L"; exit 1; }
LAY=../Docs/real_robot/lab_templates_20261214/layout_$L.json
CAND=../Episodes/_reallab_lab_mu040/$S/candidates
STAMP=$(date +%m%d_%H%M)
LOG=logs/layout_${L}_$STAMP.log
exec > >(tee -a "$LOG") 2>&1
echo "== layout $L  $S  $MP  wrist_down $WD  wrist_up $WU   log $LOG"
countdown() { for i in $(seq ${2:-10} -1 1); do echo "  $1 in $i s"; sleep 1; done; }
measure() {   # placement check (no args) or final record (mp branch)
  ( cd .. && cmd.exe /c "py -3.11 RealRobot\\measure_scene.py --depth-scale 1.0134 --layout Docs\\real_robot\\lab_templates_20261214\\layout_$L.json $*" ) 2>/dev/null | grep -E "cube|cylinder|appended"
}
# step tokens: Claude continues a step only by creating logs/GO_<step> (e.g. GO_push_wrist_up) after Taro said so.
# A bare logs/GO no longer works (12-16: a second Claude session's GO started a push without Taro's OK).
ask() { local id=$1; shift; echo; echo ">>>>> $*"; [ "${AUTO:-0}" = 1 ] && { echo "   (AUTO rehearsal: no wait)"; return; }
  echo ">>>>> then press Enter here (or Claude creates logs/GO_$id after Taro says so)"; rm -f logs/GO logs/GO_$id
  while true; do
    if read -r -t 1 _; then break; fi
    if [ -f logs/GO_$id ]; then rm -f logs/GO_$id; echo "   (GO_$id from Claude)"; break; fi
  done; }

if [ "${SKIP_MARK:-0}" != 1 ]; then
ask mark "Table EMPTY (no box, no cylinder)? Old tape marks removed?"
countdown "ARM MOVES (marking)"
echo "===== fingers CLOSE (the closed fingertips point at each mark; only the fingers move)"
[ "${SKIP_CLOSE:-0}" = 1 ] || python3 gripper_push_test.py 255 || { echo "STOPPED: gripper did not close"; exit 1; }
for p in c0 c1 c2 c3 y0 y1 y2 y3; do
  echo "===== mark $p  ($([ ${p:0:1} = c ] && echo 'BOX corner' || echo 'CYLINDER edge'))"
  python3 point_ref.py $p --layout $L --yes || { echo "STOPPED while marking $p"; exit 1; }
  for i in $(seq ${MARK_S:-8} -1 1); do echo "  TAPE under the fingertips now: $p ($i s)"; sleep 1; done
done
echo "===== arm up and away (park, 30 cm above the table)"
python3 point_ref.py park --yes --height 300 || { echo "STOPPED while parking"; exit 1; }
echo "===== arm to the start pose (table still empty)"
python3 run_plan.py --mode real --yes --layout $LAY --cand $CAND/$WD --stop-after start ${EXTRA:-} || { echo "STOPPED"; exit 1; }

fi
for BR in ${BRANCHES:-wrist_down wrist_up}; do
  C=$([ $BR = wrist_down ] && echo $WD || echo $WU)
  if [ $BR = wrist_down ]; then
    ask place_$BR "Put the BOX on the 4 box marks (c) and the CYLINDER on the 4 edge marks (y)."
  else
    ask place_$BR "Put the BOX and the CYLINDER back on their marks (stand the cylinder up if it fell)."
  fi
  echo "-- camera check of the placement (planned vs measured):"; measure
  T=$(date +%H%M%S)   # keep every placement (seed_<seed>.json is overwritten by the next one)
  SEED=$(grep -o '"seed": *[0-9]*' $LAY | grep -o '[0-9]*$')
  for e in json _points.npz; do f=../Episodes/_measured/seed_${SEED}$( [ $e = json ] && echo .json || echo $e ); \
    [ -f $f ] && cp $f ../Episodes/_measured/before_${SEED}_${BR}_${T}$( [ $e = json ] && echo .json || echo $e ); done
  echo "   (box should be within ~5 mm; if not, fix it and press Ctrl-C, then run again)"
  ask push_$BR "OK to push $BR? (stand at the e-stop, start the video)"
  countdown "ARM MOVES ($BR push)"
  python3 run_plan.py --mode real --yes --layout $LAY --cand $CAND/$C --return-start ${EXTRA:-} \
      --record logs/run_L${L}_${BR}_$STAMP || { echo "STOPPED during $BR"; exit 1; }
  echo "-- camera record of the final box position:"; measure --after $MP $BR
  echo "   write on the sheet: did the arm hit the cylinder? did the box tip?"
done
echo "== layout $L DONE.  log $LOG"
