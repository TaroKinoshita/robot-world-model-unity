#!/usr/bin/env python3
"""ONE command: pick every detected red cube and put it back, without questions. Real robot only.

For each cube in the cubes file (from red_cube_detector.py):
  open -> 15 cm above -> straight down -> close -> straight up (lift) -> straight down (put back)
  -> open -> straight up -> next cube.
  * out of reach / no safe grasp  -> logged as 'unreachable', next cube
  * the gripper closed on nothing -> logged as 'missed', opens, goes up, next cube
  * any planning / execution / gripper error -> logged, the whole run STOPS (arm stays where it is)

Gripper: through the Robotiq URCap socket on the robot (port 63352), the same gripper the
pendant's UR+ panel controls. Speeds: 10 % to the pre-grasp, 5 % for the straight lines
(MoveIt scaling) x the pendant slider. Keep a hand on the e-stop.

Every step is written with a time stamp to logs/pick_auto_<time>.log (and the screen), so a
failure shows exactly where it stopped.

Needs: External Control playing on the pendant, ur_control.launch.py (real), ur_moveit.launch.py.
    python3 pick_all_auto.py --cubes cubes_pick_all.json
"""
import argparse
import json
import os
import socket
import time

import rclpy

from pick_cube import Picker, choose_pre, dur
from pick_cube_dryrun import FINGER, TABLE_Z, down_pose

HERE = os.path.dirname(os.path.abspath(__file__))
ROBOT_IP = "192.168.1.118"


class Log:
    def __init__(self):
        os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
        self.path = os.path.join(HERE, "logs", time.strftime("pick_auto_%Y%m%d_%H%M%S.log"))
        self.f = open(self.path, "w", encoding="utf-8")

    def __call__(self, msg):
        line = time.strftime("%H:%M:%S ") + msg
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()


STATE = os.path.join(HERE, "logs", "pick_auto_state.json")


