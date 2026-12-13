#!/usr/bin/env python3
"""DRY RUN of a top-down cube pick: plans with MoveIt and checks safety. It NEVER executes.

Run in WSL against MoveIt on MOCK hardware (virtual robot):
    ros2 launch ur_robot_driver ur_control.launch.py ur_type:=ur5e robot_ip:=0.0.0.0 use_mock_hardware:=true launch_rviz:=false
    ros2 launch ur_moveit_config ur_moveit.launch.py ur_type:=ur5e launch_rviz:=false
    python3 pick_cube_dryrun.py --cubes cubes_latest_red.json

For every detected cube it plans
    start -> PRE (15 cm above) -> straight down to GRASP -> (close gripper) -> straight up to LIFT
and checks:  IK exists, straight-line paths are complete, no collision with the two tables /
camera (the gripper is attached to tool0 as a cylinder because the URDF has no gripper),
fingertips never below table + margin, no big joint flips on the straight-line parts.

Numbers (measured 12/08 - 12/11, see Docs/real_robot):
  work-table top  z = +0.012 m in base_link (fingertip touch: tool0 z 0.180, tool0->fingertip 0.168)
  tool0 -> fingertip 0.168 m (+-0.005), cube 27-28 mm
"""
import argparse
import json
import math
import os

import numpy as np
import rclpy
from geometry_msgs.msg import Pose, PoseStamped
from moveit_msgs.msg import (AttachedCollisionObject, CollisionObject, Constraints,
                             JointConstraint, MotionPlanRequest, PlanningScene, PlanningSceneWorld,
                             RobotState)
from moveit_msgs.srv import ApplyPlanningScene, GetCartesianPath, GetMotionPlan, GetPositionIK
from rclpy.node import Node
from sensor_msgs.msg import JointState
from shape_msgs.msg import SolidPrimitive

JOINTS = ["shoulder_pan_joint", "shoulder_lift_joint", "elbow_joint",
          "wrist_1_joint", "wrist_2_joint", "wrist_3_joint"]
TABLE_Z = 0.012          # work-table top in base_link
FINGER = 0.168           # tool0 -> fingertip
GRIPPER_W = 0.15         # collision box of the gripper body, square [m] (conservative)
TIP_W = 0.13             # fingertip part when open: 88 mm gap + 2 fingers (~20 mm each, NOT yet measured)
TIP_H = 0.05             # height of the fingertip part [m]
BASE_H, BASE_R = 0.06, 0.045   # coupling + gripper base near the flange: cylinder (height, radius) [m]
CUBE = 0.0275            # detected cubes, edge [m]
CUBE_PAD = 0.010         # safety margin around the other cubes in the planning scene [m]
# a real joint configuration read from the robot on 2026-12-10 22:44 (driver log), used as start
START = [1.1215, -1.1612, -1.7741, -1.4840, -1.5520, -3.3962]


def box(name, frame, size, xyz):
    o = CollisionObject()
    o.header.frame_id, o.id, o.operation = frame, name, CollisionObject.ADD
    o.pose.orientation.w = 1.0           # object pose = identity (default all-zero quaternion is invalid)
    p = SolidPrimitive(type=SolidPrimitive.BOX, dimensions=list(size))
    ps = Pose()
    ps.position.x, ps.position.y, ps.position.z = xyz
    ps.orientation.w = 1.0
    o.primitives.append(p)
    o.primitive_poses.append(ps)
    return o


def down_pose(x, y, z, yaw):
    # tool0 z pointing straight down (rotation 180 deg about x), then yaw about base z
    p = Pose()
    p.position.x, p.position.y, p.position.z = x, y, z
    h = yaw / 2
    # q = q_yaw(z) * q_x(180):  q_x(180) = (1,0,0,0)
    p.orientation.x, p.orientation.y = math.cos(h), math.sin(h)
    p.orientation.z, p.orientation.w = 0.0, 0.0
    return p


