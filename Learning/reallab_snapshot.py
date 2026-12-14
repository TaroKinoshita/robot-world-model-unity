"""Freeze the finished part of a dataset that is still being generated.

Makes <dst> with directory junctions (no copying) to every scene of every pair whose
Python check has finished, plus pairs/<id>, _source_snapshot and the batch log. The
batch can keep writing to <src>: pairs that finish later are not in the snapshot.
Then wm_cache.py and make_exclusions.py run on <dst> as on a normal dataset.

    py -3.11 Learning/reallab_snapshot.py Episodes/_reallab_v1 Episodes/_reallab_v1_pre
"""
import argparse
import glob
import json
import os
import subprocess
import time


def junction(link, target):
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.abspath(link), os.path.abspath(target)],
                   check=True, capture_output=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    a = ap.parse_args()
    if os.path.exists(a.dst):
        raise SystemExit(f"{a.dst} exists: remove it first")
    # scene -> pair from each scene's episodes
    scene_pair = {}
    for sd in sorted(glob.glob(os.path.join(a.src, "scene_*"))):
        eps = glob.glob(os.path.join(sd, "candidates", "c*", "episode.json"))
        if eps:
            scene_pair[os.path.basename(sd)] = json.load(open(eps[0], encoding="utf-8")).get("pair_id")
    done = []
    for pc in sorted(glob.glob(os.path.join(a.src, "pairs", "pair_*", "pair_check.json"))):
        pid = os.path.basename(os.path.dirname(pc))
        scenes = [s for s, p in scene_pair.items() if p == pid]
        if len(scenes) == 2:
            done.append((pid, scenes))
    os.makedirs(os.path.join(a.dst, "pairs"))
    for pid, scenes in done:
        junction(os.path.join(a.dst, "pairs", pid), os.path.join(a.src, "pairs", pid))
        for s in scenes:
            junction(os.path.join(a.dst, s), os.path.join(a.src, s))
    junction(os.path.join(a.dst, "_source_snapshot"), os.path.join(a.src, "_source_snapshot"))
    info = {"time_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "src": a.src,
            "pairs": [p for p, _ in done]}
    json.dump(info, open(os.path.join(a.dst, "snapshot.json"), "w"), indent=1)
    print(f"{len(done)} finished pairs -> {a.dst} (junctions)")


if __name__ == "__main__":
    main()
