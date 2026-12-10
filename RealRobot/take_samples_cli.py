#!/usr/bin/env python3
"""Terminal replacement for the easy_handeye2 rqt window (use when the window does not respond).

Run in WSL while easy_handeye2 calibrate.launch.py is running:
    python3 take_samples_cli.py
Keys:  Enter = take sample,  d = delete last sample,  s = compute + save,  q = quit
It only calls easy_handeye2 services. It never moves the robot.
"""
import rclpy
from rclpy.node import Node
from easy_handeye2_msgs.srv import TakeSample, RemoveSample, ComputeCalibration, SaveCalibration

NS = "/easy_handeye2/calibration/"


def main():
    rclpy.init()
    n = Node("take_samples_cli")
    take = n.create_client(TakeSample, NS + "take_sample")
    lst = n.create_client(TakeSample, NS + "get_sample_list")
    rm = n.create_client(RemoveSample, NS + "remove_sample")
    comp = n.create_client(ComputeCalibration, NS + "compute_calibration")
    save = n.create_client(SaveCalibration, NS + "save_calibration")
    for c in (take, lst, rm, comp, save):
        c.wait_for_service()

    def call(cli, req):
        f = cli.call_async(req)
        rclpy.spin_until_future_complete(n, f, timeout_sec=10)
        return f.result()

    def count():
        r = call(lst, TakeSample.Request())
        return len(r.samples.samples) if r else -1

    print(f"ready, samples: {count()}  (Enter = take, d = delete last, s = compute + save, q = quit)")
    while True:
        k = input("> ").strip().lower()
        if k == "q":
            break
        before = count()
        if k == "s":
            if before < 3:
                print(f"need at least 3 samples (have {before})")
                continue
            r = call(comp, ComputeCalibration.Request())
            if not r or not r.valid:
                print("compute FAILED")
                continue
            t = r.calibration.transform.translation
            q = r.calibration.transform.rotation
            print(f"camera in base_link: {t.x:+.3f} {t.y:+.3f} {t.z:+.3f} m   q {q.x:+.3f} {q.y:+.3f} {q.z:+.3f} {q.w:+.3f}")
            call(save, SaveCalibration.Request())
            print("saved to ~/.ros2/easy_handeye2/calibrations/ (samples kept, you can add more and press s again)")
            continue
        if k == "d":
            if before > 0:
                req = RemoveSample.Request()
                req.sample_index = before - 1
                call(rm, req)
            print(f"samples: {count()}")
            continue
        r = call(take, TakeSample.Request())
        after = len(r.samples.samples) if r else before
        if after > before:
            t = r.samples.samples[-1].tracking.translation
            print(f"OK  samples: {after}   marker at {t.x:+.3f} {t.y:+.3f} {t.z:+.3f} m")
        else:
            print("FAILED (marker not seen just now?) - wait 2 s with the preview green and press Enter again")
    rclpy.shutdown()


if __name__ == "__main__":
    main()
