"""Pick the layouts for the lab (experiment_plan_20261214_ja.md §2 step 2) from a Unity batch folder.

A Task B scene qualifies when, for the matched pair the cylinder was placed for:
  - in simulation exactly ONE arm (branch) hits the cylinder, and it is the one the generator meant
  - the hitting arm overlaps the cylinder by >= --min-overlap (default 20 mm): a placement error of
    +-5 mm cannot make it miss
  - the other arm stays >= --min-clear (default 30 mm) away: +-5 mm cannot make it hit
  - neither arm touches the table; the box does not fall
  - with --robust DIR ...: the same seeds simulated with another box friction (the real friction is not
    measured; PLA in the literature is 0.12-0.55) give the same outcome for both arms: hit / no hit,
    goal / no goal, no roll, and the box ends within --max-shift (default 15 mm) of the 0.4 result
Both branches of the pair are then run on the real robot (two pushes per layout).
Also mixes which branch hits (wrist_up / wrist_down) when it can.

  py -3.11 RealRobot/select_lab_layouts.py Episodes/_reallab_lab --n 8
"""
import argparse
import glob
import json
import os


def scene_info(scene_dir):
    g = json.load(open(os.path.join(scene_dir, "scene_generation.json"), encoding="utf-8"))
    sec = g.get("secondary") or {}
    if not sec.get("position_world"):
        return None                                   # Task A scene
    mp = sec.get("placed_for_pair")
    eps = {}
    for f in glob.glob(os.path.join(scene_dir, "candidates", "c*", "episode.json")):
        e = json.load(open(f, encoding="utf-8"))
        if e.get("task_variant") != "B":              # Task A (no cylinder) shares scene_generation.json
            return None
        if e["spec"].get("matched_pair_id") == mp:
            eps[e["spec"]["branch"]] = (os.path.basename(os.path.dirname(f)), e["labels"])
    return g, sec, mp, eps


def final_xz(cand_dir):
    """Final box position (Unity x, z) from final/final_state.json, or None."""
    f = os.path.join(cand_dir, "final", "final_state.json")
    if not os.path.isfile(f):
        return None
    d = json.load(open(f, encoding="utf-8"))
    for o in d.get("objects", []):
        if o.get("name") == "Target":
            p = o.get("final_position_world")
            return (p[0], p[2]) if p else None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--min-overlap", type=float, default=0.020)
    ap.add_argument("--min-clear", type=float, default=0.030)
    ap.add_argument("--robust", nargs="*", default=[], help="folders with the same seeds at other frictions")
    ap.add_argument("--max-shift", type=float, default=0.015)
    ap.add_argument("--allow-both", action="store_true",
                    help="also keep layouts where BOTH arms hit in sim (a control: the model should say both collide)")
    a = ap.parse_args()
    ok, rows = [], []
    for sd in sorted(glob.glob(os.path.join(a.folder, "scene_*"))):
        r = scene_info(sd)
        if r is None:
            continue
        g, sec, mp, eps = r
        hit = sec.get("overlapping_branch")
        other = "wrist_down" if hit == "wrist_up" else "wrist_up"
        why = []
        if set(eps) != {"wrist_up", "wrist_down"}:
            why.append("matched pair incomplete")
        else:
            if not eps[hit][1].get("secondary_collision"):
                why.append(f"{hit} did not hit in sim")
            if eps[other][1].get("secondary_collision"):
                if a.allow_both and eps[hit][1].get("secondary_collision"):
                    hit = "both"
                else:
                    why.append(f"{other} also hit in sim")
            for b in eps:
                if eps[b][1].get("robot_table_contact"):
                    why.append(f"{b} touches table")
                if eps[b][1].get("target_fell"):
                    why.append(f"{b}: box fell")
        if sec.get("arm_overlap_m", 0) < a.min_overlap:
            why.append(f"overlap {1000 * sec.get('arm_overlap_m', 0):.0f} mm")
        if hit != "both" and sec.get("other_branch_clearance_m", 0) < a.min_clear:
            why.append(f"clearance {1000 * sec.get('other_branch_clearance_m', 0):.0f} mm")
        for rd in a.robust:
            other_sd = os.path.join(rd, os.path.basename(sd))
            if not os.path.isdir(other_sd):
                why.append(f"{os.path.basename(rd)}: scene missing")
                continue
            for b, (cid, lab) in eps.items():
                f2 = os.path.join(other_sd, "candidates", cid, "episode.json")
                if not os.path.isfile(f2):
                    why.append(f"{os.path.basename(rd)} {b}: missing")
                    continue
                l2 = json.load(open(f2, encoding="utf-8"))["labels"]
                for k in ("secondary_collision", "goal_reached", "target_fell"):
                    if bool(l2.get(k)) != bool(lab.get(k)):
                        why.append(f"{os.path.basename(rd)} {b}: {k} changes")
                p1 = final_xz(os.path.join(sd, "candidates", cid))
                p2 = final_xz(os.path.join(other_sd, "candidates", cid))
                if p1 is not None and p2 is not None and ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5 > a.max_shift:
                    why.append(f"{os.path.basename(rd)} {b}: box ends {1000 * ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5:.0f} mm apart")
        row = dict(scene=os.path.basename(sd), seed=g.get("seed"), pair=mp, hit=hit,
                   overlap_mm=round(1000 * sec.get("arm_overlap_m", 0), 1),
                   clear_mm=round(1000 * sec.get("other_branch_clearance_m", 0), 1),
                   cands={b: eps[b][0] for b in eps}, why=why)
        rows.append(row)
        if not why:
            ok.append(row)
    # alternate the hitting branch where possible
    up = [r for r in ok if r["hit"] == "wrist_up"]
    down = [r for r in ok if r["hit"] == "wrist_down"]
    both = [r for r in ok if r["hit"] == "both"]
    pick = []
    while len(pick) < a.n and (up or down or both):
        for lst in (down, up, both):
            if lst and len(pick) < a.n:
                pick.append(lst.pop(0))
    for r in rows:
        mark = "PICK" if r in pick else ("ok  " if not r["why"] else "--  ")
        print(f"{mark} {r['scene']} seed {r['seed']}  {r['pair']} hit={r['hit']:<10} overlap {r['overlap_mm']:5.1f} mm  "
              f"other {r['clear_mm']:5.1f} mm  {r['cands']}  {'; '.join(r['why'])}")
    print(f"\n{len(ok)} of {len(rows)} Task B scenes qualify; picked {len(pick)} "
          f"(hit by wrist_down {sum(r['hit'] == 'wrist_down' for r in pick)}, wrist_up {sum(r['hit'] == 'wrist_up' for r in pick)}, both {sum(r['hit'] == 'both' for r in pick)})")
    out = os.path.join(a.folder, "lab_layouts.json")
    json.dump({"rule": vars(a), "picked": pick, "all": rows}, open(out, "w"), indent=1)
    print("->", out)


if __name__ == "__main__":
    main()