class Planner(Node):
    def __init__(self):
        super().__init__("pick_cube_dryrun")
        self.ik = self.create_client(GetPositionIK, "/compute_ik")
        self.cart = self.create_client(GetCartesianPath, "/compute_cartesian_path")
        self.plan = self.create_client(GetMotionPlan, "/plan_kinematic_path")
        self.scene = self.create_client(ApplyPlanningScene, "/apply_planning_scene")
        for c in (self.ik, self.cart, self.plan, self.scene):
            if not c.wait_for_service(timeout_sec=30):
                raise RuntimeError(f"MoveIt service {c.srv_name} not available")

    def call(self, cli, req):
        f = cli.call_async(req)
        rclpy.spin_until_future_complete(self, f, timeout_sec=30)
        return f.result()

    def state(self, q):
        rs = RobotState()
        rs.joint_state = JointState(name=JOINTS, position=list(q))
        # is_diff = True: only change the joint angles. With False MoveIt REPLACES the whole robot
        # state, including attached objects -> the gripper box silently disappears from collision
        # checking (found 2026-12-13: fingertips 40 mm inside the table were reported "valid").
        rs.is_diff = True
        return rs

    def setup_scene(self):
        ps = PlanningScene(is_diff=True)
        ps.world.collision_objects = [
            # work table in front of the robot, top at TABLE_Z
            box("work_table", "base_link", (1.4, 0.75, 0.05), (0.0, -0.80, TABLE_Z - 0.025)),
            # base table, top 5 mm below base_link so the base itself does not touch it
            box("base_table", "base_link", (0.9, 0.5, 0.05), (0.0, 0.05, -0.005 - 0.025)),
            # camera (+ margin) at the calibrated position
            box("camera", "base_link", (0.20, 0.15, 0.15), (-0.043, -1.694, 0.351)),
        ]
        # gripper is not in the URDF: attach boxes 0..FINGER below tool0. Square boxes, so they do not
        # need to know how the gripper is rotated on the flange (the 2F-85 is narrow the other way).
        g = AttachedCollisionObject()
        g.link_name = "tool0"
        g.object.header.frame_id, g.object.id, g.object.operation = "tool0", "gripper", CollisionObject.ADD
        g.object.pose.orientation.w = 1.0
        # two boxes: body (upper part) GRIPPER_W square, fingertips (lowest TIP_H) TIP_W square.
        # Only the fingertips reach cube height (cube 27.5 mm, fingertips stop 10 mm above the table).
        # near the flange the 2F-85 is a round coupling + base (~85 mm): model it as a cylinder,
        # otherwise a square 15 cm box hits the forearm whenever the wrist turns (too pessimistic).
        cp = Pose()
        cp.position.z = BASE_H / 2
        cp.orientation.w = 1.0
        g.object.primitives.append(SolidPrimitive(type=SolidPrimitive.CYLINDER, dimensions=[BASE_H, BASE_R]))
        g.object.primitive_poses.append(cp)
        for w, z0, z1 in ((GRIPPER_W, BASE_H, FINGER - TIP_H), (TIP_W, FINGER - TIP_H, FINGER)):
            g.object.primitives.append(SolidPrimitive(type=SolidPrimitive.BOX, dimensions=[w, w, z1 - z0]))
            gp = Pose()
            gp.position.z = (z0 + z1) / 2
            gp.orientation.w = 1.0
            g.object.primitive_poses.append(gp)
        g.touch_links = ["tool0", "flange", "wrist_3_link"]
        ps.robot_state.attached_collision_objects = [g]
        ps.robot_state.is_diff = True
        r = self.call(self.scene, ApplyPlanningScene.Request(scene=ps))
        return bool(r and r.success)

    def set_cubes(self, cubes, skip=None):
        """put the detected cubes (except `skip`, the one being picked) in the scene as obstacles"""
        # remove the one being picked AND any cube left in MoveIt by an earlier run (cube_N for N not in
        # this layout), one object per call because removing a missing object may fail the whole call
        for i in [skip] + list(range(len(cubes), 20)):
            if i is None:
                continue
            rm = CollisionObject(id=f"cube_{i}", operation=CollisionObject.REMOVE)
            rm.header.frame_id = "base_link"
            self.call(self.scene, ApplyPlanningScene.Request(scene=PlanningScene(
                is_diff=True, world=PlanningSceneWorld(collision_objects=[rm]))))
        w = CUBE + 2 * CUBE_PAD          # 1 cm safety margin: detection is +-3 mm, MoveIt accepts 0 mm gaps
        objs = [box(f"cube_{i}", "base_link", (w, w, CUBE + CUBE_PAD), (c["x"], c["y"], TABLE_Z + (CUBE + CUBE_PAD) / 2))
                for i, c in enumerate(cubes) if i != skip]
        r = self.call(self.scene, ApplyPlanningScene.Request(scene=PlanningScene(
            is_diff=True, world=PlanningSceneWorld(collision_objects=objs))))
        return bool(r and r.success)

    def solve_ik(self, pose, seed):
        req = GetPositionIK.Request()
        req.ik_request.group_name = "ur_manipulator"
        req.ik_request.robot_state = self.state(seed)
        req.ik_request.avoid_collisions = True
        req.ik_request.pose_stamped = PoseStamped(pose=pose)
        req.ik_request.pose_stamped.header.frame_id = "base_link"
        req.ik_request.ik_link_name = "tool0"
        req.ik_request.timeout.sec = 1
        r = self.call(self.ik, req)
        if r is None or r.error_code.val != 1:
            return None
        d = dict(zip(r.solution.joint_state.name, r.solution.joint_state.position))
        return [d[j] for j in JOINTS]

    def straight(self, q0, poses):
        req = GetCartesianPath.Request()
        req.header.frame_id = "base_link"
        req.start_state = self.state(q0)
        req.group_name = "ur_manipulator"
        req.link_name = "tool0"
        req.waypoints = poses
        req.max_step = 0.005
        req.avoid_collisions = True
        r = self.call(self.cart, req)
        if r is None:
            return 0.0, []
        return r.fraction, [list(p.positions) for p in r.solution.joint_trajectory.points]

    def joint_plan(self, q0, q1):
        req = GetMotionPlan.Request()
        m: MotionPlanRequest = req.motion_plan_request
        m.group_name = "ur_manipulator"
        m.start_state = self.state(q0)
        m.num_planning_attempts, m.allowed_planning_time = 5, 5.0
        m.max_velocity_scaling_factor = m.max_acceleration_scaling_factor = 0.1
        c = Constraints()
        for j, v in zip(JOINTS, q1):
            c.joint_constraints.append(JointConstraint(joint_name=j, position=v, tolerance_above=1e-3,
                                                       tolerance_below=1e-3, weight=1.0))
        m.goal_constraints.append(c)
        r = self.call(self.plan, req)
        if r is None or r.motion_plan_response.error_code.val != 1:
            return None
        t = r.motion_plan_response.trajectory.joint_trajectory
        return t.points[-1].time_from_start.sec + t.points[-1].time_from_start.nanosec * 1e-9, len(t.points)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cubes", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "cubes_latest_red.json"))
    ap.add_argument("--grasp-above-table", type=float, default=0.010,
                    help="fingertips this far above the table top at the grasp [m]")
    ap.add_argument("--pre", type=float, default=0.15, help="approach height above the grasp [m]")
    ap.add_argument("--min-margin", type=float, default=0.008,
                    help="fingertips must stay at least this far above the table [m]")
    a = ap.parse_args()

    data = json.load(open(a.cubes))
    rclpy.init()
    n = Planner()
    print("planning scene (tables, camera, gripper cylinder):", "OK" if n.setup_scene() else "FAILED")
    z_grasp = TABLE_Z + a.grasp_above_table + FINGER
    print(f"cubes from {a.cubes} ({data['time']}); tool0 z at grasp {z_grasp:.3f}, "
          f"fingertips {1000 * a.grasp_above_table:.0f} mm above the table")
    report = []
    for i, c in enumerate(data["cubes"]):
        x, y = c["x"], c["y"]
        best = None
        for yaw_deg in (0, 90, -90, 180, 45, -45):         # a square cube: any of these is a grasp
            yaw = math.radians(yaw_deg)
            q_pre = n.solve_ik(down_pose(x, y, z_grasp + a.pre, yaw), START)
            if q_pre is None:
                continue
            fr_down, tr_down = n.straight(q_pre, [down_pose(x, y, z_grasp, yaw)])
            if fr_down < 0.999:
                continue
            fr_up, tr_up = n.straight(tr_down[-1], [down_pose(x, y, z_grasp + a.pre, yaw)])
            jp = n.joint_plan(START, q_pre)
            # MoveIt returns a few time-parameterised points, so per-point steps are not meaningful.
            # A configuration flip shows up as a joint travelling much further than it needs to:
            # check the total travel of every joint on the down + up straight lines.
            seg = np.array(tr_down + tr_up)
            jump = float(np.max(np.sum(np.abs(np.diff(seg, axis=0)), axis=0)) / 2)
            best = dict(yaw=yaw_deg, q_pre=q_pre, q_grasp=tr_down[-1], n_down=len(tr_down), tr_down=tr_down, down=fr_down, up=fr_up,
                        joint_plan=jp, max_joint_step_deg=math.degrees(jump))   # = largest joint travel, down (= up)
            break
        ok = best is not None and best["up"] > 0.999 and best["joint_plan"] is not None \
            and best["max_joint_step_deg"] < 30 and (z_grasp - FINGER - TABLE_Z) >= a.min_margin
        line = f"cube {i}: ({x:+.3f},{y:+.3f})  "
        if best is None:
            line += "NOT REACHABLE top-down (no IK or straight descent blocked)"
        else:
            jp = best["joint_plan"]
            line += (f"yaw {best['yaw']:+d}  descent {100 * best['down']:.0f}%  lift {100 * best['up']:.0f}%  "
                     f"largest joint travel {best['max_joint_step_deg']:.0f} deg  "
                     + (f"start->pre plan {jp[0]:.1f} s at 10% speed" if jp else "start->pre plan FAILED"))
        print(("OK   " if ok else "NG   ") + line)
        report.append({"cube": c, "ok": bool(ok), "plan": best})
    out = os.path.splitext(a.cubes)[0] + "_dryrun.json"
    json.dump(report, open(out, "w"), indent=1)
    print("saved", out, "- nothing was executed")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
