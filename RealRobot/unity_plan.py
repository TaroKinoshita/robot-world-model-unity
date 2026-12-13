"""Unity Task-1 plan  ->  real UR5e joint trajectory (numpy only; no ROS, no robot).

Frames (checked numerically 2026-12-14 on Episodes/_reallab_test, DH FK vs the TCP Unity writes):
  Unity world : left-handed, y up. Robot root at the origin, base_link 0.77 m up, the table in front along +z.
  base_link   : ROS (right-handed, z up). In the lab the work table is in front along -y
                (red cube detector, pick_cube.py).
  p_base_link = (-ux, -uz, uy - 0.77)
Joint angles: Unity writes the UR joint angles directly (metadata joint_sign = 1). Because the lab table is
turned 90 deg from the Unity table, only the base joint changes: q0_real = q0_unity + BASE_TURN.
BASE_TURN is NOT trusted blindly: check_plan() recomputes the TCP with forward kinematics and compares it
with the TCP Unity wrote; the run is refused if they differ by more than 2 mm.

TCP: Unity's TCP is the centre of the finger pads of the gripper in the scene (2F-140: 0.197 m from tool0,
read from the CSV itself, see tcp_offset()). The lab gripper is a 2F-85 (fingertips 0.168 m from tool0), so a
plan made with the 2F-140 would push ~4 cm too high. check_plan() reports the offset it found; run_plan.py
refuses a plan whose TCP offset is not the 2F-85 one unless --allow-gripper-mismatch is given (dry runs only).
"""
import csv
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reach_matched_pairs import fk_frames   # nominal UR5e DH (a few mm from the calibrated robot)

JOINT_COLS = ["shoulder_link", "upper_arm_link", "forearm_link", "wrist_1_link", "wrist_2_link", "wrist_3_link"]
BASE_H = 0.77
BASE_TURN = -math.pi / 2         # verified 2026-12-14: -90 deg gives < 1 mm TCP error, +90 deg gives 1.3 m
# 2F-85 with the knuckle at PUSH_RAD (pad gap 63 mm, like the 2F-140 in the training data).
# From robotiq_description (Assets/robotiq_2f85, 2026-12-14); open, the fingertip is 0.168 (measured 12/8 = model).
PUSH_RAD = 0.23                   # gripper command for the push [rad, 0 = open, 0.8 = closed]
TCP_2F85 = 0.147                  # tool0 -> pad centre at PUSH_RAD
TIP_2F85 = 0.176                  # tool0 -> fingertip at PUSH_RAD (closing moves the tips 7 mm further out)
TIP_CLOSED = 0.1815               # tool0 -> fingertips fully closed (0.8 rad): the two tips meet on the axis = a pointer


def unity_to_base_link(p):
    p = np.asarray(p, float)
    return np.stack([-p[..., 0], -p[..., 2], p[..., 1] - BASE_H], axis=-1)


def dh_to_base_link(p):
    """UR DH 'base' frame -> base_link (base_link is turned 180 deg about z)."""
    p = np.asarray(p, float)
    return np.stack([-p[..., 0], -p[..., 1], p[..., 2]], axis=-1)


def load(cand_dir):
    rows = list(csv.DictReader(open(os.path.join(cand_dir, "planned_trajectory.csv"))))
    t = np.array([float(r["t"]) for r in rows])
    q = np.array([[float(r[c]) for c in JOINT_COLS] for r in rows])
    tcp = np.array([[float(r[k]) for k in ("tcp_x", "tcp_y", "tcp_z")] for r in rows])
    phase = [r["phase"] for r in rows]
    ep = json.load(open(os.path.join(cand_dir, "episode.json"), encoding="utf-8"))
    return {"t": t, "q_unity": q, "tcp_unity": tcp, "phase": phase, "episode": ep, "dir": cand_dir}


def real_q(q_unity, turn=BASE_TURN):
    q = np.array(q_unity, float).copy()
    q[:, 0] += turn
    return q


