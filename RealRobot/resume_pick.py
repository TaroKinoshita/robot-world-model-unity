#!/usr/bin/env python3
"""Finish a pick that stopped after CLOSE (the cube is held at the grasp height).

lift (straight up) -> place (straight down, back to the same spot) -> [operator opens the gripper
on the pendant] -> up. Every arm move waits for y + Enter. Real robot only (External Control playing).

    python3 resume_pick.py --cubes cubes_pick_now.json --cube 2
"""
import argparse
import json
import math

import rclpy

from pick_cube import Picker
from pick_cube_dryrun import FINGER, TABLE_Z, down_pose


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cubes", required=True)
    ap.add_argument("--cube", type=int, required=True)
    ap.add_argument("--pre", type=float, default=0.15)
    # 0.025: on the real arm the fingertips end ~13 mm lower than planned (lab 2026-12-14); 0.010 pressed them on the table
    ap.add_argument("--grasp-above-table", type=float, default=0.025)
    ap.add_argument("--start", choices=["lift", "place"], default="lift",
                    help="place: the cube is already lifted, start by putting it back down")
    a = ap.parse_args()
    cubes = json.load(open(a.cubes))["cubes"]
    x, y = cubes[a.cube]["x"], cubes[a.cube]["y"]
    z_grasp = TABLE_Z + a.grasp_above_table + FINGER

    rclpy.init()
    n = Picker("real", "step")
    if n.is_mock():
        raise SystemExit("mock driver running: this script is for the real robot")
    n.cubes = cubes
    n.setup_scene()
    n.set_cubes(cubes, skip=a.cube)

    q0 = n.current()
    z_now = z_grasp if a.start == "lift" else z_grasp + a.pre
    z_go = z_grasp + a.pre if a.start == "lift" else z_grasp
    # which gripper yaw was used: the one whose straight-up line changes the joints least
    best = None
    for yd in (0, 90, -90, 180):
        t = n.line_to(q0, down_pose(x, y, z_go, math.radians(yd)), 0.05)
        if t is None:
            continue
        end = t.joint_trajectory.points[-1].positions
        cost = sum(abs(e - s) for e, s in zip(end, q0))
        if best is None or cost < best[0]:
            best = (cost, yd, t)
    if best is None:
        raise SystemExit("no straight-up line found: nothing moved")
    _, yd, t_first = best
    yaw = math.radians(yd)
    # the straight line from the present pose must be (almost) vertical: refuse a sideways move
    if sum(abs(e - s) for e, s in zip(t_first.joint_trajectory.points[0].positions, q0)) > 0.02:
        raise SystemExit("the arm is not where expected: nothing moved")

    def go(text, traj):
        dur = traj.joint_trajectory.points[-1].time_from_start
        if not n.confirm(f"{text}  ({dur.sec + dur.nanosec * 1e-9:.1f} s)"):
            raise SystemExit("stopped by operator")
        if not n.run(traj):
            raise SystemExit("EXECUTION FAILED")
        print("    done")

    if a.start == "lift":
        go(f"ARM straight UP {100 * a.pre:.0f} cm with the cube (5 %)", t_first)
        q = n.current()
        t_first = n.line_to(q, down_pose(x, y, z_grasp, yaw), 0.05)
    go(f"ARM straight DOWN {100 * a.pre:.0f} cm, put the cube back (5 %)", t_first)
    input("\n>>> now press OPEN on the pendant (UR+ -> Gripper). When the fingers are open, press Enter: ")
    q = n.current()
    go(f"ARM straight UP {100 * a.pre:.0f} cm, without the cube (5 %)",
       n.line_to(q, down_pose(x, y, z_grasp + a.pre, yaw), 0.05))
    print("\nfinished: cube put back, arm up. robot stopped.")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
