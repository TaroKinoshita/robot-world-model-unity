"""Record fingertip points (no motion). Taro moves the closed fingertips onto a point in freedrive and lets go
(the arm holds still); Claude then creates logs/GO_tip and the point is recorded. Stops after --n points.
Use: ground truth for the camera after a push (box: corners of the bottom edge; cylinder: rim points).
    python3 tip_points.py --n 6 --name L01_wrist_down_after
"""
import argparse, json, math, os, time
import rclpy
from run_plan import Runner, tip_now
from pick_cube_dryrun import TABLE_Z

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=6)
ap.add_argument("--name", default="points")
a = ap.parse_args()
rclpy.init()
n = Runner("real")
n.fk_cli.wait_for_service(timeout_sec=30)
here = os.path.dirname(os.path.abspath(__file__))
go = os.path.join(here, "logs", "GO_tip")
out = os.path.join(here, "logs", f"tip_{a.name}_{time.strftime('%m%d_%H%M%S')}.json")
pts = []
print("NOTHING MOVES. Put the closed fingertips on a point (freedrive), let go, then Claude records it.")
for k in range(a.n):
    if os.path.exists(go):
        os.remove(go)
    print(f"\n>>>>> point {k + 1}/{a.n}: waiting for logs/GO_tip ...", flush=True)
    while not os.path.exists(go):
        time.sleep(0.3)
    os.remove(go)
    tip, ax = tip_now(n)
    h = 1000 * (tip[2] - TABLE_Z)
    tilt = math.degrees(math.acos(min(1, -ax[2])))
    pts.append({"x": float(tip[0]), "y": float(tip[1]), "h_mm": h, "tilt_deg": tilt, "time": time.strftime("%H:%M:%S")})
    print(f"    point {k + 1}: ({tip[0]:+.4f}, {tip[1]:+.4f})  {h:.0f} mm above table, tilt {tilt:.1f} deg", flush=True)
    json.dump(pts, open(out, "w"), indent=1)
print("\n  ->", out)
rclpy.shutdown()
