# Real robot setup measurements — 2026-12-08

Robot: UR5e (PolyScope 5.25.2), IP 192.168.1.118, PC 192.168.1.10/24 via USB-C Ethernet (Realtek).
All motions by hand (freedrive). No motion commands were sent from the PC.

## Gripper
- Label: "2F Adaptive Gripper 2019 S/N C-40843" (Robotiq).
- Model: **2F-85** (judged from length; 2F-140 would be ~23 cm). The simulation uses 2F-140 → mismatch to handle.
- tool0 → fingertip (closed), tape measure: **16.8 ± 0.5 cm**
  (tool0 z 54.9 cm − tip-to-base-table 38.15 cm, tool pointing down).
- Manual: max height with coupling 162.8 mm (2F-85), 232.8 mm (2F-140).

## Robot kinematics calibration
- Extracted with `ur_calibration` (read-only) → `RealRobot/ur5e_calibration.yaml`
  (WSL: `/home/taro/ur_calib/ur5e_calibration.yaml`), hash `calib_2387592005753657907`.
- Driver must be launched with
  `kinematics_params_file:=/home/taro/ur_calib/ur5e_calibration.yaml` ("Calibration checked successfully").

## Work table (where objects are placed) — touch measurement
The work table is a separate table in front of the robot base (base table is too small),
so its height differs from the base mounting surface.
Method: freedrive, tool pointing down, fingertip lightly touching the table; read `base_link → tool0`.

| # | x [m] | y [m] | tool0 z [m] | tool tilt |
|---|---|---|---|---|
| 1 | 0.171 | -0.610 | 0.180 | 2.7° |
| 2 | -0.220 | -0.589 | 0.180 | 1.2° |
| 3 | -0.042 | -0.597 | 0.181 | 1.5° |
| 4 | -0.006 | -0.786 | 0.180 | 3.9° |

- Point 3 = closest reachable point with the tool pointing down; point 4 = farthest reachable (centre).
  About 15 cm of table remains unreachable on each side (near the base and at the far end) → height not measured there.
- All 4 points within 1 mm (39 cm left-right, 19 cm front-back) → table top is flat and level: **tool0 z at contact = 0.180 m**.
- **Safety limit (tool pointing down): tool0 z ≥ 0.180 m + margin** (e.g. 5 cm → 0.23 m).
  This uses the direct touch value, so it does not depend on the gripper length.
- Table top relative to base_link ≈ 0.180 − 0.168 ≈ **+1.2 cm** (depends on gripper length ± 0.5 cm).
- Earlier tape estimate "neighbour table 1.6 cm lower" is superseded by the touch measurement.

## Camera / marker
- Camera: RealSense D455 (fixed), 1280x720, fx 642.7 fy 641.4 cx 641.8 cy 361.3, USB 3.2.
  The spare D435i + its cable gave a USB connect/disconnect loop → not used.
- Marker: ARUCO_ORIGINAL id 582, current 61.5 mm (measured 61–62 mm), on the gripper body (not the fingertip).
  At 145 cm, dist error ≈ 5 % (142 vs 134.5–135 cm at 135 cm) → larger marker (120 mm, `RealRobot/marker_582_large.pdf`) ordered.
- Bridge: `win_aruco_bridge.py` (Windows) → `wsl_tf_bridge.py` (WSL) → tf
  `camera_color_optical_frame → aruco_marker_frame` confirmed in ROS (reproj 0.14 px).

## Trial hand-eye calibration (61.5 mm marker) — not for use
- easy_handeye2 `name:=ur5e_d455_trial`, 22 samples, freedrive. Samples dumped to
  `RealRobot/handeye_samples_trial.json` (`dump_handeye_samples.py`), checked with `RealRobot/check_handeye.py`.
  Note: for eye_on_base, easy_handeye2 stores the robot sample as tool0→base_link (inverted).
- Samples 8, 11, 17: tool rotation vs marker rotation mismatch 20–35° (others 1–4°) → marker pose flip
  (square-marker ambiguity). Removed → 19 samples.
- Result (Tsai, 19 samples): camera in base_link = (-0.060, -1.774, 0.327) m. Tsai/Park/Horaud agree within 3 mm / 0.3°.
  Consistency (marker-in-tool spread): mean 24 mm, max 58 mm → too large.

| check | measured (tape) | calibration | diff |
|---|---|---|---|
| base centre → camera, front-back (horizontal) | 169.5 cm (± few cm) | 177.4 cm | +8 cm (~5 %) |
| camera height above base table (colour lens) | 33 cm | 32.7 cm | 0.3 cm |
| gripper axis → marker (lateral) | 5–5.5 cm | 8.0 cm | ~+3 cm |

- Height matches; only the camera-depth direction is off → error is in the marker depth (distance), not in the frames.
- Marker re-measured: 61.0 × 61.0 mm (was 61.5) → only 0.8 %, not the cause of the 5 %. Bridge now runs with `--marker-mm 61.0`.
- Next: when the 120 mm marker arrives, hold it at 60 / 100 / 150 cm before mounting and compare `dist` with tape
  (error proportional to distance → camera/intrinsics; only far → small marker).
- The ~5 % matches the earlier distance check (preview 142 cm vs tape 135 cm): marker distances come out 5 % too long
  (marker size value and/or small marker far away). → final calibration with the 120 mm marker; re-measure marker size.
- Target for the final calibration: both checks within 1–2 cm.
- Since then: `win_aruco_bridge.py` rejects ambiguous poses (IPPE 2nd/1st solution error ratio < 3, `--min-ratio`);
  `wsl_tf_bridge.py` averages the last 1 s (`--window`) and republishes at 100 Hz while fresh.

## Safety rules (supervisor Rekha)
- Before moving the robot from the PC: check the motion in simulation first, measure gripper-to-table distance.
- Never press play on `external_control` during calibration.
