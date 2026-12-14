#!/usr/bin/env python3
"""Only the FINGERS move: set the gripper to a position and print it, to find the push opening
(pads 63 mm apart, as in Unity). Measure the gap between the pads with a ruler.
    python3 gripper_push_test.py 60
"""
import sys
from pick_all_auto import Gripper
g = Gripper(print)
pos, obj = g.move(int(sys.argv[1]))
print(f"gripper at {pos} (asked {sys.argv[1]}). Measure the pad gap: target 63 mm.")
