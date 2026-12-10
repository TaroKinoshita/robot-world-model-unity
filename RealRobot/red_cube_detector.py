"""Find red cubes with OpenCV (RGB colour + depth) and give their position in robot base_link.

Windows side, uses pyrealsense2 directly (stop win_aruco_bridge.py first: only one program
can open the camera). Read-only: it never moves the robot.

    py -3.11 red_cube_detector.py

Pipeline (classic, no learning):
  1. colour image -> HSV -> red mask (red wraps around hue 0, so two hue ranges)
  2. clean the mask (open/close), keep blobs bigger than --min-area
  3. blob centre pixel -> median depth of the blob (depth aligned to colour)
  4. pixel + depth -> 3D point in the camera frame (rs2_deproject_pixel_to_point)
     The depth hits the TOP/FRONT face, so the cube centre is half a cube further away
     along the viewing ray (--cube-mm / 2 added along the ray).
  5. camera frame -> base_link with the hand-eye calibration (ur5e_d455.calib)
"""
import argparse
import json
import os
import time

import cv2
import numpy as np


def load_calib(path):
    # tiny parser for the easy_handeye2 .calib yaml (translation x y z, rotation x y z w)
    vals, sect = {}, None
    for line in open(path, encoding="utf-8"):
        s = line.strip()
        if s in ("translation:", "rotation:"):
            sect = s[:-1]
        elif sect and ":" in s:
            k, v = s.split(":")
            vals[sect + "." + k.strip()] = float(v)
    t = np.array([vals["translation." + k] for k in "xyz"])
    x, y, z, w = (vals["rotation." + k] for k in "xyzw")
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, t
    return T


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", default=os.path.join(here, "ur5e_d455.calib"))
    ap.add_argument("--color", choices=["red", "blue"], default="red")
    ap.add_argument("--cube-mm", type=float, default=27.5, help="cube edge (measured 27-28 mm)")
    ap.add_argument("--min-area", type=int, default=150, help="min blob area in pixels")
    ap.add_argument("--s-min", type=int, default=120, help="min saturation for 'red'")
    ap.add_argument("--v-min", type=int, default=60, help="min brightness for 'red'")
    a = ap.parse_args()

    T_base_cam = load_calib(a.calib)

    import pyrealsense2 as rs
    pipe, cfg = rs.pipeline(), rs.config()
    cfg.enable_stream(rs.stream.color, 1280, 720, rs.format.bgr8, 30)
    cfg.enable_stream(rs.stream.depth, 1280, 720, rs.format.z16, 30)
    prof = pipe.start(cfg)
    depth_scale = prof.get_device().first_depth_sensor().get_depth_scale()
    align = rs.align(rs.stream.color)          # depth pixels -> colour pixels
    intr = prof.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
    print(f"camera {intr.width}x{intr.height}, depth scale {depth_scale}; q in the window = quit")

    kernel = np.ones((5, 5), np.uint8)
    t_print = 0.0
    try:
        while True:
            fr = align.process(pipe.wait_for_frames())
            col = np.asanyarray(fr.get_color_frame().get_data())
            dep = np.asanyarray(fr.get_depth_frame().get_data()).astype(np.float32) * depth_scale

            hsv = cv2.cvtColor(col, cv2.COLOR_BGR2HSV)
            if a.color == "red":   # red wraps around hue 0 (OpenCV hue is 0-180)
                m = cv2.inRange(hsv, (0, a.s_min, a.v_min), (10, 255, 255)) | \
                    cv2.inRange(hsv, (170, a.s_min, a.v_min), (180, 255, 255))
            else:                  # blue: hue about 100-130
                m = cv2.inRange(hsv, (100, a.s_min, a.v_min), (130, 255, 255))
            m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, kernel), cv2.MORPH_CLOSE, kernel)
            cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            view, cubes = col.copy(), []
            for c in cnts:
                if cv2.contourArea(c) < a.min_area:
                    continue
                M = cv2.moments(c)
                u, v = M["m10"] / M["m00"], M["m01"] / M["m00"]
                blob = np.zeros(m.shape, np.uint8)
                cv2.drawContours(blob, [c], -1, 255, -1)
                d = dep[(blob > 0) & (dep > 0.1)]
                if d.size < 20:
                    continue
                z = float(np.median(d))
                p = np.array(rs.rs2_deproject_pixel_to_point(intr, [u, v], z))
                p = p + p / np.linalg.norm(p) * (a.cube_mm / 2000)   # surface -> cube centre
                b = T_base_cam @ np.append(p, 1)
                # keep only blobs on the work table (drops red labels on the lockers etc.)
                if not (-0.6 < b[0] < 0.6 and -1.0 < b[1] < -0.4 and -0.05 < b[2] < 0.15):
                    continue
                # (yaw is NOT estimated: from this low camera the top face is barely visible and a
                # top-face fit jumped by ~30 deg. The 2F-85 opens 85 mm > cube diagonal 39 mm, and a
                # closing parallel gripper turns a small cube square to the fingers.)
                yaw = float("nan")
                cubes.append((b[0], b[1], b[2], yaw))
                cv2.drawContours(view, [c], -1, (0, 255, 0), 2)
                cv2.putText(view, f"x{b[0]:+.3f} y{b[1]:+.3f} z{b[2]:+.3f}", (int(u) - 90, int(v) - 25),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            cv2.imshow(f"{a.color} cubes (base_link, m)", view)
            cv2.imshow(f"{a.color} mask", cv2.resize(m, None, fx=0.5, fy=0.5))
            if time.time() - t_print > 2:
                t_print = time.time()
                print(f"{len(cubes)} cubes:", "  ".join(f"({x:+.3f},{y:+.3f},{z:+.3f})"
                                                        for x, y, z, w in cubes))
                # latest result for the (dry-run) pick planner
                json.dump({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "color": a.color,
                           "cubes": [{"x": x, "y": y, "z": z, } for x, y, z, w in cubes]},
                          open(os.path.join(here, f"cubes_latest_{a.color}.json"), "w"), indent=1)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        pipe.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
