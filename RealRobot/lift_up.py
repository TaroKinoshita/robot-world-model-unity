#!/usr/bin/env python3
"""After a protective stop next to the cylinder: tool straight UP (5 %) only. Nothing else.   python3 lift_up.py --up 0.15 [--yes]"""
import argparse, numpy as np, rclpy
from moveit_msgs.srv import GetPositionFK
from run_plan import Runner

ap = argparse.ArgumentParser()
ap.add_argument("--up", type=float, default=0.15)
ap.add_argument("--yes", action="store_true")
a = ap.parse_args()
rclpy.init(); n = Runner("real")
if a.yes: n.confirm_mode = "cube"
n.fk_cli.wait_for_service(timeout_sec=30)
n.setup_scene(); n.remove_obstacles()
req = GetPositionFK.Request(); req.header.frame_id = "base_link"; req.fk_link_names = ["tool0"]
req.robot_state = n.state(n.current())
pose = n.call(n.fk_cli, req).pose_stamped[0].pose
print(f"tool0 now ({pose.position.x:+.3f},{pose.position.y:+.3f},{pose.position.z:+.3f})")
z0 = pose.position.z
tl = None
for up in (a.up, a.up * 0.66, a.up * 0.33):
    pose.position.z = z0 + up
    tl = n.line_to(n.current(), pose, 0.05)
    if tl is not None: break
if tl is None:
    raise SystemExit("cannot plan straight up. nothing moved.")
if not n.confirm(f"ARM straight UP {100*up:.0f} cm (5 %)"):
    raise SystemExit("stopped")
print("    done" if n.run(tl) else "    FAILED")
rclpy.shutdown()
