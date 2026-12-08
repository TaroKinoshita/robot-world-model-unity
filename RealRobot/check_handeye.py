"""Independent check of an eye-on-base hand-eye calibration from the dumped samples.

Usage (Windows):  py -3.11 check_handeye.py handeye_samples_trial.json
- solves camera pose in base_link with all 5 OpenCV methods (Tsai = what easy_handeye2 uses by default)
- residual: for every sample, marker pose in tool0 = inv(base->tool0) * (base->camera) * (camera->marker).
  The marker is glued to the gripper, so this should be the SAME for all samples. Its spread is
  the calibration's consistency error (position mm, rotation deg).
- rotation diversity: how much the tool orientation varied between samples (more = better).
"""
import json
import sys

import cv2
import numpy as np


def T(p, q):
    x, y, z, w = q
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R, p
    return M


def ang(R):
    return np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))


def main():
    S = json.load(open(sys.argv[1]))
    # easy_handeye2 (eye_on_base) stores the robot sample already inverted:
    # lookup_transform(tool0, base_link) = pose of base_link in tool0 (see handeye_sampler.py).
    tool_base = [T(s["robot"]["p"], s["robot"]["q"]) for s in S]
    base_tool = [np.linalg.inv(M) for M in tool_base]   # pose of tool0 in base_link
    cam_marker = [T(s["tracking"]["p"], s["tracking"]["q"]) for s in S]
    print(f"{len(S)} samples")

    rel = [ang(base_tool[i][:3, :3].T @ base_tool[j][:3, :3]) for i in range(len(S)) for j in range(i + 1, len(S))]
    print(f"tool rotation between sample pairs: median {np.median(rel):.0f} deg, max {max(rel):.0f} deg")
    d = [np.linalg.norm(M[:3, 3]) for M in cam_marker]
    print(f"camera->marker distance: {min(d):.2f} - {max(d):.2f} m")

    methods = {"TSAI": cv2.CALIB_HAND_EYE_TSAI, "PARK": cv2.CALIB_HAND_EYE_PARK,
               "HORAUD": cv2.CALIB_HAND_EYE_HORAUD, "ANDREFF": cv2.CALIB_HAND_EYE_ANDREFF,
               "DANIILIDIS": cv2.CALIB_HAND_EYE_DANIILIDIS}
    res = {}
    for name, m in methods.items():
        R, t = cv2.calibrateHandEye([M[:3, :3] for M in tool_base], [M[:3, 3] for M in tool_base],
                                    [M[:3, :3] for M in cam_marker], [M[:3, 3] for M in cam_marker], method=m)
        X = np.eye(4)
        X[:3, :3], X[:3, 3] = R, t.ravel()
        res[name] = X
        tm = [np.linalg.inv(base_tool[i]) @ X @ cam_marker[i] for i in range(len(S))]
        P = np.array([M[:3, 3] for M in tm])
        pm = P.mean(0)
        perr = np.linalg.norm(P - pm, axis=1) * 1000
        Rm = tm[0][:3, :3]
        rerr = [ang(Rm.T @ M[:3, :3]) for M in tm]
        print(f"\n{name:10s} camera in base_link: xyz = {np.round(X[:3, 3], 4)} m, "
              f"dist {np.linalg.norm(X[:3, 3]):.3f} m")
        print(f"{'':10s} marker-in-tool spread: pos mean {perr.mean():.1f} mm / max {perr.max():.1f} mm, "
              f"rot max {max(rerr) - min(rerr):.2f} deg;  marker in tool0 = {np.round(pm * 1000, 1)} mm")
        if name == "TSAI":
            worst = np.argsort(perr)[::-1][:3]
            print(f"{'':10s} worst samples (index: mm): " + ", ".join(f"{i}: {perr[i]:.1f}" for i in worst))

    ref = res["TSAI"]
    print("\ndifference to TSAI:")
    for name, X in res.items():
        print(f"  {name:10s} {np.linalg.norm(X[:3, 3] - ref[:3, 3]) * 1000:6.1f} mm  "
              f"{ang(ref[:3, :3].T @ X[:3, :3]):5.2f} deg")


if __name__ == "__main__":
    main()
