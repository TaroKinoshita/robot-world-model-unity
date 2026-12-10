"""Windows side of the bridge: RealSense -> ArUco marker pose -> WSL (ROS 2).

Why: on this laptop the RealSense cannot be passed to WSL reliably (usbipd), but it
works fine on Windows. So the camera is read here, the marker pose is computed here
(OpenCV ArUco + solvePnP, the same idea as aruco_ros), and only the pose (7 numbers)
is sent to WSL, where wsl_tf_bridge.py publishes it as a ROS 2 tf for easy_handeye2.

Usage (PowerShell, normal user):
  py -3.11 win_aruco_bridge.py --marker-mm 60
  py -3.11 win_aruco_bridge.py --marker-mm 60 --marker-id 582 --dict ARUCO_ORIGINAL
Then in WSL:  python3 wsl_tf_bridge.py
Q in the camera window = quit.
"""
import argparse
import json
import socket
import time

import cv2
import numpy as np

DICTS = {"ARUCO_ORIGINAL": cv2.aruco.DICT_ARUCO_ORIGINAL,
         "ARUCO_MIP_36h12": cv2.aruco.DICT_ARUCO_MIP_36h12,
         "APRILTAG_36h11": cv2.aruco.DICT_APRILTAG_36h11,
         "4X4_50": cv2.aruco.DICT_4X4_50}


def rot_to_quat(R):
    """3x3 rotation matrix -> (x, y, z, w)."""
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w])
    return q / np.linalg.norm(q)


