#!/usr/bin/env python3
"""Run ONE Unity Task-1 candidate (planned_trajectory.csv) on the UR5e, or help place objects.

SAFETY (same machinery as pick_cube.py)
  * --mode mock (default) refuses unless the MOCK driver runs; --mode real only after Taro says "動かして".
  * Before anything moves the plan is checked, with no motion:
      - Unity -> robot conversion: forward kinematics must reproduce Unity's TCP within 2 mm
      - gripper: the plan's TCP offset must be the 2F-85 one (else the hand pushes ~4 cm too high)
      - fingertips never below the work table + 5 mm (FK, every 50 Hz point)
      - MoveIt collision check (table, robot table, camera, gripper) every 5th point.
        The cylinder is NOT in MoveIt: one arm configuration is meant to touch it.
      - joint speeds within the UR limits at the chosen --time-scale
  * Two motions, each printed and confirmed with 'y': (1) to the plan's start pose (MoveIt, 10 %),
    (2) the Unity plan itself. --stop-after start stops after (1).
  * Executed joint angles are recorded (executed.csv) for the comparison with the prediction.

Placing objects (no motion, Taro moves the arm by hand in freedrive):
    python3 run_plan.py --guide 0.0,-0.60          # live "fingertip -> target" distance in mm

Run:
    python3 run_plan.py --cand <Episodes/.../scene_XXXX/candidates/cNNN>                 # mock
    python3 run_plan.py --cand <...> --mode real --stop-after start                      # real, start pose only
    python3 run_plan.py --cand <...> --mode real --record runs/pair0_down_1             # real, whole plan
"""
import argparse
import csv
import math
import json
import os
import time

import numpy as np
import rclpy
from geometry_msgs.msg import Point, Pose
from moveit_msgs.msg import AttachedCollisionObject, CollisionObject, PlanningScene, RobotTrajectory
from moveit_msgs.srv import ApplyPlanningScene, GetPositionFK, GetStateValidity
from shape_msgs.msg import Mesh, MeshTriangle
from builtin_interfaces.msg import Duration
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from pick_cube import Picker
from pick_cube_dryrun import JOINTS, TABLE_Z
import unity_plan as U

FINGER = U.TIP_2F85                # tool0 -> fingertip during the push

# UR5e joint speed limits [rad/s] (shoulder/elbow 180 deg/s, wrists 180 deg/s); we stay far below
VMAX = np.radians([180, 180, 180, 180, 180, 180])


