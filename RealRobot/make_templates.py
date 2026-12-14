"""1:1 paper templates for placing the cube and the cylinder in the lab (experiment_plan_20261214_ja.md §2).

One template per layout (a Unity matched-pair scene). Everything is drawn in the robot's base_link frame
(x, y in mm), seen from above, with the robot base towards the top of the page:
  - the two reference crosses R1, R2 (the dots marked on the table with the fingertip, once)
  - the cube outline (80 mm square, so its turn is fixed), the cylinder outline (dia 96 mm), the goal (r 30 mm)
  - a 100 mm check line (measure it with a ruler: the print must not be scaled)
The drawing is split into A4 tiles (print at 100 %, "actual size"), with 10 mm overlap and cut marks.
Page 1 is a small overview showing how the tiles go together.

Also writes layout_XX.json with the same points in base_link metres (for run_plan.py --guide x,y).

  py -3.11 RealRobot/make_templates.py --scenes Episodes/_reallab_lab/scene_0001 ... --out Docs/real_robot/templates
"""
import argparse
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Circle, Polygon        # noqa: E402

CUBE_HALF = 0.040          # m, from episode.json half_extents_world
CYL_R = 0.048              # m
GOAL_R = 0.030             # m, goal label radius (EpisodeRecorder goalRadius)
REFS = [(-0.20, -0.60), (0.00, -0.70)]  # base_link [m]: fewest A4 tiles over the lab-band layouts (2.7 on average), 22 cm apart

A4 = (210.0, 297.0)        # mm
MARGIN = 12.0              # printers cannot print to the edge
OVERLAP = 10.0


def to_base(ux, uz):
    """Unity world (x, z) -> base_link (x, y) [m]; base at Unity origin (unity_plan.unity_to_base_link)."""
    return -ux, -uz


def cube_corners(pos, yaw_deg):
    """Corners of the cube's footprint in base_link. Unity yaw is a turn about +Y (left-handed):
    local (x, z) -> world (x cos + z sin, -x sin + z cos)."""
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    out = []
    for lx, lz in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        lx, lz = lx * CUBE_HALF, lz * CUBE_HALF
        out.append(to_base(pos[0] + lx * c + lz * s, pos[2] - lx * s + lz * c))
    return out


def layout(scene_dir):
    g = json.load(open(os.path.join(scene_dir, "scene_generation.json"), encoding="utf-8"))
    t, goal, sec = g["target"], g["goal"], g.get("secondary") or {}
    L = {"scene": os.path.basename(os.path.normpath(scene_dir)), "seed": g.get("seed"),
         "cube_center": to_base(t["position_world"][0], t["position_world"][2]),
         "cube_yaw_unity_deg": t["yaw_deg"],
         "cube_corners": cube_corners(t["position_world"], t["yaw_deg"]),
         "goal_center": to_base(goal["center_world"][0], goal["center_world"][2])}
    if sec.get("position_world"):
        L["cylinder_center"] = to_base(sec["position_world"][0], sec["position_world"][2])
        L["cylinder_note"] = {k: sec.get(k) for k in ("overlapping_branch", "arm_overlap_m", "other_branch_clearance_m", "height_m")}
    return L


def draw(ax, L, refs, small=False):
    mm = lambda p: (1000 * p[0], 1000 * p[1])          # noqa: E731
    lw = 0.6 if small else 0.8
    ax.add_patch(Polygon([mm(p) for p in L["cube_corners"]], closed=True, fill=False, lw=lw, color="red"))
    cx, cy = mm(L["cube_center"])
    ax.plot([cx - 4, cx + 4], [cy, cy], color="red", lw=0.4)
    ax.plot([cx, cx], [cy - 4, cy + 4], color="red", lw=0.4)
    gx, gy = mm(L["goal_center"])
    ax.add_patch(Circle((gx, gy), 1000 * GOAL_R, fill=False, ls="--", lw=lw, color="gray"))
    ax.plot([gx - 3, gx + 3], [gy, gy], color="gray", lw=0.4)
    ax.plot([gx, gx], [gy - 3, gy + 3], color="gray", lw=0.4)
    if "cylinder_center" in L:
        x, y = mm(L["cylinder_center"])
        ax.add_patch(Circle((x, y), 1000 * CYL_R, fill=False, lw=lw, color="green"))
        ax.plot([x - 5, x + 5], [y, y], color="green", lw=0.4)
        ax.plot([x, x], [y - 5, y + 5], color="green", lw=0.4)
    for i, r in enumerate(refs):
        x, y = mm(r)
        ax.plot([x - 15, x + 15], [y, y], color="black", lw=0.3)
        ax.plot([x, x], [y - 15, y + 15], color="black", lw=0.3)
        ax.add_patch(Circle((x, y), 6, fill=False, lw=0.3, color="black"))
        if not small:
            ax.text(x + 8, y + 8, f"R{i + 1}  ({1000 * r[0]:.0f}, {1000 * r[1]:.0f})", fontsize=7)
    if not small:
        ax.text(cx + 45, cy, f"cube {L['cube_center'][0] * 1000:.0f}, {L['cube_center'][1] * 1000:.0f}", fontsize=6, color="red")
        ax.text(gx + 33, gy - 8, "goal", fontsize=6, color="gray")
        if "cylinder_center" in L:
            x, y = mm(L["cylinder_center"])
            ax.text(x + 50, y, f"cylinder {x:.0f}, {y:.0f}", fontsize=6, color="green")


