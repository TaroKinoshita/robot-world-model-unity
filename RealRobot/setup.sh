#!/usr/bin/env bash
# Run once on the lab PC (Linux): prepares Python and installs ur_rtde.
# Usage:  bash setup.sh
# No admin rights (sudo) needed. Nothing is installed system-wide:
# everything goes into ./.venv inside this folder.
set -e
cd "$(dirname "$0")"

echo "== 1) Check Python =="
if ! command -v python3 >/dev/null; then
  echo "python3 not found."
  echo "  With admin rights: sudo apt update && sudo apt install -y python3 python3-venv"
  echo "  Without admin rights: see 'If Python is missing' in README.md (Miniconda)"
  exit 1
fi
python3 --version

echo "== 2) Check internet (needed to download ur_rtde) =="
if ! python3 -c "import urllib.request; urllib.request.urlopen('https://pypi.org', timeout=10)" 2>/dev/null; then
  echo "Cannot reach https://pypi.org. This PC has no internet (or a proxy blocks it)."
  echo "Stop here and ask the lab how this PC reaches the internet."
  exit 1
fi
echo "internet OK"

echo "== 3) Create a private environment (.venv) =="
if [ ! -x .venv/bin/python ]; then
  rm -rf .venv
  if python3 -m venv .venv 2>/dev/null; then
    echo "venv created (normal way)"
  else
    # Ubuntu often lacks python3-venv / pip. Fallback without sudo:
    echo "Normal venv failed (python3-venv missing). Using fallback without sudo."
    rm -rf .venv
    python3 -m venv --without-pip .venv
    python3 -c "import urllib.request; urllib.request.urlretrieve('https://bootstrap.pypa.io/get-pip.py', 'get-pip.py')"
    .venv/bin/python get-pip.py
    rm -f get-pip.py
  fi
fi
source .venv/bin/activate

echo "== 4) Install ur_rtde =="
python -m pip install --upgrade pip
python -m pip install --only-binary=:all: ur_rtde || {
  echo "No ready-made ur_rtde package for this Python version ($(python --version))."
  echo "Take a photo of this screen. (Building from source needs extra system packages.)"
  exit 1
}

python -c "import rtde_receive; print('ur_rtde OK')"
echo "Done. Next:"
echo "  source .venv/bin/activate"
echo "  python ur_read_test.py --ip <ROBOT_IP>"
