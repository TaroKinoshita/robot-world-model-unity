# RealRobot: UR5e read-only test

The robot is never moved. These scripts only read its state.
Ask the person using the robot before connecting, even for reading.

## Files
- `check_env.sh` – run FIRST: checks the PC (OS, Python, internet, network, robot ports, ROS, GPU). Changes nothing. Saves `env_<date>_<time>.txt`
- `setup.sh` – run once: checks Python and internet, makes `.venv` (works without sudo even if python3-venv/pip are missing), installs `ur_rtde`
- `ur_read_test.py` – connects, prints the state, records 30 s to `logs/`, and saves all output to `result_<date>_<time>.txt` in this folder
- `sample_plans/` – one matched pair from scene_0001
  (c000 wrist down, no hit / c001 wrist up, hit)

## Steps on the lab PC
1. Teach pendant: Menu (≡) > Settings > System > Network → write down the robot IP.
2. Open a terminal (Ctrl+Alt+T).
3. Copy this folder from the USB stick:
   ```bash
   cp -r /media/$USER/*/RealRobot ~/     # other distros: /run/media/$USER/*/RealRobot
   cd ~/RealRobot
   ```
4. Check the environment (changes nothing), then read the [OK]/[NG] lines:
   ```bash
   bash check_env.sh <ROBOT_IP>
   ```
4b. Set up (once):
   ```bash
   bash setup.sh
   ```
5. Run:
   ```bash
   source .venv/bin/activate
   python ur_read_test.py --ip <ROBOT_IP> --plan sample_plans/scene0001_c000_wrist_down.csv
   ```
6. During the 30 s recording, move one joint at a time in freedrive.
7. Copy `env_*.txt`, `result_*.txt` and `logs/` back to the USB stick.

## If Python is missing
`python3 --version` gives "command not found":

- With admin rights (ask the lab first):
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-venv python3-pip
  ```
- Without admin rights: install Miniconda in your home folder (no sudo):
  ```bash
  wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
  bash Miniconda3-latest-Linux-x86_64.sh -b -p ~/miniconda3
  source ~/miniconda3/bin/activate
  python --version
  ```
  Then run `bash setup.sh` again in this conda shell.

## If something fails
| Symptom | Likely cause |
|---|---|
| `ping` gets no answer | wrong IP, or the PC is on another network |
| `setup.sh` fails at pip | no internet, or Python too old/new for a ur_rtde wheel → photo of the error |
| "Could not connect" | robot off, or RTDE disabled → ask the lab |
