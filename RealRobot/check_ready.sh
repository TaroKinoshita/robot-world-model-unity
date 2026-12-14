#!/usr/bin/env bash
# Read-only checks before run_pick_all.ps1 (nothing moves). Prints OK / NG per item.
cd "$(dirname "$0")"
ok() { echo "  OK  $1"; }
ng() { echo "  NG  $1"; bad=1; }
bad=0
echo "ready check $(date +%H:%M:%S)"
ss -tn | grep -q ":50001 *192.168.1.118" && ok "pendant External Control connected" || ng "External Control NOT connected: pendant Stop -> Play"
ros2 node list 2>/dev/null | grep -q move_group && ok "MoveIt running" || ng "MoveIt not running"
ros2 service call /controller_manager/list_controllers controller_manager_msgs/srv/ListControllers "{}" 2>/dev/null \
  | tr ',' '\n' | grep -A1 "scaled_joint_trajectory_controller'" | grep -q "active" \
  && ok "arm controller active" || ng "arm controller not active (driver?)"
python3 - <<'EOF' && ok "gripper activated" || ng "gripper not activated: pendant UR+ -> Gripper -> Scan / Activate"
import socket, sys
try:
    s = socket.create_connection(("192.168.1.118", 63352), timeout=3); s.sendall(b"GET ACT\n")
    sys.exit(0 if s.recv(64).strip() == b"ACT 1" else 1)
except Exception:
    sys.exit(1)
EOF
age=$(( $(date +%s) - $(stat -c %Y cubes_latest_red.json) ))
[ "$age" -lt 60 ] && ok "camera detection fresh (${age} s; WSL clock may run ~20 s ahead of Windows)" || ng "camera detection old (${age} s): red_cube_detector.py running? camera plugged?"
[ $bad = 0 ] && echo "ALL OK -> run_pick_all.ps1" || echo "fix the NG items first"
