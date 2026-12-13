#!/usr/bin/env python3
"""Thorough PLANNING-ONLY check of pick_cube.py (nothing is executed, needs MoveIt on MOCK hardware).

For a cube layout it plans exactly what pick_cube.py would do for every cube
(pre -> down -> up -> down (put back) -> up, chained: each plan starts where the last ended)
and checks every trajectory point with MoveIt forward kinematics (/compute_fk):

  C1 fingertips never below table + 8 mm      (tool0 z - 0.168 - 0.012)
  C2 at the grasp: tool0 within 2 mm of the target and pointing down within 2 deg
  C3 down/up lines are vertical: xy drift < 3 mm, and the tool stays pointing down (< 3 deg)
  C4 no joint flips on the lines: each joint turns < 30 deg
  C5 speeds: joint speed <= scaling x UR5e limit (+5 %), tool speed on the lines < 0.10 m/s
  C6 the joint move to the pre-grasp keeps the fingertips >= 5 cm above the table, except
     within 3 cm (xy) of the target cube
  C7 the gripper (fingertip box at cube height) stays >= 8 mm (xy) from every other cube
     (MoveIt already refuses collisions; this re-checks it independently)

Usage:  python3 check_pick.py                       # the detected layout (cubes_latest_red.json)
        python3 check_pick.py --random 30 --seed 1  # + 30 random layouts of 4-5 cubes
"""
import argparse
import json
import math
import os
import random

import numpy as np
import rclpy
from geometry_msgs.msg import Pose
from moveit_msgs.srv import GetPositionFK

from pick_cube import Picker, choose_pre
from pick_cube_dryrun import CUBE, FINGER, GRIPPER_W, JOINTS, START, TABLE_Z, TIP_H, TIP_W, down_pose

UR5E_VMAX = [math.pi] * 6        # rad/s, all joints (UR5e: 180 deg/s)


class Checker(Picker):
    def __init__(self):
        super().__init__("mock")
        self.fk_cli = self.create_client(GetPositionFK, "/compute_fk")
        self.fk_cli.wait_for_service(timeout_sec=30)
        self.sim_q = list(START)

    def current(self):                  # planning-only: the "robot" is wherever the last plan ended
        return list(self.sim_q)

    def fk(self, q):
        req = GetPositionFK.Request()
        req.header.frame_id = "base_link"
        req.fk_link_names = ["tool0"]
        req.robot_state = self.state(q)
        r = self.call(self.fk_cli, req)
        p = r.pose_stamped[0].pose
        x, y, z, w = p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w
        # tool z axis in base = third column of the rotation matrix
        zax = np.array([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)])
        return np.array([p.position.x, p.position.y, p.position.z]), zax


def tilt_deg(zax):
    return math.degrees(math.acos(max(-1.0, min(1.0, -zax[2]))))   # 0 = pointing straight down


def check_traj(c, t, kind, scale, tgt, others, errs, stats, every=1):
    pts = t.joint_trajectory.points
    q = np.array([p.positions for p in pts])
    tt = np.array([p.time_from_start.sec + p.time_from_start.nanosec * 1e-9 for p in pts])
    idx = list(range(0, len(pts), every)) + [len(pts) - 1]
    xyz, tilts = [], []
    for i in idx:
        p, zax = c.fk(q[i])
        xyz.append(p)
        tilts.append(tilt_deg(zax))
    xyz = np.array(xyz)
    tip = xyz[:, 2] - FINGER - TABLE_Z
    stats["min_tip_mm"] = min(stats.get("min_tip_mm", 1e9), 1000 * tip.min())
    if tip.min() < 0.008 - 1e-4:                                                      # C1
        errs.append(f"C1 {kind}: fingertips {1000 * tip.min():.1f} mm above table")
    # C5 joint speed
    dt = np.diff(tt)
    dt[dt <= 0] = 1e-6
    v = np.abs(np.diff(q, axis=0)) / dt[:, None]
    ratio = (v / np.array(UR5E_VMAX)).max() if len(v) else 0
    stats["max_speed_ratio"] = max(stats.get("max_speed_ratio", 0), ratio)
    if ratio > scale * 1.05:
        errs.append(f"C5 {kind}: joint speed {100 * ratio:.1f}% of limit > {100 * scale:.0f}%")
    if kind.startswith("line"):
        drift = np.linalg.norm(xyz[:, :2] - xyz[0, :2], axis=1).max()
        stats["max_drift_mm"] = max(stats.get("max_drift_mm", 0), 1000 * drift)
        if drift > 0.003:                                                             # C3
            errs.append(f"C3 {kind}: xy drift {1000 * drift:.1f} mm")
        if max(tilts) > 3:
            errs.append(f"C3 {kind}: tool tilted {max(tilts):.1f} deg")
        travel = np.degrees(np.abs(q[-1] - q[0])).max()
        stats["max_line_joint_deg"] = max(stats.get("max_line_joint_deg", 0), travel)
        if travel > 30:                                                               # C4
            errs.append(f"C4 {kind}: a joint turns {travel:.0f} deg")
        seg = np.linalg.norm(np.diff(xyz, axis=0), axis=1)
        dts = np.diff(tt[idx])
        dts[dts <= 0] = 1e-6
        vt = (seg / dts).max() if len(seg) else 0
        stats["max_tool_speed"] = max(stats.get("max_tool_speed", 0), vt)
        if vt > 0.10:
            errs.append(f"C5 {kind}: tool speed {vt:.3f} m/s")
    else:                                                                             # C6
        far = np.linalg.norm(xyz[:, :2] - np.array(tgt[:2]), axis=1) > 0.03
        if far.any() and tip[far].min() < 0.05:
            errs.append(f"C6 joint move: fingertips {1000 * tip[far].min():.0f} mm above table away from the target")
    for o in others:                                                                  # C7
        # fingertip part (TIP_W) is at cube height when tip < CUBE; the body (GRIPPER_W) when tip + TIP_H < CUBE
        cheb = np.maximum(np.abs(xyz[:, 0] - o[0]), np.abs(xyz[:, 1] - o[1]))
        low = tip < CUBE + 0.01
        d = np.where(tip + TIP_H < CUBE + 0.01, cheb - GRIPPER_W / 2, cheb - TIP_W / 2) - CUBE / 2
        if low.any():
            stats["min_neighbour_mm"] = min(stats.get("min_neighbour_mm", 1e9), 1000 * d[low].min())
        if (low & (d < 0.008)).any():
            errs.append(f"C7 {kind}: gripper box {1000 * d[low].min():.0f} mm from cube at ({o[0]:+.3f},{o[1]:+.3f})")
    return q[-1].tolist()


