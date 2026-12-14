#!/usr/bin/env python3
"""PLANNING ONLY (nothing moves): on a 5 cm grid over the work table, can the fingertips come
straight down from 15 cm onto the table (same test as the pick)? Prints a map and the limits."""
import json, rclpy
from pick_cube import Picker, choose_pre
from pick_cube_dryrun import FINGER, TABLE_Z
rclpy.init()
n = Picker("real", "step")
z = TABLE_Z + 0.025 + FINGER
xs = [round(-0.55 + 0.05 * i, 2) for i in range(23)]
ys = [round(-0.40 - 0.05 * j, 2) for j in range(13)]
ok = {}
for y in ys:
    row = ""
    for x in xs:
        r = (x * x + y * y) ** 0.5
        good = r < 0.95 and choose_pre(n, x, y, z, 0.15)[1] is not None
        ok[(x, y)] = good
        row += "#" if good else "."
    print(f"y {y:+.2f} |{row}|", flush=True)
print("        x " + " ".join(f"{x:+.2f}" for x in xs[::4]) + "  (every 4th column, # = reachable)")
for y in ys:
    g = [x for x in xs if ok[(x, y)]]
    print(f"y {y:+.2f} (dist {abs(y):.2f} m from the base line): x " + (f"{min(g):+.2f} .. {max(g):+.2f}" if g else "none"))
json.dump({f"{x},{y}": v for (x, y), v in ok.items()}, open("logs/reach_map.json", "w"))
rclpy.shutdown()