def fk_tool(q):
    """tool0 position and z axis in base_link for each row of q."""
    pos, ax = [], []
    for row in q:
        T = fk_frames(row)[-1]
        pos.append(dh_to_base_link(T[:3, 3]))
        ax.append(dh_to_base_link(T[:3, 2]))
    return np.array(pos), np.array(ax)


def tcp_offset(plan):
    """distance tool0 -> Unity TCP along the tool axis, from the plan itself (same for all rows)."""
    pos, ax = fk_tool(real_q(plan["q_unity"]))
    want = unity_to_base_link(plan["tcp_unity"])
    return float(np.median(np.einsum("ij,ij->i", want - pos, ax)))


def check_plan(plan, turn=BASE_TURN):
    """FK of the converted joints vs Unity's TCP. Returns (max error m, tcp offset m)."""
    off = tcp_offset(plan)
    pos, ax = fk_tool(real_q(plan["q_unity"], turn))
    err = np.linalg.norm(pos + off * ax - unity_to_base_link(plan["tcp_unity"]), axis=1)
    return float(err.max()), off


def scene_objects(scene_dir):
    """target / secondary / goal of a Unity scene, in base_link (x, y on the table; z of the centre)."""
    gen = json.load(open(os.path.join(scene_dir, "scene_generation.json"), encoding="utf-8"))
    return gen


if __name__ == "__main__":
    d = sys.argv[1]
    p = load(d)
    for turn in (math.pi / 2, -math.pi / 2):
        e, off = check_plan(p, turn)
        print(f"base turn {math.degrees(turn):+.0f} deg: max TCP error {1000 * e:.2f} mm, tcp offset {off:.3f} m")


# --- 2F-85 collision meshes posed at a knuckle angle, in the tool0 frame (for MoveIt) ---------------
GRIPPER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "robotiq_2f85")


def _stl(path):
    import struct
    b = open(path, "rb").read()
    if b[:5] == b"solid" and b"facet" in b[:300]:
        v = [list(map(float, l.split()[1:])) for l in b.decode().splitlines() if l.strip().startswith("vertex")]
        return np.array(v)
    n = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return a["v"].reshape(-1, 3).astype(float)


def gripper_meshes(knuckle=None):
    """[(link, vertices (3k x 3), triangles (k x 3))] of the 2F-85 collision meshes in tool0, with all
    finger joints set from the knuckle angle by the URDF mimic factors (default: PUSH_RAD).
    The adapter frame is tool0 (mounted as in Unity: RealLabTask1.unity)."""
    import xml.etree.ElementTree as ET
    q = PUSH_RAD if knuckle is None else knuckle
    r = ET.parse(os.path.join(GRIPPER_DIR, "robotiq_2f85.urdf")).getroot()
    joints = {j.find("child").get("link"): j for j in r.findall("joint")}

    def rot(axis, a):
        k = np.array(axis, float) / np.linalg.norm(axis)
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K

    def pose(link):
        if link not in joints:
            return np.eye(3), np.zeros(3)
        j = joints[link]
        R0, p0 = pose(j.find("parent").get("link"))
        o = j.find("origin")
        p = p0 + R0 @ np.array([float(v) for v in o.get("xyz").split()])
        R = R0
        if j.get("type") == "revolute":
            m = j.find("mimic")
            a = q * (float(m.get("multiplier", 1)) if m is not None else 1.0)
            R = R0 @ rot([float(v) for v in j.find("axis").get("xyz").split()], a)
        return R, p

    out = []
    for l in r.findall("link"):
        c = l.find("collision")
        if c is None:
            continue
        fn = c.find("geometry/mesh").get("filename").replace("package://", "")
        v = _stl(os.path.join(GRIPPER_DIR, fn))
        R, p = pose(l.get("name"))
        out.append((l.get("name"), v @ R.T + p, np.arange(len(v)).reshape(-1, 3)))
    return out
