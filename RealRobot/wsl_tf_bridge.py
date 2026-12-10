"""WSL side of the bridge: receive the marker pose from Windows and publish it as tf.

Publishes  camera_color_optical_frame -> aruco_marker_frame  (same names aruco_ros uses),
so easy_handeye2 can be started with
  tracking_base_frame:=camera_color_optical_frame  tracking_marker_frame:=aruco_marker_frame

Usage (WSL, after win_aruco_bridge.py is running on Windows):
  python3 /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot/wsl_tf_bridge.py
"""
import argparse
import collections
import json
import socket
import threading
import time

import numpy as np
import rclpy
from geometry_msgs.msg import TransformStamped
from rclpy.node import Node
from tf2_ros import TransformBroadcaster


class Bridge(Node):
    def __init__(self, a):
        super().__init__("aruco_bridge")
        self.a = a
        self.br = TransformBroadcaster(self)
        self.n = 0
        self.last = None        # (receive time, message) of the latest (averaged) marker pose
        self.win = collections.deque()   # (receive time, p, q) of recent raw poses
        threading.Thread(target=self.loop, daemon=True).start()
        self.create_timer(2.0, self.report)
        # The camera gives ~30 poses/s, the robot tf comes at 500 Hz. easy_handeye2 looks up
        # both at "now", so a 30 Hz marker tf is often "too old" and the Take-sample button
        # flickers. Re-publish the latest pose at 100 Hz, but only while it is fresh
        # (< max_age s); when the marker is lost, the tf stops at once.
        self.create_timer(1.0 / self.a.rate, self.republish)

    def republish(self):
        if self.last is not None and time.monotonic() - self.last[0] < self.a.max_age:
            self.send(self.last[1])

    def report(self):
        self.get_logger().info(f"marker poses received in the last 2 s: {self.n}")
        self.n = 0

    def loop(self):
        while rclpy.ok():
            try:
                s = socket.create_connection((self.a.host, self.a.port), timeout=3)
                s.settimeout(None)
                self.get_logger().info(f"connected to Windows {self.a.host}:{self.a.port}")
                buf = b""
                while rclpy.ok():
                    chunk = s.recv(4096)
                    if not chunk:
                        raise ConnectionError("closed")
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        self.publish(json.loads(line))
            except (OSError, ConnectionError, ValueError) as e:
                self.get_logger().warn(f"no connection to Windows ({e}); retrying in 2 s. "
                                       "Is win_aruco_bridge.py running?")
                time.sleep(2)

    def publish(self, m):
        """Average the poses of the last `window` seconds, then publish.

        Why: with a small marker far away, single-frame poses jitter ~1 cm in depth.
        easy_handeye2 treats > 3 mm / 3 deg change as "still moving" and disables
        Take sample, and a single noisy frame would also go into the sample.
        Averaging while the arm is still removes most of that noise. When the arm
        moves (jump > reset_m), the window restarts so the tf does not lag behind.
        """
        now = time.monotonic()
        p, q = np.array(m["p"], float), np.array(m["q"], float)
        if self.win and np.linalg.norm(p - self.win[-1][1]) > self.a.reset_m:
            self.win.clear()
        self.win.append((now, p, q))
        while self.win and now - self.win[0][0] > self.a.window:
            self.win.popleft()
        ps = np.array([w[1] for w in self.win])
        qs = np.array([w[2] for w in self.win])
        qs[qs @ qs[-1] < 0] *= -1          # same hemisphere before averaging quaternions
        qm = qs.mean(axis=0)
        avg = {"p": ps.mean(axis=0).tolist(), "q": (qm / np.linalg.norm(qm)).tolist()}
        self.last = (now, avg)
        self.n += 1
        self.send(avg)

    def send(self, m):
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = self.a.camera_frame
        t.child_frame_id = self.a.marker_frame
        t.transform.translation.x, t.transform.translation.y, t.transform.translation.z = m["p"]
        (t.transform.rotation.x, t.transform.rotation.y,
         t.transform.rotation.z, t.transform.rotation.w) = m["q"]
        self.br.sendTransform(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--camera-frame", default="camera_color_optical_frame")
    ap.add_argument("--marker-frame", default="aruco_marker_frame")
    ap.add_argument("--max-age", type=float, default=0.2,
                    help="re-publish the last marker pose only while it is younger than this [s]")
    ap.add_argument("--rate", type=float, default=30.0, help="tf republish rate [Hz] (100 Hz overloaded handeye_server)")
    ap.add_argument("--window", type=float, default=1.0, help="averaging window [s] (0 = no averaging)")
    ap.add_argument("--reset-m", type=float, default=0.03,
                    help="restart the average when the raw pose jumps more than this [m] (arm moving)")
    a = ap.parse_args()
    rclpy.init()
    n = Bridge(a)
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    rclpy.shutdown()


if __name__ == "__main__":
    main()