def save_state(**kw):
    """last step that STARTED / FINISHED; read it after a crash or freeze to know where the arm and cube are."""
    kw["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(STATE + ".tmp", "w") as f:
        json.dump(kw, f, indent=1)
    os.replace(STATE + ".tmp", STATE)


class Gripper:
    """Robotiq URCap socket: SET/GET POS (0 open .. 255 closed), SPE, FOR, OBJ."""

    def __init__(self, log, speed=128, force=200):
        self.log = log
        self.s = socket.create_connection((ROBOT_IP, 63352), timeout=3)
        if self.get("ACT") != 1:
            raise RuntimeError("gripper not activated: pendant -> UR+ -> Gripper (Scan / Activate)")
        self.set("SPE", speed)
        self.set("FOR", force)
        self.set("GTO", 1)

    def _cmd(self, c):
        self.s.sendall((c + "\n").encode())
        return self.s.recv(64).decode().strip()

    def get(self, var):
        r = self._cmd("GET " + var)          # e.g. "POS 3"
        return int(r.split()[1])

    def set(self, var, val):
        r = self._cmd(f"SET {var} {val}")
        if r != "ack":
            raise RuntimeError(f"gripper SET {var} {val}: answer {r!r}")

    def move(self, pos, timeout=5.0):
        """go to pos; returns (final position, OBJ) with OBJ 1/2 = stopped on an object, 3 = reached pos."""
        self.set("POS", pos)
        time.sleep(0.2)
        t0 = time.time()
        while time.time() - t0 < timeout:
            obj = self.get("OBJ")
            if obj != 0:
                return self.get("POS"), obj
            time.sleep(0.05)
        raise RuntimeError("gripper did not finish moving in time")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cubes", default=os.path.join(HERE, "cubes_latest_red.json"),
                    help="default: the live file red_cube_detector.py keeps writing (frozen at the start)")
    ap.add_argument("--grasp-above-table", type=float, default=0.025)   # see pick_cube.py
    ap.add_argument("--pre", type=float, default=0.15)
    ap.add_argument("--start-cube", type=int, default=0,
                    help="resume: skip the cubes before this index (see logs/pick_auto_state.json)")
    ap.add_argument("--missed-pos", type=int, default=225,
                    help="gripper position above this after CLOSE = closed on nothing (a 27 mm cube stops ~150)")
    a = ap.parse_args()

    log = Log()
    d = json.load(open(a.cubes))
    cubes = d["cubes"]
    age = time.time() - os.path.getmtime(a.cubes)
    log(f"cubes file written {age:.0f} s ago (detection time {d.get('time')})")
    if age > 120:
        log("WARNING: old detection; is red_cube_detector.py running?")
    with open(log.path.replace(".log", "_cubes.json"), "w") as f:
        json.dump(d, f, indent=1)
    z_grasp = TABLE_Z + a.grasp_above_table + FINGER
    log(f"start: {len(cubes)} cubes from {a.cubes}; fingertips {1000 * a.grasp_above_table:.0f} mm above table (planned)")
    for k, c in enumerate(cubes):
        log(f"  cube {k}: x {c['x']:+.3f}  y {c['y']:+.3f}  (distance from base {100 * (c['x'] ** 2 + c['y'] ** 2) ** 0.5:.0f} cm)")

    rclpy.init()
    n = Picker("real", "auto")
    if n.is_mock():
        log("REFUSED: mock driver running")
        return
    n.cubes = cubes
    n.setup_scene()
    grip = Gripper(log)
    log(f"gripper connected: position {grip.get('POS')}, speed {grip.get('SPE')}, force {grip.get('FOR')}")

    def arm(k, step, traj, what):
        if traj is None:
            raise RuntimeError(f"cube {k}: PLANNING FAILED at '{step}'")
        log(f"cube {k}: {step:8s} {what} ({dur(traj):.1f} s planned) ...")
        save_state(cube=k, step=step, status="moving", holding=holding[0], cubes_file=a.cubes)
        if not run_with_timeout(traj, 5 * dur(traj) + 15):
            raise RuntimeError(f"cube {k}: EXECUTION FAILED at '{step}' "
                               "(External Control not playing? pendant message?)")
        log(f"cube {k}: {step:8s} done")
        save_state(cube=k, step=step, status="done", holding=holding[0], cubes_file=a.cubes)

    def run_with_timeout(traj, limit):
        """like Picker.run, but gives up (and cancels the goal) after `limit` s.
        planned time x5 + 15 s covers the pendant slider at 30 %."""
        from moveit_msgs.action import ExecuteTrajectory
        if not n.exe.wait_for_server(timeout_sec=10):
            raise RuntimeError("/execute_trajectory not available (MoveIt down?)")
        f = n.exe.send_goal_async(ExecuteTrajectory.Goal(trajectory=traj))
        rclpy.spin_until_future_complete(n, f, timeout_sec=10)
        h = f.result()
        if h is None or not h.accepted:
            return False
        rf = h.get_result_async()
        rclpy.spin_until_future_complete(n, rf, timeout_sec=limit)
        if not rf.done():
            h.cancel_goal_async()
            raise RuntimeError(f"motion did not finish within {limit:.0f} s -> cancelled (robot or connection frozen?)")
        return rf.result().result.error_code.val == 1

    holding = [False]

    def hand(k, step, pos):
        save_state(cube=k, step=step, status="gripper moving", holding=holding[0], cubes_file=a.cubes)
        p, obj = grip.move(pos)
        log(f"cube {k}: {step:8s} gripper -> {pos}: stopped at {p} (OBJ {obj})")
        return p

    results = {}
    try:
        for k, c in enumerate(cubes):
            if k < a.start_cube:
                log(f"cube {k}: skipped (--start-cube {a.start_cube})")
                continue
            x, y = c["x"], c["y"]
            n.set_cubes(cubes, skip=k)
            yaw, q_pre = choose_pre(n, x, y, z_grasp, a.pre)
            if q_pre is None:
                log(f"cube {k}: UNREACHABLE (no safe top-down grasp) -> skipped")
                results[k] = "unreachable"
                continue
            up = down_pose(x, y, z_grasp + a.pre, yaw)
            low = down_pose(x, y, z_grasp, yaw)
            hand(k, "open", 0)
            arm(k, "pre", n.plan_to(n.current(), q_pre, 0.10), "to 15 cm above the cube (joint move, 10 %)")
            arm(k, "down", n.line_to(n.current(), low, 0.05), "straight down (5 %)")
            p = hand(k, "close", 255)
            holding[0] = p <= a.missed_pos
            if p > a.missed_pos:
                log(f"cube {k}: MISSED (gripper closed to {p}, nothing between the fingers) -> open, up, next cube")
                hand(k, "release", 0)
                arm(k, "up", n.line_to(n.current(), up, 0.05), "straight up (5 %)")
                results[k] = "missed"
                continue
            arm(k, "lift", n.line_to(n.current(), up, 0.05), "straight up with the cube (5 %)")
            p2 = grip.get("POS")
            log(f"cube {k}: after lift gripper at {p2} (was {p}){'  <- closed further: cube DROPPED?' if p2 > p + 10 else ''}")
            arm(k, "place", n.line_to(n.current(), low, 0.05), "straight down, put the cube back (5 %)")
            hand(k, "release", 0)
            holding[0] = False
            arm(k, "up", n.line_to(n.current(), up, 0.05), "straight up without the cube (5 %)")
            results[k] = "done (picked, lifted, put back)" if p2 <= p + 10 else "dropped during lift?"
    except Exception as e:
        log(f"STOPPED: {e}")
        results["stopped"] = str(e)
        log("the arm stays where it is. state: logs/pick_auto_state.json"
            + ("  !! the gripper is HOLDING a cube: recover with recover_pick.ps1" if holding[0] else ""))
    finally:
        if "stopped" not in results:
            save_state(cube=None, step="finished", status="done", holding=False, cubes_file=a.cubes)
        log("summary: " + " | ".join(f"cube {k}: {r}" for k, r in results.items()))
        log(f"log file: {log.path}")
        rclpy.shutdown()


if __name__ == "__main__":
    main()
