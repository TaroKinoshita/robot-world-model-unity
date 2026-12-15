"""Real final box position vs model predictions vs simulation, for every lab layout pushed so far.
  py -3.11 RealRobot/compare_real_vs_pred.py --runs Docs/encoder_fix/results_reallab_v1_339
Real: Episodes/_measured/real_final.csv (rows written by measure_scene.py --after; rows of 12-15 00:xx were
measured before the depth fix and are corrected here with --old-depth-scale). Several runs of one push -> mean.
Prediction: preds_lab_layouts/*.npz of each model (5 seeds -> mean of the 5 predictions, and mean error).
Unity -> robot base: base = (-ux, -uz)."""
import argparse, csv, glob, json, os
from collections import defaultdict
import numpy as np, h5py

ap = argparse.ArgumentParser()
ap.add_argument("--runs", required=True)
ap.add_argument("--lab", default="Episodes/_reallab_lab_mu040")
ap.add_argument("--real", default="Episodes/_measured/real_final.csv")
ap.add_argument("--layouts", default="Docs/real_robot/lab_templates_20261214")
ap.add_argument("--uncorrected-before", default="2026-12-15 12:00", help="rows older than this lack the depth fix")
ap.add_argument("--old-depth-scale", type=float, default=1.0134)
ap.add_argument("--cam", default="-0.043,-1.694,0.351", help="camera position in base_link (depth fix centre)")
a = ap.parse_args()
cam = np.array([float(v) for v in a.cam.split(",")])

# layout -> seed, scene, candidate dir of each branch (same table as run_layout.sh)
CANDS = {"01": ("c000", "c001"), "02": ("c002", "c003"), "03": ("c000", "c001"), "04": ("c000", "c001"),
         "05": ("c000", "c001"), "06": ("c002", "c003"), "07": ("c000", "c001"), "08": ("c000", "c001")}
seed2lay = {}
for L, (wd, wu) in CANDS.items():
    J = json.load(open(f"{a.layouts}/layout_{L}.json", encoding="utf-8"))
    seed2lay[J["seed"]] = (L, J["scene"], {"wrist_down": int(wd[1:]), "wrist_up": int(wu[1:])})

# real rows -> mean per (layout, branch)
real = defaultdict(list)
# pushes that did not run to the end (protective stop etc.): "time" values listed in real_final_invalid.txt
inv_f = os.path.join(os.path.dirname(a.real), "real_final_invalid.txt")
invalid = set(l.split("#")[0].strip() for l in open(inv_f, encoding="utf-8")) if os.path.exists(inv_f) else set()
for r in csv.DictReader(open(a.real, encoding="utf-8")):
    if r["time"] in invalid:
        continue
    s = int(r["seed"])
    if s not in seed2lay:
        continue
    p = np.array([float(r["x"]), float(r["y"]), 0.0])
    if r["time"] < a.uncorrected_before:          # measured before the depth fix: scale the ray from the camera
        p[:2] = cam[:2] + (p[:2] - cam[:2]) * a.old_depth_scale
    real[(seed2lay[s][0], r["branch"])].append(p[:2])

f = h5py.File(f"{a.lab}/_cache/wm_128x25.h5", "r")
sid = [s.decode() for s in f["scenes/scene_id"][:]]
E = f["episodes"]
ep_of = {}
for i in range(len(E["scene_idx"])):
    ep_of[(sid[E["scene_idx"][i]], int(E["cand_idx"][i]))] = i
sim_final = E["final_pos"][:]
to_base = lambda u: np.array([-u[0], -u[2]])

models = defaultdict(list)
for npz in sorted(glob.glob(f"{a.runs}/preds_lab_layouts/*.npz")):
    name = os.path.basename(npz).split("__")[0]
    z = np.load(npz)
    models[name].append(dict(zip(z["ep"].tolist(), z["final_pos"])))

rows, err = [], defaultdict(list)
for (L, br), pts in sorted(real.items()):
    seed = [s for s, v in seed2lay.items() if v[0] == L][0]
    scene, cand = seed2lay[seed][1], seed2lay[seed][2][br]
    ep = ep_of[(scene, cand)]
    rp = np.mean(pts, axis=0)
    line = {"layout": L, "branch": br, "n_real": len(pts), "real": rp,
            "sim": 1000 * np.linalg.norm(to_base(sim_final[ep]) - rp)}
    err["sim (mu 0.4)"].append(line["sim"])
    for m, seeds in models.items():
        ps = [to_base(s[ep]) for s in seeds if ep in s]
        e_mean = 1000 * np.linalg.norm(np.mean(ps, axis=0) - rp)
        line[m] = e_mean
        err[m].append(e_mean)
    rows.append(line)

names = ["sim (mu 0.4)"] + sorted(models)
out = [f"# Real vs prediction ({a.runs})", "",
       "error = distance between the real final box centre (mean of the runs) and the prediction (mean of 5 seeds), mm", "",
       "| layout | branch | runs | real x, y (m) | " + " | ".join(names) + " |",
       "|---|---|---|---|" + "---|" * len(names)]
for r in rows:
    vals = [r["sim"]] + [r.get(m, float("nan")) for m in sorted(models)]
    out.append(f"| {r['layout']} | {r['branch']} | {r['n_real']} | {r['real'][0]:+.3f}, {r['real'][1]:+.3f} | "
               + " | ".join(f"{v:.1f}" for v in vals) + " |")
out += ["", "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names),
        "| mean error (mm) | " + " | ".join(f"{np.mean(err[n]):.1f}" for n in names) + " |",
        "| RMS (mm) | " + " | ".join(f"{np.sqrt(np.mean(np.square(err[n]))):.1f}" for n in names) + " |",
        f"| pushes | " + " | ".join(str(len(err[n])) for n in names) + " |"]
txt = "\n".join(out)
print(txt)
open(f"{a.runs}/real_vs_pred.md", "w", encoding="utf-8").write(txt + "\n")
print(f"\n-> {a.runs}/real_vs_pred.md")
