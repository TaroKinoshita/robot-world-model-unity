#!/usr/bin/env python3
"""Print where the camera sees the marker, in robot base_link coordinates (Enter = one reading).

Use: lay the marker flat on the work table; its z should equal the table top
(about +0.012 m: fingertip touches gave tool0 z = 0.180, fingertip is 0.168 below tool0).
Needs the camera bridges and: ros2 launch easy_handeye2 publish.launch.py name:=ur5e_d455
Read-only, never moves the robot.
"""
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from tf2_ros import Buffer, TransformListener


def main():
    rclpy.init()
    n = Node("marker_in_base_cli")
    buf = Buffer()
    TransformListener(buf, n)
    for _ in range(60):
        rclpy.spin_once(n, timeout_sec=0.05)
    print("marker flat on the table, preview green -> Enter.  q = quit")
    while input("> ").strip().lower() != "q":
        zs = []
        for _ in range(30):                      # ~1.5 s, average the readings
            rclpy.spin_once(n, timeout_sec=0.05)
            try:
                t = buf.lookup_transform("base_link", "aruco_marker_frame", Time()).transform.translation
                zs.append((t.x, t.y, t.z))
            except Exception:
                pass
        if not zs:
            print("marker not seen")
            continue
        x, y, z = (sum(v[i] for v in zs) / len(zs) for i in range(3))
        print(f"marker in base_link: x {x:+.3f}  y {y:+.3f}  z {z:+.3f} m   "
              f"(table top ~ +0.012 -> diff {100 * (z - 0.012):+.1f} cm)")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
