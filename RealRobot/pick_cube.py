#!/usr/bin/env python3
"""Pick every detected cube in turn: open -> above it -> down -> close -> lift -> put it back -> open -> up,
then the next cube; stops when all are done (or at the first failure / "no" from the operator).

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

    python3 pick_cube.py --cube 1                          # mock, cube 1, stops above it
    python3 pick_cube.py --stop-after none                 # mock, all cubes, full pick + put back
    python3 pick_cube.py --mode real --cube 1              # real: asks before every step, stops above
    python3 pick_cube.py --mode real --stop-after none --confirm cube   # real: all cubes, asks once per cube
"""
import argparse
import json
import math
import os

import rclpy
from control_msgs.action import GripperCommand
from controller_manager_msgs.srv import ListHardwareComponents
from moveit_msgs.action import ExecuteTrajectory
from moveit_msgs.msg import Constraints, JointConstraint
from moveit_msgs.srv import GetCartesianPath, GetMotionPlan
from rclpy.action import ActionClient
from sensor_msgs.msg import JointState

from pick_cube_dryrun import FINGER, JOINTS, START, TABLE_Z, Planner, down_pose

GRIP_OPEN, GRIP_CLOSED = 0.0, 0.8          # knuckle joint [rad]; a 27 mm cube stops it earlier (stall)
STEPS = ["open", "pre", "down", "close", "lift", "place", "release", "up"]


class Picker(Planner):
    def __init__(self, mode, confirm_mode="step"):
        super().__init__()
        self.mode, self.confirm_mode = mode, confirm_mode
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
        for _ in range(300):
            rclpy.spin_once(self, timeout_sec=0.1)
            if self.js:
                return list(self.js)
        raise RuntimeError("no /joint_states from the arm")

    def is_mock(self):
        """Ask the ARM's controller manager which hardware plugin it runs:
          real UR  -> ur_robot_driver/URPositionHardwareInterface
          mock     -> mock_components/GenericSystem
        Definitive (an earlier version looked for the dashboard service, which depends on ROS 2
        discovery timing and gave wrong answers in both directions on 2026-12-13).
        If the answer cannot be obtained -> exception, the script stops (never guesses "mock")."""
        # PICK_TEST_CM_SERVICE: TEST ONLY (check with a fake "real" answer while the mock robot runs)
        name = os.environ.get("PICK_TEST_CM_SERVICE", "/controller_manager/list_hardware_components")
        cli = self.create_client(ListHardwareComponents, name)
        if not cli.wait_for_service(timeout_sec=15):
            raise SystemExit("REFUSED: cannot ask the arm's controller manager which hardware it runs")
        r = self.call(cli, ListHardwareComponents.Request())
        if r is None:
            raise SystemExit("REFUSED: no answer from the arm's controller manager")
        plugins = [c.plugin_name for c in r.component]
        print("arm hardware:", plugins)
        if plugins and all("mock_components" in p for p in plugins):
            return True
        if any("ur_robot_driver" in p for p in plugins):
            return False
        raise SystemExit(f"REFUSED: unknown arm hardware {plugins}")

    # ---- planning that returns full trajectories ----
    def plan_to(self, q0, q1, speed):
        req = GetMotionPlan.Request()
        m = req.motion_plan_request
        m.group_name, m.start_state = "ur_manipulator", self.state(q0)
        # 20 s: the first move (from wherever the arm was left, e.g. tool pointing up) may need a long
        # detour around the gripper; later moves between cubes are short and solve in < 1 s
        m.num_planning_attempts, m.allowed_planning_time = 10, 20.0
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
        if self.confirm_mode == "cube":
            return True                  # already confirmed once for this cube
        import unicodedata          # Japanese IME types a full-width 'ｙ'
        ans = unicodedata.normalize("NFKC", input("    type y + Enter to do it, anything else to stop: ")).strip().lower()
        if ans != "y":
            print(f"    (got {ans!r}, not y)")
        return ans == "y"

    def run(self, traj):
        if not self.exe.wait_for_server(timeout_sec=10):
            raise RuntimeError("/execute_trajectory not available")
        g = ExecuteTrajectory.Goal(trajectory=traj)
        f = self.exe.send_goal_async(g)
        rclpy.spin_until_future_complete(self, f, timeout_sec=10)
        h = f.result()
        if h is None or not h.accepted:
            return False
        # time limit: planned time x12 + 15 s (covers the pendant slider down to 10 %). A stopped pendant
        # program or a frozen connection would otherwise wait forever (URSim rehearsal 12-15)
        p = traj.joint_trajectory.points[-1].time_from_start if traj.joint_trajectory.points else None
        limit = 12 * (p.sec + p.nanosec * 1e-9 if p else 0) + 15   # slider down to 10 % (x10) still fits
        rf = h.get_result_async()
        rclpy.spin_until_future_complete(self, rf, timeout_sec=limit)
        if not rf.done():
            h.cancel_goal_async()
            rclpy.spin_once(self, timeout_sec=1)
            print(f"    MOTION DID NOT FINISH within {limit:.0f} s -> cancelled. Pendant program playing?")
            return False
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


def nearest_turn(q, ref):
    """UR joints can turn +-360 deg, so q and q +- 360 deg are the same pose. IK may return e.g.
    wrist_2 = -270 deg when the arm is at -90 deg; reaching -270 means sweeping through -180 deg,
    where the gripper folds into the forearm (planning then fails). Take the variant nearest to ref."""
    out = []
    for v, r in zip(q, ref):
        while v - r > math.pi:
            v -= 2 * math.pi
        while v - r < -math.pi:
            v += 2 * math.pi
        out.append(v if abs(v) <= 2 * math.pi else v - math.copysign(2 * math.pi, v))
    return out


