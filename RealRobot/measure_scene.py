"""Backup plan (experiment_plan_20261214_ja.md §3): measure where the cube and the cylinder really are,
from the D455 (colour + depth), and save it for rebuilding the scene in Unity.

Windows side, pyrealsense2 (only one program can open the camera). Read-only: never moves the robot.

    py -3.11 RealRobot/measure_scene.py --layout Docs/real_robot/templates/layout_01.json --out Episodes/_measured

  - red blob  -> cube:     centre (x, y) on the table; yaw from the top-face outline (ROUGH: this camera is low,
                           so the top face is thin; check it against the template, or use run_plan.py --measure)
  - green blob -> cylinder: the depth hits the front of the cylinder; its axis is 48 mm further along the
                           horizontal viewing direction
  Averages --frames frames. Prints the difference to the planned layout (layout_XX.json from make_templates.py)
  and writes <out>/seed_<seed>.json in base_link and Unity world coordinates.
"""
import argparse
import json
import math
import os
import time

import cv2
import numpy as np

from red_cube_detector import load_calib

CUBE = 0.080
CYL_R = 0.048
TABLE_Z = 0.012          # work table top in base_link (Unity 0.782 - 0.77)


def masks(hsv, s_min, v_min):
    red = cv2.inRange(hsv, (0, s_min, v_min), (10, 255, 255)) | cv2.inRange(hsv, (170, s_min, v_min), (180, 255, 255))
    green = cv2.inRange(hsv, (40, s_min, v_min), (85, 255, 255))
    k = np.ones((5, 5), np.uint8)
    return [cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k) for m in (red, green)]


def blob_points(m, dep, intr, rs, T, min_area, depth_scale=1.0):
    """3D points (base_link) of the biggest blob on the work table."""
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for c in sorted(cnts, key=cv2.contourArea, reverse=True):
        if cv2.contourArea(c) < min_area:
            break
        blob = np.zeros(m.shape, np.uint8)
        cv2.drawContours(blob, [c], -1, 255, -1)
        vs, us = np.nonzero((blob > 0) & (dep > 0.1))
        if len(us) < 50:
            continue
        idx = np.linspace(0, len(us) - 1, min(len(us), 3000)).astype(int)
        P = np.array([rs.rs2_deproject_pixel_to_point(intr, [float(us[i]), float(vs[i])], float(dep[vs[i], us[i]])) for i in idx]) * depth_scale
        B = (T @ np.c_[P, np.ones(len(P))].T).T[:, :3]
        mid = np.median(B, axis=0)
        if -0.6 < mid[0] < 0.6 and -1.0 < mid[1] < -0.4 and -0.05 < mid[2] < 0.5:
            best = (c, B)
            break
    return best


def cube_pose(B, cam):
    """Cube footprint from its visible points (top face + the side faces towards the camera).
    Turn: the smallest rectangle around the points in x-y (the side faces are straight lines along the edges).
    Centre: along each edge direction, the extreme point on the camera's side is a real edge (a visible face),
    so the centre is half a cube (40 mm) behind it. Points far from the camera may be missing; we never use them."""
    xy = B[:, :2]
    (_, _), (_, _), ang = cv2.minAreaRect((xy * 1000).astype(np.float32))
    yaw = math.radians(ang) % (math.pi / 2)              # a square: only mod 90 deg means anything
    axes = np.array([[math.cos(yaw), math.sin(yaw)], [-math.sin(yaw), math.cos(yaw)]])
    mid = np.median(xy, axis=0)
    centre = np.zeros(2)
    for k in range(2):
        s = xy @ axes[k]
        toward_cam = (cam[:2] - mid) @ axes[k]
        # the visible side face on the camera's side: points within 12 mm of that end; their median is the
        # face (the very last point is biased outwards by depth noise)
        if toward_cam > 0:
            end = np.percentile(s, 99)
            edge = np.median(s[s > end - 0.012])
        else:
            end = np.percentile(s, 1)
            edge = np.median(s[s < end + 0.012])
        centre += axes[k] * (edge - math.copysign(CUBE / 2, toward_cam))
    return centre, yaw


def cyl_centre(B, cam):
    """Circle of the known radius through the visible surface points (x-y), Gauss-Newton from the
    'front point + one radius away from the camera' guess."""
    xy = B[:, :2]
    m = np.median(xy, axis=0)
    ray = (m - cam[:2]) / np.linalg.norm(m - cam[:2])
    c = m + ray * CYL_R
    for _ in range(20):
        d = xy - c
        r = np.linalg.norm(d, axis=1)
        J = -d / r[:, None]
        step = np.linalg.lstsq(J, -(r - CYL_R), rcond=None)[0]
        c = c + step
        if np.linalg.norm(step) < 1e-6:
            break
    return c


