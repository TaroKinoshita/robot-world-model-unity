"""UR5e read-only test (the robot is NEVER moved).

Only ur_rtde's RTDEReceiveInterface is used. It is receive-only and has no
function that sends motion commands.

What it does
  1. Connects and prints the robot mode, safety mode, current joint angles
     and TCP pose.
  2. Records to CSV at about 100 Hz for a given number of seconds
     (same columns as the planned executed.csv).
  3. While recording, shows which joint moved the most. Move one joint at a
     time in freedrive to check that the joint ORDER and SIGN match the
     simulation CSV.
  4. (with --plan) Prints the difference between the current pose and the
     start pose of a planned trajectory CSV. Display only, no motion.
  5. Saves everything printed to result_<date>_<time>.txt next to this script.

Usage
  python3 ur_read_test.py --ip 192.168.x.x
  python3 ur_read_test.py --ip 192.168.x.x --seconds 60
  python3 ur_read_test.py --ip 192.168.x.x --plan sample_plans/scene0001_c000_wrist_down.csv
"""
import argparse
import csv
import math
import os
import sys
import time
from datetime import datetime

JOINTS = ["shoulder_link", "upper_arm_link", "forearm_link",
          "wrist_1_link", "wrist_2_link", "wrist_3_link"]

ROBOT_MODE = {-1: "no controller", 0: "disconnected", 1: "confirm safety", 2: "booting",
              3: "power off", 4: "power on (brakes engaged)", 5: "idle",
              6: "backdrive", 7: "running"}
SAFETY_MODE = {1: "normal", 2: "reduced", 3: "PROTECTIVE STOP (contact detected)",
               4: "recovery", 5: "safeguard stop", 6: "system emergency stop",
               7: "robot emergency stop (button)", 8: "violation", 9: "fault"}


class Tee:
    """Print to the screen and also save the same text to a .txt file."""
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.screen = sys.stdout

    def write(self, text):
        self.screen.write(text)
        self.f.write(text)
        self.f.flush()

    def flush(self):
        self.screen.flush()
        self.f.flush()


def load_plan_start(path):
    with open(path, newline="") as f:
        row = next(csv.DictReader(f))
    return [float(row[j]) for j in JOINTS]


def main():
    ap = argparse.ArgumentParser(description="UR5e read-only test (no motion).")
    ap.add_argument("--ip", required=True,
                    help="Robot IP (teach pendant: Settings > System > Network)")
    ap.add_argument("--seconds", type=float, default=30, help="Recording length in seconds")
    ap.add_argument("--hz", type=float, default=100, help="Recording rate")
    ap.add_argument("--plan", help="Planned trajectory CSV (compare start pose only, no motion)")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
    report = os.path.join(here, f"result_{stamp}.txt")
    sys.stdout = Tee(report)
    print(f"UR5e read-only test  {datetime.now():%Y-%m-%d %H:%M:%S}  ip={args.ip}")

    try:
        from rtde_receive import RTDEReceiveInterface
    except ImportError:
        sys.exit("ur_rtde is not installed. Run first: bash setup.sh")

    print(f"[connect] {args.ip} ...")
    try:
        r = RTDEReceiveInterface(args.ip)
    except Exception as e:
        sys.exit(f"[FAILED] Could not connect: {e}\n"
                 f"  - does 'ping {args.ip}' answer?\n"
                 f"  - is the IP correct?\n"
                 f"  - is the robot powered on / is RTDE (port 30004) enabled? (ask the lab)")
    print("[connected]")

    q = r.getActualQ()
    tcp = r.getActualTCPPose()
    rm, sm = r.getRobotMode(), r.getSafetyMode()
    print(f"Robot mode : {rm} = {ROBOT_MODE.get(rm, '?')}")
    print(f"Safety mode: {sm} = {SAFETY_MODE.get(sm, '?')}")
    print("Current joint angles (rad / deg):")
    for name, v in zip(JOINTS, q):
        print(f"  {name:15s} {v:+.4f}  ({math.degrees(v):+7.1f} deg)")
    print("TCP pose (Base frame; m, rotation vector rad): "
          + ", ".join(f"{v:+.4f}" for v in tcp))
    print("  Note: the pendant shows mm. value x 1000 should match the pendant.")

    if args.plan:
        start = load_plan_start(args.plan)
        print(f"\n[difference to plan start pose] {os.path.basename(args.plan)}  (robot is NOT moved)")
        for name, a, b in zip(JOINTS, q, start):
            print(f"  {name:15s} now {a:+.3f}  plan {b:+.3f}  diff {math.degrees(a - b):+7.1f} deg")

    os.makedirs(os.path.join(here, "logs"), exist_ok=True)
    out = os.path.join(here, "logs", f"read_test_{stamp}.csv")
    print(f"\n[recording] {args.seconds:.0f} s -> {out}")
    print("  Move one joint at a time in freedrive now (Ctrl+C to stop early).")

    q0 = list(q)
    max_move = [0.0] * 6  # largest change of each joint (rad, signed)
    period = 1.0 / args.hz
    n = 0
    t0 = time.time()
    last_print = 0.0
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", *JOINTS, "x", "y", "z", "rx", "ry", "rz",
                    "fx", "fy", "fz", "tx", "ty", "tz", "robot_mode", "safety_mode"])
        try:
            while time.time() - t0 < args.seconds:
                tick = time.time()
                q = r.getActualQ()
                w.writerow([r.getTimestamp(), *q, *r.getActualTCPPose(),
                            *r.getActualTCPForce(), r.getRobotMode(), r.getSafetyMode()])
                n += 1
                if tick - last_print > 0.5:
                    d = [qi - q0i for qi, q0i in zip(q, q0)]
                    for i in range(6):
                        if abs(d[i]) > abs(max_move[i]):
                            max_move[i] = d[i]
                    k = max(range(6), key=lambda i: abs(d[i]))
                    msg = (f"{JOINTS[k]} moved {math.degrees(d[k]):+6.1f} deg"
                           if abs(d[k]) > math.radians(2) else "(no joint moved yet)")
                    # live line: screen only (not saved to the .txt)
                    sys.stdout.screen.write(f"\r  {tick - t0:5.1f}s  {msg}          ")
                    sys.stdout.screen.flush()
                    last_print = tick
                time.sleep(max(0.0, period - (time.time() - tick)))
        except KeyboardInterrupt:
            pass
    dt = time.time() - t0
    print("\n\nLargest change of each joint during recording (check order and sign):")
    for name, m in zip(JOINTS, max_move):
        print(f"  {name:15s} {math.degrees(m):+7.1f} deg")
    print(f"\n[done] {n} rows / {dt:.1f} s = about {n / dt:.0f} Hz -> {out}")
    print(f"Report saved: {report}")
    print("Copy this .txt and the logs/ folder to a USB stick and take them home.")


if __name__ == "__main__":
    main()
