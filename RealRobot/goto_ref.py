#!/usr/bin/env python3
"""Bring the CLOSED fingertips ~15 cm above a template reference point (lab 12-14).
Fingers close first (socket), then the arm moves at 10 % after you type y. Then lower it by
freedrive and mark the table right under the tips.
    python3 goto_ref.py 1      (point 1 = (-0.200,-0.600), point 2 = (0.000,-0.700))"""
import sys
import rclpy
from pick_cube import Picker, choose_pre, dur
from pick_cube_dryrun import FINGER, TABLE_Z
from pick_all_auto import Gripper

REFS = {1: (-0.200, -0.600), 2: (0.000, -0.700)}
k = int(sys.argv[1]); x, y = REFS[k]
rclpy.init()
n = Picker("real", "step")
g = Gripper(print)
print("fingers: closing (pointer)"); print("  stopped at", g.move(255))
z = TABLE_Z + 0.025 + FINGER   # tool0 height, as in pick_all_auto
yaw, q = choose_pre(n, x, y, z, 0.15)
if q is None:
    raise SystemExit("no safe pose above that point. nothing moved.")
t = n.plan_to(n.current(), q, 0.10)
if t is None or not n.confirm(f"ARM to 15 cm above reference point {k} ({x:+.3f},{y:+.3f}) (joint move, 10 %)"):
    raise SystemExit("stopped. nothing moved.")
print("    done" if n.run(t) else "    EXECUTION FAILED. robot stopped.")
print(f"now: freedrive the tips straight down onto the table and mark point {k}.")
rclpy.shutdown()
