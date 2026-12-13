"""Estimate the box-table friction after the lab, from where the real box ended.

The friction was not measured in the lab. The lab layouts were simulated at several
frictions (folders _reallab_lab_mu025 / mu040 / mu055). For each push done in the lab,
this compares the real final box position (camera) with the simulated one at each
friction and reports the friction whose simulation fits best (and a linear
interpolation between the simulated values).

Input CSV (one row per real push), base_link metres:
    seed,mp,branch,x,y
    9001,mp0,wrist_up,-0.031,-0.702
(mp = matched pair id from lab_layouts.json; each scene has two)

Usage:
    py -3.11 RealRobot/estimate_friction.py real_final.csv \
        Episodes/_reallab_lab_mu025 Episodes/_reallab_lab_mu040 Episodes/_reallab_lab_mu055
"""
import argparse
import csv
import glob
import json
import os
import re

import numpy as np


def sim_final(folder, seed, mp, branch):
    """Final box (x, y) in base_link for this seed and arm branch, or None."""
    for f in glob.glob(os.path.join(folder, "scene_*", "candidates", "c*", "episode.json")):
        e = json.load(open(f, encoding="utf-8"))
        if e.get("task_variant") != "B" or e["spec"].get("branch") != branch \
                or e["spec"].get("matched_pair_id") != mp:
            continue
        scene = os.path.dirname(os.path.dirname(os.path.dirname(f)))
        if json.load(open(os.path.join(scene, "scene_generation.json"), encoding="utf-8")).get("seed") != seed:
            continue
        st = json.load(open(os.path.join(os.path.dirname(f), "final", "final_state.json"), encoding="utf-8"))
        for o in st["objects"]:
            if o["name"] == "Target":
                ux, _, uz = o["final_position_world"]
                return np.array([-ux, -uz])         # Unity -> base_link (x, y)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("real_csv")
    ap.add_argument("folders", nargs="+", help="sim folders whose names end in mu<NNN> (mu040 = 0.40)")
    a = ap.parse_args()
    mus = [int(re.search(r"mu(\d{3})", os.path.basename(f.rstrip("/\\"))).group(1)) / 100 for f in a.folders]
    rows = list(csv.DictReader(open(a.real_csv, encoding="utf-8")))
    err = np.zeros(len(mus)); n = 0
    for r in rows:
        real = np.array([float(r["x"]), float(r["y"])])
        sims = [sim_final(f, int(r["seed"]), r["mp"], r["branch"]) for f in a.folders]
        if any(s is None for s in sims):
            print(f"seed {r['seed']} {r['branch']}: missing in a sim folder, skipped")
            continue
        d = [np.linalg.norm(real - s) for s in sims]
        print(f"seed {r['seed']} {r['mp']} {r['branch']:10s} " + "  ".join(f"mu {m:.2f}: {1000 * x:5.1f} mm" for m, x in zip(mus, d)))
        err += np.square(d); n += 1
    if not n:
        raise SystemExit("no usable rows")
    rms = np.sqrt(err / n)
    print("\nRMS distance real vs sim: " + "  ".join(f"mu {m:.2f}: {1000 * x:.1f} mm" for m, x in zip(mus, rms)))
    i = int(np.argmin(rms))
    est = mus[i]
    if 0 < i < len(mus) - 1:                       # parabola through the minimum and its neighbours
        x, y = np.array(mus[i - 1:i + 2]), rms[i - 1:i + 2]
        c = np.polyfit(x, y, 2)
        if c[0] > 0:
            est = float(np.clip(-c[1] / (2 * c[0]), x[0], x[2]))
    print(f"best fit: mu ~ {est:.2f} (from {n} pushes)")


if __name__ == "__main__":
    main()
