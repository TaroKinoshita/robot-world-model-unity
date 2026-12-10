#!/usr/bin/env python3
"""Check a saved eye-on-base calibration by hand (freedrive), without moving the robot.

Needs: robot driver, win_aruco_bridge + wsl_tf_bridge, and
    ros2 launch easy_handeye2 publish.launch.py name:=ur5e_d455
Each Enter computes the marker pose in tool0 = (base->tool0)^-1 * (base->camera->marker).
The marker is glued to the gripper, so with a good calibration this is the SAME at every
arm pose. The spread between poses is the calibration (+ marker detection) error.
"""
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from tf2_ros import Buffer, TransformListener


def mat(t):
    q, p = t.transform.rotation, t.transform.translation
    x, y, z, w = q.x, q.y, q.z, q.w
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R, [p.x, p.y, p.z]
    return M


def main():
    rclpy.init()
    n = Node("verify_handeye_cli")
    buf = Buffer()
    TransformListener(buf, n)
    pts = []
    for _ in range(60):
        rclpy.spin_once(n, timeout_sec=0.05)
    print("move the arm (freedrive), stop, wait 2 s with the preview green, press Enter. q = quit")
    while True:
        if input("> ").strip().lower() == "q":
            break
        for _ in range(20):
            rclpy.spin_once(n, timeout_sec=0.05)
        try:
            bt = mat(buf.lookup_transform("base_link", "tool0", Time()))
            bm = mat(buf.lookup_transform("base_link", "aruco_marker_frame", Time()))
        except Exception as e:
            print("tf not available:", e)
            continue
        m = (np.linalg.inv(bt) @ bm)[:3, 3] * 1000
        pts.append(m)
        P = np.array(pts)
        c = P.mean(0)
        d = np.linalg.norm(P - c, axis=1)
        print(f"#{len(pts)} marker in tool0 [mm]: {m[0]:+.1f} {m[1]:+.1f} {m[2]:+.1f}"
              + (f"   spread: mean {d.mean():.1f} mm, max {d.max():.1f} mm" if len(pts) > 1 else ""))
    rclpy.shutdown()


if __name__ == "__main__":
    main()
