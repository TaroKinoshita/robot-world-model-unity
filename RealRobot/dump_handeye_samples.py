"""Dump the samples held by the running easy_handeye2 server to JSON (read-only).

Usage (WSL, while calibrate.launch.py is running):
  python3 dump_handeye_samples.py /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot/handeye_samples_trial.json
Each sample: robot = base_link->tool0, tracking = camera_color_optical_frame->aruco_marker_frame,
as {"p": [x,y,z], "q": [x,y,z,w]}.
"""
import json
import sys

import rclpy
from easy_handeye2_msgs.srv import TakeSample


def tf(t):
    return {"p": [t.translation.x, t.translation.y, t.translation.z],
            "q": [t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w]}


def main():
    rclpy.init()
    node = rclpy.create_node("dump_handeye_samples")
    cli = node.create_client(TakeSample, "/easy_handeye2/calibration/get_sample_list")
    cli.wait_for_service(timeout_sec=30)
    fut = cli.call_async(TakeSample.Request())
    rclpy.spin_until_future_complete(node, fut, timeout_sec=30)
    res = fut.result().samples          # SampleList (parameters + samples)
    out = [{"robot": tf(s.robot), "tracking": tf(s.tracking)} for s in res.samples]
    json.dump(out, open(sys.argv[1], "w"), indent=1)
    print(f"{len(out)} samples -> {sys.argv[1]}")
    rclpy.shutdown()


if __name__ == "__main__":
    main()

