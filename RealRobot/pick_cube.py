#!/usr/bin/env python3
"""Pick ONE detected cube: open -> move above it -> straight down -> close -> straight up.

SAFETY
  * Default is --mode mock: refuses to run unless the robot driver is the MOCK one
    (ur_control.launch.py use_mock_hardware:=true). Nothing real moves.
  * --mode real is only for when Taro has said "動かして". Every motion step is printed
    (what moves, where, how fast) and waits for the operator to type 'y'.
  * --stop-after pre (default) stops 15 cm above the cube. Go further only after checking
    by eye that the gripper is right above the cube.
  * Speeds: 10 % to the pre-grasp, 5 % for the straight down/up moves (MoveIt scaling).
  * Keep the pendant speed slider low (~30 %) and a hand on the e-stop.

Needs (WSL): UR driver (+ use_tool_communication:=true for the real gripper), MoveIt
(ur_moveit.launch.py), the gripper (robotiq_gripper.launch.py) and cubes_latest_red.json.

    python3 pick_cube.py --cube 1                      # mock, stops above the cube
    python3 pick_cube.py --cube 1 --stop-after lift    # mock, the whole pick
"""
import argparse
import json
import math
import os

import rclpy
from control_msgs.action import GripperCommand
from moveit_msgs.action import ExecuteTrajectory
from moveit_msgs.msg import Constraints, JointConstraint
from moveit_msgs.srv import GetCartesianPath, GetMotionPlan
from rclpy.action import ActionClient
from sensor_msgs.msg import JointState

from pick_cube_dryrun import FINGER, JOINTS, TABLE_Z, Planner, down_pose

GRIP_OPEN, GRIP_CLOSED = 0.0, 0.8          # knuckle joint [rad]; a 27 mm cube stops it earlier (stall)
STEPS = ["open", "pre", "down", "close", "lift"]


class Picker(Planner):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        self.js = None
        self.create_subscription(JointState, "/joint_states", self._js, 10)
        self.exe = ActionClient(self, ExecuteTrajectory, "/execute_trajectory")
        self.grip = ActionClient(self, GripperCommand, "/gripper/robotiq_gripper_controller/gripper_cmd")

    def _js(self, m):
        if all(j in m.name for j in JOINTS):
            d = dict(zip(m.name, m.position))
            self.js = [d[j] for j in JOINTS]

    def current(self):
        self.js = None
        for _ in range(100):
            rclpy.spin_once(self, timeout_sec=0.1)
            if self.js:
                return list(self.js)
        raise RuntimeError("no /joint_states from the arm")

    def is_mock(self):
        # the mock driver has no UR dashboard client; the real driver does
        names = [n for n, _ in self.get_service_names_and_types()]
        return not any("dashboard_client" in n for n in names)

    # ---- planning that returns full trajectories ----
    def plan_to(self, q0, q1, speed):
        req = GetMotionPlan.Request()
        m = req.motion_plan_request
        m.group_name, m.start_state = "ur_manipulator", self.state(q0)
        m.num_planning_attempts, m.allowed_planning_time = 5, 5.0
        m.max_velocity_scaling_factor = m.max_acceleration_scaling_factor = speed
        c = Constraints()
        for j, v in zip(JOINTS, q1):
            c.joint_constraints.append(JointConstraint(joint_name=j, position=v, tolerance_above=1e-3,
                                                       tolerance_below=1e-3, weight=1.0))
        m.goal_constraints.append(c)
        r = self.call(self.plan, req)
        if r is None or r.motion_plan_response.error_code.val != 1:
            return None
        return r.motion_plan_response.trajectory

    def line_to(self, q0, pose, speed):
        req = GetCartesianPath.Request()
        req.header.frame_id = "base_link"
        req.start_state, req.group_name, req.link_name = self.state(q0), "ur_manipulator", "tool0"
        req.waypoints, req.max_step, req.avoid_collisions = [pose], 0.005, True
        req.max_velocity_scaling_factor = req.max_acceleration_scaling_factor = speed
        r = self.call(self.cart, req)
        if r is None or r.fraction < 0.999:
            return None
        return r.solution

    # ---- doing ----
    def confirm(self, text):
        print("\n>>> " + text)
        if self.mode == "mock":
            print("    (mock: no real robot, continuing)")
            return True
        return input("    type y + Enter to do it, anything else to stop: ").strip().lower() == "y"

    def run(self, traj):
        if not self.exe.wait_for_server(timeout_sec=10):
            raise RuntimeError("/execute_trajectory not available")
        g = ExecuteTrajectory.Goal(trajectory=traj)
        f = self.exe.send_goal_async(g)
        rclpy.spin_until_future_complete(self, f)
        h = f.result()
        if not h.accepted:
            return False
        rf = h.get_result_async()
        rclpy.spin_until_future_complete(self, rf)
        return rf.result().result.error_code.val == 1

    def gripper(self, pos):
        if not self.grip.wait_for_server(timeout_sec=10):
            raise RuntimeError("gripper action not available (robotiq_gripper.launch.py running?)")
        g = GripperCommand.Goal()
        g.command.position, g.command.max_effort = pos, 20.0
        f = self.grip.send_goal_async(g)
        rclpy.spin_until_future_complete(self, f)
        rf = f.result().get_result_async()
        rclpy.spin_until_future_complete(self, rf, timeout_sec=10)
        r = rf.result()
        return r is not None and (r.result.reached_goal or r.result.stalled)


