#!/usr/bin/env bash
# Step 0: check the lab PC environment. Changes NOTHING on the PC.
# Usage:  bash check_env.sh                 (PC only)
#         bash check_env.sh <ROBOT_IP>      (also checks the robot connection)
# Result is saved to env_<date>_<time>.txt next to this script.

cd "$(dirname "$0")"
OUT="env_$(date +%Y%m%d_%H%M%S).txt"
ROBOT_IP="$1"

have() { command -v "$1" >/dev/null 2>&1; }
ok()   { echo "  [OK]   $*"; }
ng()   { echo "  [NG]   $*"; }
info() { echo "  [info] $*"; }

{
echo "Lab PC environment check  $(date '+%Y-%m-%d %H:%M:%S')"
echo "user: $USER   host: $(hostname)"
echo

echo "== 1) Operating system =="
if [ -f /etc/os-release ]; then
  . /etc/os-release; ok "$PRETTY_NAME"
else
  ng "/etc/os-release not found"
fi
info "kernel: $(uname -r)   cpu: $(uname -m)"
echo

echo "== 2) Admin rights (sudo) =="
if have sudo && sudo -n true 2>/dev/null; then
  ok "sudo works without password"
elif have sudo; then
  info "sudo exists but needs a password (or not allowed). Not needed for setup.sh."
else
  info "no sudo command. Not needed for setup.sh."
fi
echo

echo "== 3) Python =="
if have python3; then
  ok "python3: $(python3 --version 2>&1)  at $(command -v python3)"
  python3 -c "import venv" 2>/dev/null && ok "venv module present" || ng "venv module missing"
  python3 -m ensurepip --version >/dev/null 2>&1 && ok "ensurepip present (normal venv will work)" \
    || info "ensurepip missing (setup.sh will use the no-sudo fallback)"
  python3 -m pip --version >/dev/null 2>&1 && ok "pip: $(python3 -m pip --version)" || info "pip not installed system-wide (fine)"
  python3 -c "import rtde_receive" 2>/dev/null && ok "ur_rtde already installed system-wide" || info "ur_rtde not installed yet"
else
  ng "python3 NOT found -> see README 'If Python is missing'"
fi
have conda && info "conda: $(conda --version 2>&1)"
echo

echo "== 4) Internet =="
if have python3 && python3 -c "import urllib.request; urllib.request.urlopen('https://pypi.org', timeout=10)" 2>/dev/null; then
  ok "https://pypi.org reachable (setup.sh can download ur_rtde)"
elif have curl && curl -s -m 10 -o /dev/null https://pypi.org; then
  ok "https://pypi.org reachable (curl)"
else
  ng "cannot reach https://pypi.org (no internet or proxy)"
fi
[ -n "$http_proxy$https_proxy$HTTP_PROXY$HTTPS_PROXY" ] && info "proxy set: ${https_proxy:-$HTTPS_PROXY}"
echo

echo "== 5) Network interfaces (this PC's IP addresses) =="
if have ip; then
  ip -brief addr 2>/dev/null | sed 's/^/  /'
elif have ifconfig; then
  ifconfig | grep -E "inet |flags" | sed 's/^/  /'
else
  hostname -I 2>/dev/null | sed 's/^/  /'
fi
echo

echo "== 6) Robot connection =="
if [ -z "$ROBOT_IP" ]; then
  info "no robot IP given. Run again as: bash check_env.sh <ROBOT_IP>"
else
  info "robot IP: $ROBOT_IP"
  if have ping; then
    ping -c 3 -W 2 "$ROBOT_IP" >/dev/null 2>&1 && ok "ping answers" \
      || info "ping gets no answer (can be blocked; port test below matters more)"
  fi
  for port in 30004 30001 29999; do
    case $port in
      30004) name="RTDE (used by ur_read_test.py)";;
      30001) name="primary interface";;
      29999) name="dashboard server";;
    esac
    if timeout 3 bash -c "</dev/tcp/$ROBOT_IP/$port" 2>/dev/null; then
      ok "port $port open: $name"
    else
      ng "port $port closed: $name"
    fi
  done
fi
echo

echo "== 7) Robot software already on this PC =="
[ -n "$ROS_DISTRO" ] && ok "ROS in this shell: $ROS_DISTRO" || info "ROS not active in this shell"
ls /opt/ros 2>/dev/null | sed 's/^/  [info] installed ROS: /'
have ros2 && info "ros2 command found"
if have python3; then
  python3 - <<'PY' 2>/dev/null
import importlib.util as u
for m in ["rtde_receive", "rtde_control", "urx", "rtde", "xarm"]:
    print(f"  [info] python module {m}: {'found' if u.find_spec(m) else 'not found'}")
PY
fi
echo

echo "== 8) GPU =="
if have nvidia-smi; then
  nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | sed 's/^/  [OK]   /'
else
  info "no nvidia-smi (no NVIDIA GPU or driver)"
fi
echo

echo "== 9) USB stick location =="
for d in /media/$USER /run/media/$USER; do
  [ -d "$d" ] && ls "$d" 2>/dev/null | sed "s#^#  [info] $d/#"
done
echo

echo "== 10) Disk space in home =="
df -h "$HOME" | tail -1 | awk '{print "  [info] free: "$4" of "$2}'
echo
echo "Done. Saved to: $(pwd)/$OUT"
} 2>&1 | tee "$OUT"