class Runner(Picker):
    def __init__(self, mode):
        super().__init__(mode, "step")
        self.fk_cli = self.create_client(GetPositionFK, "/compute_fk")
        self.valid_cli = self.create_client(GetStateValidity, "/check_state_validity")
        self.rec = None

    def _js(self, m):
        super()._js(m)
        if self.rec is not None and self.js:
            self.rec.append([time.time()] + list(self.js))

    def fk_tool0(self, q):
        req = GetPositionFK.Request()
        req.header.frame_id = "base_link"
        req.fk_link_names = ["tool0"]
        req.robot_state = self.state(q)
        r = self.call(self.fk_cli, req)
        p = r.pose_stamped[0].pose
        x, y, z, w = p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w
        zax = np.array([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)])
        return np.array([p.position.x, p.position.y, p.position.z]), zax

    def setup_scene(self):
        """pick_cube's scene, but with the real 2F-85 shape (pick_cube.py keeps its checked box model):
        the robotiq_description collision meshes, fingers at the push opening (U.PUSH_RAD), mounted on
        tool0 as in Unity. Same geometry as the gripper the Unity plan was made with."""
        if not super().setup_scene():
            return False
        g = AttachedCollisionObject()
        g.link_name = "tool0"
        g.object.header.frame_id, g.object.id, g.object.operation = "tool0", "gripper", CollisionObject.ADD
        g.object.pose.orientation.w = 1.0
        for _, v, t in U.gripper_meshes():
            m = Mesh()
            m.vertices = [Point(x=float(x), y=float(y), z=float(z)) for x, y, z in v]
            m.triangles = [MeshTriangle(vertex_indices=[int(i) for i in tri]) for tri in t]
            g.object.meshes.append(m)
            p = Pose()
            p.orientation.w = 1.0
            g.object.mesh_poses.append(p)
        g.touch_links = ["tool0", "flange", "wrist_3_link"]
        ps = PlanningScene(is_diff=True)
        ps.robot_state.attached_collision_objects = [g]
        ps.robot_state.is_diff = True
        r = self.call(self.scene, ApplyPlanningScene.Request(scene=ps))
        return bool(r and r.success)

    def add_obstacles(self, layout_file, with_box=True):
        """cylinder (and box) of a lab layout as MoveIt obstacles, 2 cm bigger: only for the moves to
        and from the start pose. The push itself is checked without them (it hits on purpose)."""
        import json
        from shape_msgs.msg import SolidPrimitive
        Lj = json.load(open(layout_file))
        objs = []
        def obj(name, prim, dims, x, y, z):
            o = CollisionObject()
            o.header.frame_id, o.id, o.operation = "base_link", name, CollisionObject.ADD
            sp = SolidPrimitive(type=prim, dimensions=dims)
            p = Pose(); p.position.x, p.position.y, p.position.z = float(x), float(y), float(z); p.orientation.w = 1.0
            o.primitives.append(sp); o.primitive_poses.append(p)
            objs.append(o)
        from pick_cube_dryrun import TABLE_Z
        if "cylinder_center" in Lj:
            obj("lab_cylinder", SolidPrimitive.CYLINDER, [0.42, 0.068], *Lj["cylinder_center"], TABLE_Z + 0.21)
        if with_box:
            obj("lab_box", SolidPrimitive.BOX, [0.12, 0.12, 0.10], *Lj["cube_center"], TABLE_Z + 0.05)
        ps = PlanningScene(is_diff=True)
        ps.world.collision_objects = objs
        r = self.call(self.scene, ApplyPlanningScene.Request(scene=ps))
        return bool(r and r.success)

    def remove_obstacles(self):
        objs = []
        for i in ("lab_cylinder", "lab_box"):
            o = CollisionObject(); o.header.frame_id, o.id, o.operation = "base_link", i, CollisionObject.REMOVE
            objs.append(o)
        ps = PlanningScene(is_diff=True)
        ps.world.collision_objects = objs
        self.call(self.scene, ApplyPlanningScene.Request(scene=ps))

    def valid(self, q):
        req = GetStateValidity.Request()
        req.robot_state, req.group_name = self.state(q), "ur_manipulator"
        r = self.call(self.valid_cli, req)
        return r is not None and r.valid, ([f"{c.contact_body_1}-{c.contact_body_2}" for c in r.contacts] if r else [])


def build_traj(q, t, scale):
    """50 Hz Unity points -> JointTrajectory, time stretched by `scale` (2 = half speed)."""
    tt = (t - t[0]) * scale
    v = np.gradient(q, tt, axis=0)
    v[0] = v[-1] = 0.0
    jt = JointTrajectory(joint_names=JOINTS)
    for qi, vi, ti in zip(q, v, tt):
        jt.points.append(JointTrajectoryPoint(positions=list(qi), velocities=list(vi),
                                              time_from_start=Duration(sec=int(ti), nanosec=int((ti % 1) * 1e9))))
    return RobotTrajectory(joint_trajectory=jt), float(np.abs(v).max(axis=0).max()), np.abs(v).max(axis=0)


def check(n, plan, q, a):
    """all checks, no motion. Returns list of problems (empty = OK)."""
    bad = []
    err, off = U.check_plan(plan)
    print(f"conversion: FK vs Unity TCP max error {1000 * err:.2f} mm (base turn {math.degrees(U.BASE_TURN):+.0f} deg)")
    if err > 0.002:
        bad.append(f"Unity->robot conversion error {1000 * err:.1f} mm > 2 mm")
    print(f"gripper: plan TCP is {100 * off:.1f} cm from tool0 (2F-85 pad centre at the push opening {100 * U.TCP_2F85:.1f} cm)")
    if abs(off - U.TCP_2F85) > 0.005:
        msg = f"plan made for another gripper (TCP {100 * off:.1f} cm, 2F-85 {100 * U.TCP_2F85:.1f} cm): the hand would push {100 * (off - U.TCP_2F85):+.1f} cm off height"
        if a.allow_gripper_mismatch and a.mode == "mock":
            print("    WARNING (allowed in mock only): " + msg)
        else:
            bad.append(msg)
    pos, ax = U.fk_tool(q)
    tip_z = (pos + FINGER * ax)[:, 2]          # tool z points from the flange towards the fingers
    print(f"fingertips: lowest {1000 * (tip_z.min() - TABLE_Z):.0f} mm above the work table (nominal kinematics)")
    if tip_z.min() < TABLE_Z + 0.005:
        bad.append("fingertips come within 5 mm of the table")
    nbad = 0
    for i in range(0, len(q), 5):
        ok, cs = n.valid(q[i])
        if not ok:
            nbad += 1
            if nbad <= 3:
                print(f"    collision at point {i} ({plan['phase'][i]}): {cs}")
    print(f"MoveIt collision check: {len(range(0, len(q), 5)) - nbad}/{len(range(0, len(q), 5))} points free (cylinder not included)")
    if nbad:
        bad.append(f"{nbad} points collide with table/robot table/camera")
    return bad