def dur(t):
    p = t.joint_trajectory.points[-1].time_from_start
    return p.sec + p.nanosec * 1e-9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cubes", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "cubes_latest_red.json"))
    ap.add_argument("--cube", type=int, required=True, help="index in the cubes file")
    ap.add_argument("--mode", choices=["mock", "real"], default="mock")
    ap.add_argument("--stop-after", choices=STEPS, default="pre")
    ap.add_argument("--grasp-above-table", type=float, default=0.010)
    ap.add_argument("--pre", type=float, default=0.15)
    a = ap.parse_args()

    cube = json.load(open(a.cubes))["cubes"][a.cube]
    x, y = cube["x"], cube["y"]
    z_grasp = TABLE_Z + a.grasp_above_table + FINGER
    rclpy.init()
    n = Picker(a.mode)
    if a.mode == "mock" and not n.is_mock():
        raise SystemExit("REFUSED: --mode mock but the REAL UR driver is running.")
    if a.mode == "real" and n.is_mock():
        raise SystemExit("--mode real but only the mock driver is running.")
    print("mode:", a.mode, "| planning scene:", "OK" if n.setup_scene() else "FAILED")
    print(f"cube {a.cube}: x {x:+.3f} y {y:+.3f}; grasp tool0 z {z_grasp:.3f} "
          f"(fingertips {1000 * a.grasp_above_table:.0f} mm above table), pre-grasp {100 * a.pre:.0f} cm higher")

    yaw, q_pre = 0.0, None
    for yd in (0, 90, -90, 180):
        q_pre = n.solve_ik(down_pose(x, y, z_grasp + a.pre, math.radians(yd)), n.current())
        if q_pre:
            yaw = math.radians(yd)
            break
    if q_pre is None:
        raise SystemExit("cube not reachable top-down")

    for step in STEPS:
        q = n.current()
        if step in ("open", "close"):
            pos = GRIP_OPEN if step == "open" else GRIP_CLOSED
            if not n.confirm(f"GRIPPER {step.upper()} (only the fingers move, the arm stays)"):
                break
            print("    gripper", "OK" if n.gripper(pos) else "FAILED")
        else:
            if step == "pre":
                t = n.plan_to(q, q_pre, 0.10)
                what = f"ARM to 15 cm above the cube, joint move at 10 % speed"
            elif step == "down":
                t = n.line_to(q, down_pose(x, y, z_grasp, yaw), 0.05)
                what = f"ARM straight DOWN {100 * a.pre:.0f} cm to tool0 z {z_grasp:.3f} at 5 % speed"
            else:
                t = n.line_to(q, down_pose(x, y, z_grasp + a.pre, yaw), 0.05)
                what = f"ARM straight UP {100 * a.pre:.0f} cm at 5 % speed"
            if t is None:
                print(f"PLANNING FAILED at '{step}', stopping")
                break
            if not n.confirm(f"{what}  ({dur(t):.1f} s, {len(t.joint_trajectory.points)} points)"):
                break
            ok = n.run(t)
            print("    done" if ok else "    EXECUTION FAILED, stopping")
            if not ok:
                break
        if step == a.stop_after:
            print(f"\nstopped after '{step}' as asked (--stop-after {a.stop_after})")
            break
    rclpy.shutdown()


if __name__ == "__main__":
    main()