def run_layout(c, cubes, pre=0.15, above=0.010):
    z_grasp = TABLE_Z + above + FINGER
    c.cubes = cubes
    c.sim_q = list(START)
    out = []
    stats = {}
    for k, cube in enumerate(cubes):
        x, y = cube["x"], cube["y"]
        errs = []
        c.set_cubes(cubes, skip=k)
        yaw, q_pre = choose_pre(c, x, y, z_grasp, pre)
        if q_pre is None:
            out.append((k, "unreachable", []))
            continue
        others = [(o["x"], o["y"]) for i, o in enumerate(cubes) if i != k]
        up, low = down_pose(x, y, z_grasp + pre, yaw), down_pose(x, y, z_grasp, yaw)
        t = c.plan_to(c.sim_q, q_pre, 0.10)
        if t is None:
            out.append((k, "FAIL: plan to pre", []))
            break
        c.sim_q = check_traj(c, t, "joint move", 0.10, (x, y), others, errs, stats, every=4)
        for name, target in (("line down", low), ("line up", up), ("line down (put back)", low), ("line up", up)):
            t = c.line_to(c.sim_q, target, 0.05)
            if t is None:
                errs.append(f"FAIL: {name} not plannable")
                break
            c.sim_q = check_traj(c, t, name, 0.05, (x, y), others, errs, stats)
            if "down" in name:                                                        # C2
                p, zax = c.fk(c.sim_q)
                e = np.linalg.norm(p - np.array([x, y, z_grasp]))
                if e > 0.002 or tilt_deg(zax) > 2:
                    errs.append(f"C2 {name}: grasp pose off by {1000 * e:.1f} mm / {tilt_deg(zax):.1f} deg")
        out.append((k, "OK" if not errs else "PROBLEM", errs))
        if errs and any(e.startswith("FAIL") for e in errs):
            break
    return out, stats


def random_layout(rng, n):
    for _ in range(1000):
        cs = [{"x": rng.uniform(-0.25, 0.25), "y": rng.uniform(-0.79, -0.60)} for _ in range(n)]
        if all(math.dist((a["x"], a["y"]), (b["x"], b["y"])) > 0.10 for i, a in enumerate(cs) for b in cs[i + 1:]):
            return cs
    raise RuntimeError("no layout")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cubes", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cubes_latest_red.json"))
    ap.add_argument("--random", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rclpy.init()
    c = Checker()
    if not c.is_mock():
        raise SystemExit("REFUSED: real driver running")
    print("scene:", "OK" if c.setup_scene() else "FAILED")
    layouts = [("detected", json.load(open(a.cubes))["cubes"])]
    rng = random.Random(a.seed)
    layouts += [(f"random {i}", random_layout(rng, rng.choice([4, 5]))) for i in range(a.random)]
    total = {"OK": 0, "PROBLEM": 0, "unreachable": 0, "FAIL": 0}
    allstats = {}
    for name, cubes in layouts:
        res, st = run_layout(c, cubes)
        for k_, v in st.items():
            allstats[k_] = (min if k_.startswith("min") else max)(allstats.get(k_, v), v)
        print(f"\n[{name}] " + "  ".join(f"cube{k}({cubes[k]['x']:+.2f},{cubes[k]['y']:+.2f}) {s}" for k, s, _ in res))
        for k, s, errs in res:
            total["FAIL" if s.startswith("FAIL") else s] = total.get("FAIL" if s.startswith("FAIL") else s, 0) + 1
            for e in errs:
                print(f"    cube{k}: {e}")
    print("\nTOTAL", total)
    print("worst values:", {k: round(v, 3) for k, v in allstats.items()})
    rclpy.shutdown()


if __name__ == "__main__":
    main()