def choose_pre(n, x, y, z_grasp, pre):
    """above-the-cube configuration FROM WHICH the straight down and up lines also work
    (some IK solutions are above the cube but cannot go straight down without a flip).
    Returns (yaw, q_pre) or (0, None)."""
    for seed in (n.current(), START):   # current first: a goal near the present pose (no flip)
        for yd in (0, 90, -90, 180):
            yw = math.radians(yd)
            q = n.solve_ik(down_pose(x, y, z_grasp + pre, yw), seed)
            if q is None:
                continue
            q = nearest_turn(q, n.current())
            t_down = n.line_to(q, down_pose(x, y, z_grasp, yw), 0.05)
            if t_down is None:
                continue
            if n.line_to(list(t_down.joint_trajectory.points[-1].positions), down_pose(x, y, z_grasp + pre, yw), 0.05):
                return yw, q
    return 0.0, None


def pick_one(n, a, k, cube, z_grasp):
    """open -> pre -> down -> close -> lift -> place (down) -> release (open) -> up. Returns a status word."""
    x, y = cube["x"], cube["y"]
    n.set_cubes(n.cubes, skip=k)          # the other cubes are obstacles for this pick
    yaw, q_pre = choose_pre(n, x, y, z_grasp, a.pre)
    if q_pre is None:
        print(f"cube {k} ({x:+.3f},{y:+.3f}): no safe top-down grasp (out of reach, or gripper would hit a neighbouring cube / the table), skipped")
        return "unreachable"
    n.cube_ok = n.mode == "mock" or n.confirm_mode == "step" or \
        input(f"\n>>> CUBE {k} at ({x:+.3f},{y:+.3f}): whole pick + put back. type y + Enter: ").strip().lower() == "y"
    if not n.cube_ok:
        return "stopped by operator"
    up = down_pose(x, y, z_grasp + a.pre, yaw)
    low = down_pose(x, y, z_grasp, yaw)
    for step in STEPS:
        q = n.current()
        if step in ("open", "close", "release"):
            pos = GRIP_CLOSED if step == "close" else GRIP_OPEN
            if not n.confirm(f"cube {k}: GRIPPER {step.upper()} (only the fingers move)"):
                return "stopped by operator"
            if not n.gripper(pos):
                print("    gripper FAILED")
                return "gripper failed"
            print("    gripper OK")
        else:
            if step == "pre":
                t, what = n.plan_to(q, q_pre, 0.10), "ARM to 15 cm above the cube (joint move, 10 %)"
            elif step in ("down", "place"):
                t, what = n.line_to(q, low, 0.05), f"ARM straight DOWN {100 * a.pre:.0f} cm (5 %)" + \
                    (" to put the cube back" if step == "place" else "")
            else:
                t, what = n.line_to(q, up, 0.05), f"ARM straight UP {100 * a.pre:.0f} cm (5 %)"
            if t is None:
                print(f"    PLANNING FAILED at '{step}'")
                return f"planning failed at {step}"
            if not n.confirm(f"cube {k}: {what}  ({dur(t):.1f} s)"):
                return "stopped by operator"
            if not n.run(t):
                print("    EXECUTION FAILED")
                return f"execution failed at {step}"
            print("    done")
        if step == a.stop_after:
            print(f"    stopped after '{step}' (--stop-after {a.stop_after})")
            return f"stopped after {step}"
    return "done"


def dur(t):
    p = t.joint_trajectory.points[-1].time_from_start
    return p.sec + p.nanosec * 1e-9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cubes", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "cubes_latest_red.json"))
    ap.add_argument("--cube", default="all", help="'all' (one after another) or an index in the cubes file")
    ap.add_argument("--confirm", choices=["step", "cube"], default="step",
                    help="real mode: ask before every step (default) or once per cube")
    ap.add_argument("--mode", choices=["mock", "real"], default="mock")
    ap.add_argument("--stop-after", choices=STEPS + ["none"], default="pre",
                    help="stop after this step of each cube. 'none' = full pick and put back")
    # 0.025: on the real arm the fingertips end ~13 mm lower than planned (lab 2026-12-14); 0.010 pressed them on the table
    ap.add_argument("--grasp-above-table", type=float, default=0.025)
    ap.add_argument("--pre", type=float, default=0.15)
    a = ap.parse_args()

    cubes = json.load(open(a.cubes))["cubes"]
    todo = range(len(cubes)) if a.cube == "all" else [int(a.cube)]
    z_grasp = TABLE_Z + a.grasp_above_table + FINGER
    rclpy.init()
    n = Picker(a.mode, a.confirm)
    n.cubes = cubes
    if a.mode == "mock" and not n.is_mock():
        raise SystemExit("REFUSED: --mode mock but the REAL UR driver is running.")
    if a.mode == "real" and n.is_mock():
        raise SystemExit("--mode real but only the mock driver is running.")
    print("mode:", a.mode, "| confirm:", a.confirm, "| planning scene:", "OK" if n.setup_scene() else "FAILED")
    print(f"{len(cubes)} cubes in {a.cubes}; grasp tool0 z {z_grasp:.3f} "
          f"(fingertips {1000 * a.grasp_above_table:.0f} mm above table), approach {100 * a.pre:.0f} cm higher")

    results = []
    for k in todo:
        res = pick_one(n, a, k, cubes[k], z_grasp)
        results.append((k, res))
        print(f"=== cube {k}: {res}")
        if res not in ("done", "unreachable"):
            break                        # stopped or failed: do not go on to the next cube
    print("\nsummary:", ", ".join(f"cube {k} {r}" for k, r in results), "| robot stopped.")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