def tip_now(n):
    """Fingertip point (gripper fully closed: the two tips meet on the tool axis) from the joint states."""
    p, ax = n.fk_tool0(n.current())
    return p + U.TIP_CLOSED * ax, ax


def guide(n, xy):
    tx, ty = xy
    print(f"guide: CLOSE the gripper, then move the fingertips (freedrive) over ({tx:+.3f}, {ty:+.3f}) base_link. "
          "Ctrl-C to quit. Nothing moves.")
    try:
        while True:
            tip, ax = tip_now(n)
            print(f"\r  move x {1000 * (tx - tip[0]):+6.1f} mm   y {1000 * (ty - tip[1]):+6.1f} mm   "
                  f"(tip {1000 * (tip[2] - TABLE_Z):5.0f} mm above table, tool tilt {math.degrees(math.acos(min(1, -ax[2]))):4.1f} deg)   ",
                  end="", flush=True)
            time.sleep(0.2)
    except KeyboardInterrupt:
        print()


def circle3(p):
    """Centre and radius of the circle through 3 points (x, y)."""
    (x1, y1), (x2, y2), (x3, y3) = p
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    return np.array([ux, uy]), math.hypot(x1 - ux, y1 - uy)


def measure(n, layout, out_dir):
    """Backup: measure the real cube and cylinder with the fingertip (freedrive), for rebuilding the Unity scene.
    Cube: two corners of the SAME bottom edge (on the table). Cylinder: three points on its bottom rim."""
    L = json.load(open(layout, encoding="utf-8")) if layout else {}
    print("measure: CLOSE the gripper. Put the fingertip on each point (freedrive), then press Enter. Nothing moves.")

    def grab(what):
        input(f"  {what}: put the fingertip there, press Enter ")
        tip, ax = tip_now(n)
        print(f"    ({tip[0]:+.4f}, {tip[1]:+.4f})  {1000 * (tip[2] - TABLE_Z):.0f} mm above table, tilt {math.degrees(math.acos(min(1, -ax[2]))):.1f} deg")
        return tip[:2]

    out = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "layout": layout, "seed": L.get("seed"), "scene": L.get("scene"),
           "source": "fingertip (run_plan.py --measure)"}
    a, b = grab("cube corner 1"), grab("cube corner 2 (same bottom edge as corner 1)")
    e = b - a
    edge = np.linalg.norm(e)
    nrm = np.array([-e[1], e[0]]) / edge
    # the cube is on the side of the edge away from the robot base? ask, no guessing
    side = input("  is the cube to the LEFT of the line corner 1 -> corner 2 (seen from above, robot base up)? [y/n] ").strip().lower()
    c = (a + b) / 2 + (nrm if side == "y" else -nrm) * 0.040
    yaw = math.atan2(e[1], e[0]) % (math.pi / 2)
    out.update(cube_center=c.tolist(), cube_yaw_base_rad_mod90=yaw, cube_edge_measured_m=edge,
               cube_center_unity_xz=[-c[0], -c[1]])
    msg = f"  cube centre ({c[0]:+.4f}, {c[1]:+.4f}), edge {1000 * edge:.1f} mm (should be 80)"
    if "cube_center" in L:
        d = 1000 * (c - np.array(L["cube_center"]))
        msg += f", diff to plan {d[0]:+.1f}, {d[1]:+.1f} mm"
    print(msg)
    if input("  measure the cylinder? [y/n] ").strip().lower() == "y":
        cc, r = circle3([grab(f"cylinder rim point {k + 1}") for k in range(3)])
        out.update(cylinder_center=cc.tolist(), cylinder_radius_measured_m=r, cylinder_center_unity_xz=[-cc[0], -cc[1]])
        msg = f"  cylinder centre ({cc[0]:+.4f}, {cc[1]:+.4f}), radius {1000 * r:.1f} mm (should be 48)"
        if "cylinder_center" in L:
            d = 1000 * (cc - np.array(L["cylinder_center"]))
            msg += f", diff to plan {d[0]:+.1f}, {d[1]:+.1f} mm"
        print(msg)
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, f"seed_{L.get('seed', 'unknown')}.json")
    json.dump(out, open(p, "w"), indent=1)
    print("  ->", p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand", help="Unity candidate folder (has planned_trajectory.csv)")
    ap.add_argument("--mode", choices=["mock", "real"], default="mock")
    ap.add_argument("--time-scale", type=float, default=1.0, help=">1 = slower than Unity (the pendant slider scales again)")
    ap.add_argument("--stop-after", choices=["check", "start", "none"], default="none")
    ap.add_argument("--record", help="folder for executed.csv")
    ap.add_argument("--gripper", choices=["socket", "ros"], default="socket",
                    help="real: socket = Robotiq URCap socket 192.168.1.118:63352 (works, lab 12-14); ros = robotiq ROS driver")
    ap.add_argument("--push-pos", type=int, default=66,
                    help="socket gripper position for the push opening (0 open .. 255 closed); 66 = 63 mm measured (lab 12-14). "
                         "Check with a ruler that the pads are 63 mm apart (gripper_push_test.py)")
    ap.add_argument("--return-start", action="store_true", help="after the push, back to the start pose (avoiding the cylinder)")
    ap.add_argument("--yes", action="store_true", help="real: no y prompts (operator at the e-stop)")
    ap.add_argument("--allow-gripper-mismatch", action="store_true", help="mock only: run a 2F-140 plan anyway")
    ap.add_argument("--guide", help="x,y in base_link: freedrive placement helper (no motion)")
    ap.add_argument("--measure", action="store_true", help="backup: measure the real cube/cylinder with the fingertip (no motion)")
    ap.add_argument("--layout", help="with --measure: layout_XX.json from make_templates.py (seed, planned positions)")
    ap.add_argument("--measure-out", default="../Episodes/_measured")
    a = ap.parse_args()

    rclpy.init()
    n = Runner(a.mode)
    if a.yes:
        n.confirm_mode = "cube"     # no y prompts (Taro authorized the whole run; checks still refuse bad plans)
    n.fk_cli.wait_for_service(timeout_sec=30)
    if a.guide:
        guide(n, [float(v) for v in a.guide.split(",")])
        rclpy.shutdown()
        return
    if a.measure:
        measure(n, a.layout, a.measure_out)
        rclpy.shutdown()
        return
    if not a.cand:
        raise SystemExit("--cand is needed (or --guide / --measure)")
    if a.mode == "mock" and not n.is_mock():
        raise SystemExit("REFUSED: --mode mock but the REAL UR driver is running.")
    if a.mode == "real" and n.is_mock():
        raise SystemExit("--mode real but only the mock driver is running.")
    print("mode:", a.mode, "| planning scene:", "OK" if n.setup_scene() else "FAILED")
    n.remove_obstacles()          # left from a previous run: the push itself is checked without them
    n.valid_cli.wait_for_service(timeout_sec=30)

    plan = U.load(a.cand)
    ep = plan["episode"]
    q = U.real_q(plan["q_unity"])
    traj, vmax, vj = build_traj(q, plan["t"], a.time_scale)
    print(f"plan: {a.cand}\n  branch {ep.get('spec', {}).get('branch')}, {len(q)} points, {plan['t'][-1] * a.time_scale:.1f} s, "
          f"max joint speed {math.degrees(vmax):.1f} deg/s (before the pendant slider)")
    bad = check(n, plan, q, a)
    if (vj > 0.5 * VMAX).any():
        bad.append(f"joint speed {math.degrees(vmax):.0f} deg/s > half the UR limit; use a larger --time-scale")
    if bad:
        print("REFUSED (nothing moved):\n  - " + "\n  - ".join(bad))
        rclpy.shutdown()
        raise SystemExit(2)
    print("checks: all OK")
    if a.stop_after == "check":
        rclpy.shutdown()
        return

    if a.layout and not a.measure:
        print("obstacles for the start move:", "OK" if n.add_obstacles(a.layout) else "FAILED")
    t0 = n.plan_to(n.current(), list(q[0]), 0.10)
    if t0 is None:
        raise SystemExit("cannot plan to the start pose")
    p = t0.joint_trajectory.points[-1].time_from_start
    if not n.confirm(f"ARM to the plan's START pose (joint move, 10 %, {p.sec + p.nanosec * 1e-9:.1f} s)"):
        raise SystemExit("stopped by operator. robot stopped.")
    if not n.run(t0):
        raise SystemExit("EXECUTION FAILED (start). robot stopped.")
    print("    done")
    n.remove_obstacles()          # the push touches them on purpose: not in the scene while it runs
    if a.stop_after == "start":
        print("stopped after 'start'. robot stopped.")
        rclpy.shutdown()
        return

    if not n.confirm(f"GRIPPER to the push opening ({U.PUSH_RAD} rad = pads 63 mm apart, as in Unity)"):
        raise SystemExit("stopped by operator. robot stopped.")
    if a.mode == "real" and a.gripper == "socket":
        from pick_all_auto import Gripper
        g = Gripper(print)
        pos, obj = g.move(a.push_pos)
        print(f"    gripper at {pos} (asked {a.push_pos}, OBJ {obj})")
        if abs(pos - a.push_pos) > 5:
            raise SystemExit("gripper did not reach the push opening. robot stopped.")
    elif not n.gripper(U.PUSH_RAD):
        raise SystemExit("gripper did not reach the push opening. robot stopped.")
    print("    done")

    if not n.confirm(f"RUN the Unity plan ({ep.get('spec', {}).get('branch')}): approach, push the box, lift "
                     f"({plan['t'][-1] * a.time_scale:.1f} s at slider 100 %)"):
        raise SystemExit("stopped by operator. robot stopped.")
    n.rec = []
    ok = n.run(traj)
    rec, n.rec = n.rec, None
    print("    done" if ok else "    EXECUTION FAILED / ABORTED (e.g. stop on the pendant, or contact)")
    if a.record:
        os.makedirs(a.record, exist_ok=True)
        with open(os.path.join(a.record, "executed.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["unix_time"] + JOINTS)
            w.writerows(rec)
        with open(os.path.join(a.record, "run.txt"), "w") as f:
            f.write(f"cand {a.cand}\nbranch {ep.get('spec', {}).get('branch')}\nmode {a.mode}\ntime_scale {a.time_scale}\nok {ok}\n")
        print(f"recorded {len(rec)} joint states -> {a.record}")
    if a.return_start and ok:
        if a.layout:
            n.add_obstacles(a.layout, with_box=False)      # the box has moved; keep only the cylinder
        tr = n.plan_to(n.current(), list(q[0]), 0.10)
        if tr is None:
            # after a push that hits the cylinder the arm ends inside its 2 cm zone: no plan can start
            # there. Lift straight up first (nothing is above the table), then plan around the cylinder.
            req = GetPositionFK.Request(); req.header.frame_id = "base_link"; req.fk_link_names = ["tool0"]
            req.robot_state = n.state(n.current())
            pose = n.call(n.fk_cli, req).pose_stamped[0].pose
            n.remove_obstacles()
            z0 = pose.position.z
            for lift in (0.40, 0.30, 0.20, 0.10):
                pose.position.z = z0 + lift
                tl = n.line_to(n.current(), pose, 0.05)
                if tl is not None:
                    break
            if tl is not None and n.confirm(f"ARM straight UP {100*lift:.0f} cm (away from the cylinder, 5 %)"):
                if not n.run(tl):
                    raise SystemExit("LIFT FAILED. robot stopped.")
                if a.layout:
                    n.add_obstacles(a.layout, with_box=False)
                tr = n.plan_to(n.current(), list(q[0]), 0.10)
        if tr is None:
            print("RETURN: no collision-free path back to the start pose (expected after a push that hits the cylinder).\n"
                  "        arm stays here. Take the cylinder away by hand; the next step starts from here.")
        elif n.confirm("ARM back to the start pose, around the cylinder (joint move, 10 %)"):
            print("    done" if n.run(tr) else "    RETURN FAILED. robot stopped.")
    print("robot stopped.")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