def bounds(L, refs):
    """Tight box around what is drawn [mm]: shapes + 8 mm."""
    boxes = [(1000 * x, 1000 * y, 0) for x, y in L["cube_corners"]]
    boxes += [(1000 * L["goal_center"][0], 1000 * L["goal_center"][1], 1000 * GOAL_R)]
    boxes += [(1000 * x, 1000 * y, 16) for x, y in refs]
    if "cylinder_center" in L:
        boxes.append((1000 * L["cylinder_center"][0], 1000 * L["cylinder_center"][1], 1000 * CYL_R))
    m = 8
    return (min(x - r for x, y, r in boxes) - m, max(x + r for x, y, r in boxes) + m,
            min(y - r for x, y, r in boxes) - m, max(y + r for x, y, r in boxes) + m)


def shapes(L, refs):
    """bounding boxes [mm] of the things that must not be cut by a sheet edge"""
    c = [(1000 * x, 1000 * y) for x, y in L["cube_corners"]]
    out = [(min(x for x, y in c), max(x for x, y in c), min(y for x, y in c), max(y for x, y in c))]
    def circ(cx, cy, r):
        return (1000 * cx - r, 1000 * cx + r, 1000 * cy - r, 1000 * cy + r)
    out.append(circ(*L["goal_center"], 1000 * GOAL_R))
    out += [circ(x, y, 16) for x, y in refs]
    if "cylinder_center" in L:
        out.append(circ(*L["cylinder_center"], 1000 * CYL_R))
    return out


def grid(L, refs, landscape):
    """A4 tiles over the drawing. Among the tilings with the fewest sheets, shift the grid so that
    as few shapes as possible are cut by a sheet edge (each shape whole on one sheet)."""
    x0, x1, y0, y1 = bounds(L, refs)
    pw, ph = (A4[1], A4[0]) if landscape else A4
    W, H = pw - 2 * MARGIN, ph - 2 * MARGIN - 14
    sh = shapes(L, refs)
    best = None
    for sx in range(0, int(W - OVERLAP), 5):
        for sy in range(0, int(H - OVERLAP), 5):
            ox, oy = x0 - sx, y0 - sy
            nx = max(1, math.ceil((x1 - ox - OVERLAP) / (W - OVERLAP)))
            ny = max(1, math.ceil((y1 - oy - OVERLAP) / (H - OVERLAP)))
            cut = 0
            for a, b, c, d in sh:
                whole = False
                for i in range(nx):
                    for j in range(ny):
                        tx, ty = ox + i * (W - OVERLAP), oy + j * (H - OVERLAP)
                        if tx <= a and b <= tx + W and ty <= c and d <= ty + H:
                            whole = True
                if not whole:
                    cut += 1
            key = (nx * ny, cut, sx + sy)
            if best is None or key < best[0]:
                best = (key, nx, ny, ox, oy)
    (n, cut, _), nx, ny, ox, oy = best
    return n + 0.01 * cut, nx, ny, W, H, (pw, ph), (ox, oy)


def page(pdf, title, x0, y0, W, H, paper, L, refs, note):
    pw, ph = paper
    fig = plt.figure(figsize=(pw / 25.4, ph / 25.4))
    ax = fig.add_axes([MARGIN / pw, MARGIN / ph, W / pw, H / ph])
    ax.set_xlim(x0, x0 + W)
    ax.set_ylim(y0, y0 + H)
    ax.set_aspect("equal")
    ax.axis("off")
    draw(ax, L, refs)
    for x, y in ((x0, y0), (x0 + W, y0), (x0, y0 + H), (x0 + W, y0 + H)):   # corner marks for joining tiles
        ax.plot([x - 5, x + 5], [y, y], color="blue", lw=0.3)
        ax.plot([x, x], [y - 5, y + 5], color="blue", lw=0.3)
    fig.text(MARGIN / pw, 1 - (MARGIN - 2) / ph, title, fontsize=8, va="top")
    fig.text(MARGIN / pw, 1 - (MARGIN + 3) / ph, note, fontsize=6, va="top")
    pdf.savefig(fig)
    plt.close(fig)


class _Tee:
    """write every page to the layout PDF and to the all-in-one PDF"""
    def __init__(self, *pdfs):
        self.pdfs = [p for p in pdfs if p is not None]

    def savefig(self, fig):
        for p in self.pdfs:
            p.savefig(fig)


