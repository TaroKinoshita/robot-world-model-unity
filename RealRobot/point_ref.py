#!/usr/bin/env python3
"""Put the CLOSED fingertips exactly on a template reference point, by program (no freedrive).
Straight lines at 5 %, y before each:  up to 30 mm -> over the point -> down to --height mm.
    python3 point_ref.py 1            (point 1 = (-0.200,-0.600), point 2 = (0.000,-0.700))"""
import argparse, math, time
import numpy as np, rclpy
from tf2_ros import Buffer, TransformListener
from scipy.spatial.transform import Rotation as R
from pick_cube import Picker, choose_pre, dur
from pick_cube_dryrun import TABLE_Z, down_pose
import unity_plan as U

REFS = {1: (-0.200, -0.600), 2: (0.000, -0.700), "park": (0.000, -0.400)}   # park: clear of every lab cylinder (>= 21 cm)
ap = argparse.ArgumentParser()
ap.add_argument("point", help="1 or 2 (reference points), or with --layout: c0..c3 cube corners, y0..y3 cylinder edge, goal")
ap.add_argument("--layout", help="01..08: lab template, to point at its cube corners c0..c3 or the goal")
ap.add_argument("--yes", action="store_true", help="no y prompts (operator at the e-stop)")
ap.add_argument("--height", type=float, default=5.0, help="final fingertip height above the table [mm]")
a = ap.parse_args()
if a.layout:
    import json, os
    L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Docs", "real_robot",
                                    "lab_templates_20261214", f"layout_{a.layout}.json")))
    if a.point == "goal":
        x, y = L["goal_center"]
    elif a.point.startswith("y"):        # cylinder edge: 4 points on the Ø96 mm circle (0/90/180/270 deg)
        k = int(a.point[1]); cx, cy = L["cylinder_center"]
        x, y = cx + 0.048 * math.cos(k * math.pi / 2), cy + 0.048 * math.sin(k * math.pi / 2)
    else:
        x, y = L["cube_corners"][int(a.point[1])]
else:
    x, y = REFS[a.point] if a.point == "park" else REFS[int(a.point)]
rclpy.init()
n = Picker("real", "cube" if a.yes else "step")
buf = Buffer(); TransformListener(buf, n)
# the lab box/cylinder obstacles from a previous run_plan.py are not on the table while marking: remove them
from moveit_msgs.msg import CollisionObject, PlanningScene
from moveit_msgs.srv import ApplyPlanningScene
_rm = []
for _id in ("lab_cylinder", "lab_box"):
    _o = CollisionObject(); _o.header.frame_id, _o.id, _o.operation = "base_link", _id, CollisionObject.REMOVE
    _rm.append(_o)
n.call(n.scene, ApplyPlanningScene.Request(scene=PlanningScene(is_diff=True, world=__import__("moveit_msgs.msg", fromlist=["PlanningSceneWorld"]).PlanningSceneWorld(collision_objects=_rm))))

def tip():
    t0 = time.time()
    while time.time() - t0 < 2:
        rclpy.spin_once(n, timeout_sec=0.05)
    # the transform can be missing for a moment right after start (seen in the URSim rehearsal): wait up to 8 s
    while not buf.can_transform("base_link", "tool0", rclpy.time.Time()):
        if time.time() - t0 > 10:
            raise SystemExit("no arm position (tf base_link->tool0) for 8 s. nothing moved. Driver running?")
        rclpy.spin_once(n, timeout_sec=0.1)
    tr = buf.lookup_transform("base_link", "tool0", rclpy.time.Time()).transform
    q = tr.rotation; rot = R.from_quat([q.x, q.y, q.z, q.w])
    ax = rot.apply([0, 0, 1]); xa = rot.apply([1, 0, 0])
    p = np.array([tr.translation.x, tr.translation.y, tr.translation.z]) + U.TIP_CLOSED * ax
    return p, math.atan2(xa[1], xa[0])

def report(label):
    p, _ = tip()
    print(f"  {label}: tip ({p[0]:+.4f},{p[1]:+.4f})  off x {1000*(p[0]-x):+.1f} mm  y {1000*(p[1]-y):+.1f} mm  "
          f"height {1000*(p[2]-TABLE_Z):.1f} mm")

report("now")
p, yaw = tip()
if math.hypot(p[0] - x, p[1] - y) > 0.10 or p[2] - TABLE_Z > 0.25:
    # far away (e.g. arm at home): one joint move to above the point first (10 %), like the pick.
    # never lower than now or than --height (12-16: park went down to 30 mm before going up to 300 mm)
    pre_mm = max(30.0, 1000 * (p[2] - TABLE_Z), a.height)
    _, q = choose_pre(n, x, y, TABLE_Z + a.height / 1000 + U.TIP_CLOSED, (pre_mm - a.height) / 1000)
    t = None if q is None else n.plan_to(n.current(), q, 0.10)
    if t is None:
        raise SystemExit("cannot plan a joint move above the point. robot stopped.")
    if not n.confirm(f"ARM to {pre_mm:.0f} mm above the point (joint move, 10 %, {dur(t):.1f} s)"):
        raise SystemExit("stopped by operator. robot stopped.")
    if not n.run(t):
        raise SystemExit("EXECUTION FAILED. robot stopped (pendant program still playing?)")
    report("after")
    p, yaw = tip()
tool_z = lambda h_mm: TABLE_Z + h_mm / 1000 + U.TIP_CLOSED
# travel height: never lower than now (no move goes DOWN next to a box before going sideways)
h = max(30.0, 1000 * (p[2] - TABLE_Z), a.height)
steps = [(f"UP to {h:.0f} mm above the table (straight, 5 %)", down_pose(p[0], p[1], tool_z(h), yaw)),
         (f"OVER reference point {a.point} ({x:+.3f},{y:+.3f}), {h:.0f} mm up (straight, 5 %)", down_pose(x, y, tool_z(h), yaw)),
         (f"DOWN to {a.height:.0f} mm above the table (straight, 5 %)", down_pose(x, y, tool_z(a.height), yaw))]
for text, pose in steps:
    t = n.line_to(n.current(), pose, 0.05)
    if t is None and text.startswith("OVER"):
        # straight sideways line not solvable (wrist limit on the way): joint move to the same spot,
        # h mm above the point. The table is empty while marking; MoveIt checks the table.
        _, q = choose_pre(n, x, y, tool_z(a.height), (h - a.height) / 1000)
        t = None if q is None else n.plan_to(n.current(), q, 0.10)
        text = f"OVER reference point {a.point} ({x:+.3f},{y:+.3f}), {h:.0f} mm up (joint move, 10 %)"
    if t is None:
        raise SystemExit(f"cannot plan: {text}. robot stopped.")
    if not n.confirm(f"{text}, {dur(t):.1f} s"):
        raise SystemExit("stopped by operator. robot stopped.")
    if not n.run(t):
        raise SystemExit("EXECUTION FAILED. robot stopped (pendant program still playing?)")
    report("after")
print(f"mark the table right under the fingertips: point {a.point}.")
rclpy.shutdown()