def marker_pose(img, det, K, dist, marker_m, marker_id):
    corners, ids, _ = det.detectMarkers(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    if ids is None or marker_id not in ids.flatten():
        return None
    c = corners[list(ids.flatten()).index(marker_id)].reshape(4, 2)
    s = marker_m / 2
    # marker frame: origin at centre, x right, y up, z out of the marker (same as aruco_ros)
    obj = np.array([[-s, s, 0], [s, s, 0], [s, -s, 0], [-s, -s, 0]], float)
    # A square marker has two possible poses (tilted towards / away from the camera).
    # IPPE returns both, best first. If the second fits almost as well, the pose is
    # ambiguous and may be "flipped" (this caused 3 bad samples in the trial calibration).
    # ratio = reprojection error of 2nd / 1st solution; large = unambiguous.
    n, rvecs, tvecs, errs = cv2.solvePnPGeneric(obj, c, K, dist, flags=cv2.SOLVEPNP_IPPE_SQUARE)
    if n == 0:
        return None
    rvec, tvec = rvecs[0], tvecs[0]
    proj = cv2.projectPoints(obj, rvec, tvec, K, dist)[0].reshape(4, 2)
    err = float(np.linalg.norm(proj - c, axis=1).mean())
    e = np.asarray(errs, float).ravel()
    ratio = float(e[1] / max(e[0], 1e-9)) if n > 1 else float("inf")
    # How different the two solutions are (deg). When the marker faces the camera almost
    # straight on, both solutions are nearly the same pose: a low ratio is then harmless.
    flip = 0.0
    if n > 1:
        R0, R1 = cv2.Rodrigues(rvecs[0])[0], cv2.Rodrigues(rvecs[1])[0]
        flip = float(np.degrees(np.arccos(np.clip((np.trace(R0.T @ R1) - 1) / 2, -1, 1))))
    return c, rvec, tvec, err, ratio, flip, list(zip(rvecs, tvecs))[:n]


def rot_deg(Ra, Rb):
    return float(np.degrees(np.arccos(np.clip((np.trace(Ra.T @ Rb) - 1) / 2, -1, 1))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--marker-mm", type=float, required=True, help="measured black square of the printed marker")
    ap.add_argument("--marker-id", type=int, default=582)
    ap.add_argument("--dict", default="ARUCO_ORIGINAL", choices=list(DICTS))
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--min-ratio", type=float, default=3.0,
                    help="skip frames whose 2nd IPPE solution fits nearly as well (ambiguous / flip risk)")
    ap.add_argument("--max-flip-deg", type=float, default=5.0,
                    help="...but only if the 2 solutions differ by more than this (deg); "
                         "facing the camera straight on they are almost the same and a flip is harmless")
    ap.add_argument("--track-deg", type=float, default=8.0,
                    help="ambiguous frame: use the solution within this many deg of the last trusted pose")
    ap.add_argument("--track-margin-deg", type=float, default=5.0,
                    help="...and the other solution is at least this many deg further away")
    ap.add_argument("--track-s", type=float, default=2.0, help="how long a trusted pose stays usable (s)")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    a = ap.parse_args()

    import pyrealsense2 as rs
    pipe = rs.pipeline()
    cfg = rs.config()
    cfg.enable_stream(rs.stream.color, a.width, a.height, rs.format.bgr8, 30)
    try:
        prof = pipe.start(cfg)
    except RuntimeError:
        cfg = rs.config()
        cfg.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
        prof = pipe.start(cfg)
    i = prof.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
    K = np.array([[i.fx, 0, i.ppx], [0, i.fy, i.ppy], [0, 0, 1]], float)
    dist = np.array(i.coeffs, float)
    print(f"camera {i.width}x{i.height}  fx={i.fx:.1f} fy={i.fy:.1f} cx={i.ppx:.1f} cy={i.ppy:.1f}")

    dp = cv2.aruco.DetectorParameters()
    # A: refine the corners to sub-pixel accuracy (sharper pose, less ambiguity)
    dp.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(DICTS[a.dict]), dp)
    # B: last trusted rotation and when it was set. An ambiguous frame is still sent if one
    # of its 2 solutions is close to it (<= --track-deg) and the other is clearly not.
    ref_R, ref_t = None, 0.0
    n_tracked = 0

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", a.port))
    srv.listen(1)
    srv.setblocking(False)
    client = None
    ratios, n_amb, amb_info, t_rep = [], 0, [], time.time()
    print(f"waiting for WSL on 127.0.0.1:{a.port}  (run: python3 wsl_tf_bridge.py)")

    try:
        while True:
            if client is None:
                try:
                    client, addr = srv.accept()
                    client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    print("WSL connected:", addr)
                except BlockingIOError:
                    pass

            if time.time() - t_rep > 5:
                if ratios or n_amb:
                    print(f"last 5 s: sent {len(ratios)} (of which tracked {n_tracked}), ambiguous (not sent) {n_amb}"
                          + (f", ratio median {np.median(ratios):.1f} min {min(ratios):.1f}" if ratios else "")
                          + (f"; ambiguous: ratio median {np.median([r for r, _ in amb_info]):.1f}, "
                             f"flip median {np.median([f for _, f in amb_info]):.0f} deg" if amb_info else ""))
                ratios, n_amb, amb_info, t_rep = [], 0, [], time.time()
                n_tracked = 0
            img = np.asanyarray(pipe.wait_for_frames().get_color_frame().get_data()).copy()
            res = marker_pose(img, det, K, dist, a.marker_mm / 1000, a.marker_id)
            view = img.copy()
            tracked = False
            if res is not None and res[4] < a.min_ratio and res[5] > a.max_flip_deg \
                    and ref_R is not None and time.time() - ref_t < a.track_s:
                d = [rot_deg(ref_R, cv2.Rodrigues(rv)[0]) for rv, _ in res[6]]
                k = int(np.argmin(d))
                if d[k] <= a.track_deg and d[1 - k] - d[k] >= a.track_margin_deg:
                    rv, tv = res[6][k]
                    pr = cv2.projectPoints(np.array([[-1, 1, 0], [1, 1, 0], [1, -1, 0], [-1, -1, 0]], float)
                                           * a.marker_mm / 2000, rv, tv, K, dist)[0].reshape(4, 2)
                    res = (res[0], rv, tv, float(np.linalg.norm(pr - res[0], axis=1).mean()), res[4], res[5], res[6])
                    tracked = True
            if res is not None and not tracked and res[4] < a.min_ratio and res[5] > a.max_flip_deg:
                c, rvec, tvec, err, ratio, flip, _ = res
                cv2.polylines(view, [c.astype(int)], True, (0, 165, 255), 2)
                txt, col = (f"AMBIGUOUS pose (ratio {ratio:.1f}, flip {flip:.0f} deg) - not sent, "
                            "change the tilt"), (0, 165, 255)
                n_amb += 1
                amb_info.append((ratio, flip))
            elif res is not None:
                c, rvec, tvec, err, ratio, flip, _ = res
                ref_R, ref_t = cv2.Rodrigues(rvec)[0], time.time()
                n_tracked += tracked
                cv2.drawFrameAxes(view, K, dist, rvec, tvec, a.marker_mm / 1000 * 0.7)
                cv2.polylines(view, [c.astype(int)], True, (0, 255, 0), 2)
                R = cv2.Rodrigues(rvec)[0]
                q = rot_to_quat(R)
                t = tvec.reshape(3)
                msg = {"t": time.time(), "p": t.tolist(), "q": q.tolist(), "err": err, "ratio": ratio}
                if client is not None:
                    try:
                        client.sendall((json.dumps(msg) + "\n").encode())
                    except OSError:
                        print("WSL disconnected")
                        client = None
                txt, col = (f"id {a.marker_id} OK  dist {np.linalg.norm(t) * 100:.0f} cm  "
                            f"reproj {err:.2f}px  ratio {ratio:.1f}" + ("  (tracked)" if tracked else "")), (0, 255, 0)
                ratios.append(ratio)
            else:
                txt, col = f"marker id {a.marker_id} NOT found", (0, 0, 255)
            link = "WSL: connected" if client is not None else "WSL: waiting"
            cv2.putText(view, txt, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2)
            cv2.putText(view, link, (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                        (0, 255, 0) if client is not None else (0, 165, 255), 2)
            cv2.imshow("aruco bridge (Q = quit)", view)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
    finally:
        pipe.stop()
        cv2.destroyAllWindows()
        if client is not None:
            client.close()
        srv.close()


if __name__ == "__main__":
    main()