def make(L, refs, out_pdf, tag, combined=None):
    n, nx, ny, W, H, paper, (x0, y0) = min(grid(L, refs, False), grid(L, refs, True), key=lambda g: g[0])
    print(f"  {tag}: {nx * ny} sheets, {round(100 * (n - nx * ny))} shape(s) cut by a sheet edge")
    tiles = [(i, j) for j in range(ny - 1, -1, -1) for i in range(nx)]       # top row first
    with PdfPages(out_pdf) as one:
        pdf = _Tee(one, combined)
        # overview
        fig = plt.figure(figsize=(A4[0] / 25.4, A4[1] / 25.4))
        ax = fig.add_axes([0.08, 0.25, 0.84, 0.6])
        draw(ax, L, refs, small=True)
        for k, (i, j) in enumerate(tiles):
            tx, ty = x0 + i * (W - OVERLAP), y0 + j * (H - OVERLAP)
            ax.add_patch(Polygon([(tx, ty), (tx + W, ty), (tx + W, ty + H), (tx, ty + H)], closed=True, fill=False, lw=0.4, color="blue"))
            ax.text(tx + 5, ty + H - 12, f"tile {k + 1}", fontsize=7, color="blue")
        ax.set_aspect("equal")
        ax.autoscale_view()
        ax.set_xlabel("base_link x [mm]")
        ax.set_ylabel("base_link y [mm]  (robot base is up)")
        fig.text(0.08, 0.95, f"{tag}  overview (NOT to scale)  scene {L['scene']}  seed {L['seed']}", fontsize=10)
        fig.text(0.08, 0.92, f"{len(tiles)} A4 tiles. Print at 100 % / actual size. Check the 100 mm line with a ruler.", fontsize=8)
        fig.text(0.08, 0.20, "Red: cube (80 mm). Green: cylinder (dia 96 mm). Grey dashed: goal (r 30 mm). Black: reference dots R1, R2.\n"
                 "1. Join the tiles on the blue corner marks.  2. Put the R1/R2 crosses on the table dots, tape the paper.\n"
                 "3. Mark the cube and cylinder outlines on the table with masking tape.  4. Remove the paper.  5. Place the objects.",
                 fontsize=7, va="top")
        one.savefig(fig)
        plt.close(fig)
        for k, (i, j) in enumerate(tiles):
            tx, ty = x0 + i * (W - OVERLAP), y0 + j * (H - OVERLAP)
            note = f"tile {k + 1}/{len(tiles)}  x {tx:.0f}..{tx + W:.0f}  y {ty:.0f}..{ty + H:.0f} mm (base_link)"
            page(pdf, f"{tag}  scene {L['scene']}  seed {L['seed']}  - print at 100 %, {'landscape' if paper[0] > paper[1] else 'portrait'}",
                 tx, ty, W, H, paper, L, refs, note)
        # last page: the 100 mm check line on its own (also on tile pages near the top-left corner)
        fig = plt.figure(figsize=(A4[0] / 25.4, A4[1] / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, A4[0])
        ax.set_ylim(0, A4[1])
        ax.axis("off")
        ax.plot([30, 130], [200, 200], color="black", lw=0.8)
        for x in (30, 130):
            ax.plot([x, x], [195, 205], color="black", lw=0.8)
        ax.text(30, 210, "This line must be exactly 100 mm. If not, print again at 100 % (no 'fit to page').", fontsize=8)
        one.savefig(fig)
        plt.close(fig)
    return len(tiles)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", nargs="+", required=True, help="Task B scene folders (with the cylinder)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--print-only", default="", help="layout numbers for all_layouts_print.pdf, e.g. 03,05,07 (tile pages only)")
    ap.add_argument("--refs", help="x1,y1;x2,y2 in base_link metres (default %s)" % REFS)
    a = ap.parse_args()
    refs = [tuple(float(v) for v in p.split(",")) for p in a.refs.split(";")] if a.refs else REFS
    os.makedirs(a.out, exist_ok=True)
    combined = PdfPages(os.path.join(a.out, "all_layouts_print.pdf"))
    for n, s in enumerate(a.scenes):
        L = layout(s)
        tag = f"layout {n + 1:02d}"
        k = make(L, refs, os.path.join(a.out, f"layout_{n + 1:02d}.pdf"), tag, combined if (not a.print_only or f"{n + 1:02d}" in a.print_only.split(",")) else None)
        L["refs"] = refs
        json.dump(L, open(os.path.join(a.out, f"layout_{n + 1:02d}.json"), "w"), indent=1)
        print(f"{tag}: {s} -> {k} A4 tiles; cube {L['cube_center']}, cylinder {L.get('cylinder_center')}")
    combined.close()


if __name__ == "__main__":
    main()
