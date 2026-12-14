#!/usr/bin/env python3
"""After a freeze / crash of pick_all_auto.py: read logs/pick_auto_state.json and make it safe.

  * gripper holding a cube -> straight down to the grasp height over that cube, open, straight up
  * not holding            -> open the gripper, straight up to 15 cm above the last cube
Every arm move asks y + Enter first (this is a recovery, not routine).

    python3 recover_pick.py
"""
import json
import math
import os
import time

import rclpy

from pick_all_auto import HERE, STATE, Gripper, Log
from pick_cube import Picker, dur
from pick_cube_dryrun import FINGER, TABLE_Z, down_pose

GRASP_ABOVE_TABLE, PRE = 0.025, 0.15


def main():
    st = json.load(open(STATE))
    print("last state:", json.dumps(st, indent=1))
    if st.get("cube") is None:
        print("the last run finished normally: nothing to recover")
        return
    cubes = json.load(open(st["cubes_file"]))["cubes"]
    x, y = cubes[st["cube"]]["x"], cubes[st["cube"]]["y"]
    z_grasp = TABLE_Z + GRASP_ABOVE_TABLE + FINGER
    log = Log()
    log(f"RECOVERY for cube {st['cube']} ({x:+.3f},{y:+.3f}), last step {st['step']} {st['status']}, "
        f"holding={st['holding']}")

    rclpy.init()
    n = Picker("real", "step")
    if n.is_mock():
        raise SystemExit("mock driver running")
    n.cubes = cubes
    n.setup_scene()
    n.set_cubes(cubes, skip=st["cube"])
    grip = Gripper(log)

    def line(z, text):
        q0 = n.current()
        best = None
        for yd in (0, 90, -90, 180):
            t = n.line_to(q0, down_pose(x, y, z, math.radians(yd)), 0.05)
            if t is not None:
                cost = sum(abs(e - s) for e, s in zip(t.joint_trajectory.points[-1].positions, q0))
                if best is None or cost < best[0]:
                    best = (cost, t)
        if best is None:
            raise SystemExit(f"no straight line for '{text}': move the arm by hand (freedrive) instead")
        t = best[1]
        if not n.confirm(f"{text}  ({dur(t):.1f} s)"):
            raise SystemExit("stopped by operator")
        if not n.run(t):
            raise SystemExit("EXECUTION FAILED (External Control playing?)")
        log(f"{text}: done")

    if st["holding"]:
        line(z_grasp, "ARM straight DOWN to the table with the cube (5 %)")
    p, obj = grip.move(0)
    log(f"gripper opened (position {p})")
    time.sleep(0.5)
    line(z_grasp + PRE, "ARM straight UP to 15 cm above the cube (5 %)")
    log(f"recovered. resume with:  run_pick_all.ps1 -StartCube {st['cube'] + 1}"
        f"   (or -StartCube {st['cube']} to redo this cube)")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