def to_unity(x, y):
    return -x, -y            # base_link (x, y) -> Unity (x, z)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", default=os.path.join(here, "ur5e_d455.calib"))
    ap.add_argument("--layout", required=True, help="layout_XX.json from make_templates.py (planned positions, seed)")
    ap.add_argument("--out", default="Episodes/_measured")
    ap.add_argument("--depth-scale", type=float, default=1.0,
                    help="multiply camera ranges (lab 12-15: D455 read 1.3%% short at ~1 m -> 1.0134; "
                         "from one placement only, check with a known placement first)")
    ap.add_argument("--frames", type=int, default=30)
    ap.add_argument("--s-min", type=int, default=100)
    ap.add_argument("--v-min", type=int, default=50)
    ap.add_argument("--min-area", type=int, default=300)
    ap.add_argument("--after", nargs=2, metavar=("MP", "BRANCH"),
                    help="after a push: append the final box position to <out>/real_final.csv "
                         "(e.g. --after mp0 wrist_up); used by estimate_friction.py and the results")
    a = ap.parse_args()
    L = json.load(open(a.layout, encoding="utf-8"))
    T = load_calib(a.calib)
    cam = T[:3, 3]

    import pyrealsense2 as rs
    pipe, cfg = rs.pipeline(), rs.config()
    cfg.enable_stream(rs.stream.color, 1280, 720, rs.format.bgr8, 30)
    cfg.enable_stream(rs.stream.depth, 1280, 720, rs.format.z16, 30)
    prof = pipe.start(cfg)
    scale = prof.get_device().first_depth_sensor().get_depth_scale()
    align = rs.align(rs.stream.color)
    intr = prof.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
    cubes, cyls, yaws = [], [], []
    pts_last = None
    try:
        for _ in range(15):
            pipe.wait_for_frames()                       # auto exposure settles
        for _ in range(a.frames):
            fr = align.process(pipe.wait_for_frames())
            col = np.asanyarray(fr.get_color_frame().get_data())
            dep = np.asanyarray(fr.get_depth_frame().get_data()).astype(np.float32) * scale
            red, green = masks(cv2.cvtColor(col, cv2.COLOR_BGR2HSV), a.s_min, a.v_min)
            r = blob_points(red, dep, intr, rs, T, a.min_area, a.depth_scale)
            g = blob_points(green, dep, intr, rs, T, a.min_area, a.depth_scale)
            if r:
                pts_last = r[1]                  # kept: raw 3D points, so the centre can be recomputed later
                c, yaw = cube_pose(r[1], cam)
                cubes.append(c)
                yaws.append(yaw)
            if g:
                cyls.append(cyl_centre(g[1], cam))
        cv2.imwrite(os.path.join(here, "measure_last.png"), col)
    finally:
        pipe.stop()

    out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "layout": a.layout, "seed": L.get("seed"), "scene": L.get("scene"),
           "source": "camera (measure_scene.py)", "frames": a.frames}
    print(f"layout {a.layout}  seed {L.get('seed')}")
    if cubes:
        c = np.median(cubes, axis=0)
        yaw = float(np.median(yaws))
        d = 1000 * (c - np.array(L["cube_center"]))
        out["cube_center"] = c.tolist()
        out["cube_yaw_base_rad_mod90_rough"] = yaw
        out["cube_center_unity_xz"] = to_unity(*c)
        print(f"  cube     ({c[0]:+.4f}, {c[1]:+.4f})  planned ({L['cube_center'][0]:+.4f}, {L['cube_center'][1]:+.4f})  "
              f"diff {d[0]:+.1f}, {d[1]:+.1f} mm  (spread {1000 * np.std(cubes, axis=0).max():.1f} mm, {len(cubes)} frames)")
    else:
        print("  cube: NOT FOUND (red)")
    if cyls:
        c = np.median(cyls, axis=0)
        out["cylinder_center"] = c.tolist()
        out["cylinder_center_unity_xz"] = to_unity(*c)
        if "cylinder_center" in L:
            d = 1000 * (c - np.array(L["cylinder_center"]))
            print(f"  cylinder ({c[0]:+.4f}, {c[1]:+.4f})  planned ({L['cylinder_center'][0]:+.4f}, {L['cylinder_center'][1]:+.4f})  "
                  f"diff {d[0]:+.1f}, {d[1]:+.1f} mm  (spread {1000 * np.std(cyls, axis=0).max():.1f} mm)")
    else:
        print("  cylinder: not found (green) - fine for Task A")
    os.makedirs(a.out, exist_ok=True)
    if a.after:
        if not cubes:
            raise SystemExit("cube not found: nothing written")
        c = np.median(cubes, axis=0)
        p = os.path.join(a.out, "real_final.csv")
        new = not os.path.isfile(p)
        with open(p, "a", encoding="utf-8") as f:
            if new:
                f.write("seed,mp,branch,x,y,yaw_rough,time\n")
            f.write(f"{L.get('seed')},{a.after[0]},{a.after[1]},{c[0]:.4f},{c[1]:.4f},{float(np.median(yaws)):.3f},{out['time']}\n")
        np.savez(os.path.join(a.out, f"final_{L.get('seed')}_{a.after[0]}_{a.after[1]}_{time.strftime('%H%M%S')}_points.npz"),
                 cube_points=pts_last, cam=cam)
        cv2.imwrite(os.path.join(a.out, f"final_{L.get('seed')}_{a.after[0]}_{a.after[1]}_{time.strftime('%H%M%S')}.png"), col)
        print(f"  -> appended to {p}")
        return
    if cubes:
        np.savez(os.path.join(a.out, f"seed_{L.get('seed')}_points.npz"), cube_points=pts_last, cam=cam)
    p = os.path.join(a.out, f"seed_{L.get('seed')}.json")
    json.dump(out, open(p, "w"), indent=1)
    print(f"  -> {p}  (camera image: {os.path.join(here, 'measure_last.png')})")


if __name__ == "__main__":
    main()
