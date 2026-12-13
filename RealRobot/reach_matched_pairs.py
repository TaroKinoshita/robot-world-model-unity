"""
Offline check (no robot, no Unity): on the real work table, can a UR5e reach the same tool pose with two
wrist configurations (wrist-up / wrist-down), i.e. can a Task-1-style matched pair exist there?

- Nominal UR5e DH parameters (not the per-robot calibration; differences are a few mm).
- Frame: robot base_link, z up. The work table is in front of the robot at y ≈ -0.45 … -0.94 m
  (Docs/real_robot/measurements_20261208.md); its top is ≈ +0.012 m above base_link.
- Tool points straight down; TCP = tool0 + TCP_OFFSET along the tool axis (2F-85 pad centre, estimated).
- For every grid point, all IK solutions are found numerically, grouped by branch
  (shoulder S1/S2 = the two base angles, elbow sign of q3, wrist sign of q5), and checked:
  every sampled point of the arm must stay above the work table by MARGIN where it is over the table.
- Reports, per distance from the base, which (shoulder, elbow) combinations have BOTH wrist branches valid,
  and how far apart the two wrist centres are (the simulation's Task 1 pairs differ by ~20 cm).

This only reads geometry. It does not connect to or move the robot.
Usage: py -3.11 RealRobot/reach_matched_pairs.py
"""
import itertools
import numpy as np
from scipy.optimize import least_squares

D = [0.1625, 0, 0, 0.1333, 0.0997, 0.0996]
A = [0, -0.425, -0.3922, 0, 0, 0]
AL = [np.pi / 2, 0, 0, np.pi / 2, -np.pi / 2, 0]
TCP_OFFSET = 0.155        # tool0 -> 2F-85 pad centre (estimate; fingertip measured 0.168)
TABLE_Z = 0.012           # work table top in base_link (touch measurement 2026-12-08)
TABLE_Y = (-0.94, -0.45)  # work table extent along y (front edge, near edge)
TCP_HEIGHT = 0.04         # TCP above the table while pushing (half of an 8 cm cube)
MARGIN = 0.03             # every arm point over the table must stay this far above it


def fk_frames(q):
    T = np.eye(4); out = [T.copy()]
    for i in range(6):
        ct, st, ca, sa = np.cos(q[i]), np.sin(q[i]), np.cos(AL[i]), np.sin(AL[i])
        Ti = np.array([[ct, -st * ca, st * sa, A[i] * ct], [st, ct * ca, -ct * sa, A[i] * st], [0, sa, ca, D[i]], [0, 0, 0, 1]])
        T = T @ Ti; out.append(T.copy())
    return out


def tcp_pose(q):
    T = fk_frames(q)[-1]
    p = T[:3, 3] + T[:3, 2] * TCP_OFFSET
    return p, T[:3, :3]


def target_R(yaw):
    # tool z axis pointing down, tool x axis at angle yaw in the table plane
    x = np.array([np.cos(yaw), np.sin(yaw), 0.0]); z = np.array([0, 0, -1.0]); y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def solve_all(p, R, seeds=60, rng=np.random.default_rng(0)):
    sols = []
    def res(q):
        pp, RR = tcp_pose(q)
        return np.concatenate([pp - p, 0.3 * (RR - R).ravel()])
    for _ in range(seeds):
        q0 = rng.uniform(-np.pi, np.pi, 6)
        r = least_squares(res, q0, xtol=1e-10, ftol=1e-10)
        if np.linalg.norm(res(r.x)) < 1e-5:
            q = (r.x + np.pi) % (2 * np.pi) - np.pi
            if not any(np.allclose(q, s, atol=1e-3) for s in sols):
                sols.append(q)
    return sols


def arm_points(q):
    F = fk_frames(q); pts = []
    for a, b in zip(F[1:-1], F[2:]):                      # shoulder ... wrist3 segments
        for t in np.linspace(0, 1, 6):
            pts.append((1 - t) * a[:3, 3] + t * b[:3, 3])
    T = F[-1]
    for t in np.linspace(0, TCP_OFFSET, 6):                # gripper
        pts.append(T[:3, 3] + T[:3, 2] * t)
    return np.array(pts)


def clear_of_table(q):
    pts = arm_points(q)
    over = (pts[:, 1] > TABLE_Y[0]) & (pts[:, 1] < TABLE_Y[1])
    tcp_ok = True
    body = pts[:-6]                                      # gripper is allowed to be low (it pushes the cube)
    bo = over[:-6]
    # nothing may go below the base table (z = 0) anywhere, and nothing over the work table may come within MARGIN of it
    return bool(np.all(body[bo][:, 2] > TABLE_Z + MARGIN)) and bool(np.all(body[:, 2] > MARGIN)) and tcp_ok


def branch(q, q1_values):
    s = "S1" if abs(q[0] - q1_values[0]) < 1e-2 else "S2"
    e = "elbow+" if q[2] > 0 else "elbow-"
    w = "wrist+" if q[4] > 0 else "wrist-"
    return s, e, w


def main():
    print(f"TCP offset {TCP_OFFSET} m, TCP {TCP_HEIGHT} m above the table, margin {MARGIN} m\n")
    rows = []
    for dist in [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.72, 0.74, 0.76, 0.78, 0.80]:
        for yaw_deg in [90]:
            p = np.array([0.0, -dist, TABLE_Z + TCP_HEIGHT]); R = target_R(np.deg2rad(yaw_deg))
            sols = solve_all(p, R)
            if not sols:
                rows.append((dist, yaw_deg, "unreachable", "", "")); continue
            q1s = sorted({round(float(s[0]), 2) for s in sols})
            groups = {}
            for s in sols:
                groups.setdefault(branch(s, q1s)[:2], {})[branch(s, q1s)[2]] = s
            pairs = []
            for (sh, el), ws in groups.items():
                if len(ws) == 1:
                    pairs.append(f"{sh}/{el}: only {list(ws)[0]}")
                if len(ws) == 2:
                    a, b = ws["wrist+"], ws["wrist-"]
                    ok_a, ok_b = clear_of_table(a), clear_of_table(b)
                    wc = lambda q: fk_frames(q)[5][:3, 3]          # wrist-2 frame origin
                    fa = lambda q: fk_frames(q)[3][:3, 3]          # elbow-to-wrist (forearm end)
                    sepf = np.linalg.norm(fa(a) - fa(b))
                    pairs.append(f"{sh}/{el}: wrist+/wrist- clear of tables {'Y' if ok_a else 'n'}/{'Y' if ok_b else 'n'}, forearm-end apart {sepf*100:.0f} cm")
            both = [x for x in pairs if "tables Y/Y" in x]
            rows.append((dist, yaw_deg, f"{len(sols)} IK sols", f"{len(both)} pair(s) clear of table", " | ".join(pairs)))
    for r in rows:
        print(f"dist {r[0]:.2f} m, yaw {r[1]:>2}°: {r[2]}; {r[3]}\n    {r[4]}")


if __name__ == "__main__":
    main()
