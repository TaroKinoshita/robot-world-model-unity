'''
Week 13 のスライド用の画像（Radboud の赤と白のトーン）。データから作る。
  scene.png      : 動く前のシーン（モデルの入力 1）
  arm.png        : 計画した動き（腕の形を時刻ごとに重ねた絵、モデルの入力 3）
  pair.png       : matched pair（手先が同じで腕の形だけ違う 2 本）。当たる方 = 赤、当たらない方 = 灰
  strip_hz1.png / strip_25.png / strip_hz10.png : 同じ動きを 3 通りの間隔で見せたもの
  sampling.png   : 3 通りの間隔での衝突の F1（腕全体 = 赤、手先 = 灰、数値モデル）
出力: Docs/slides_week13/img/

使い方: py -3.11 Learning/fig_slides.py
'''
import json
from pathlib import Path
import h5py, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'Docs/slides_week13/img'
RED, GRAY, INK, INK2, BG = '#C8102E', '#A59C98', '#1F1A1A', '#5A5250', '#FBF8F6'
C25 = ROOT / 'Episodes/_main_v1v2/_cache/wm_128x25.h5'


def up(img, k=4):
    return np.repeat(np.repeat(img, k, 0), k, 1)


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255


def save_img(arr, name):
    plt.imsave(OUT / name, np.clip(arr, 0, 1))


def pick():
    h = h5py.File(C25, 'r'); E = h['episodes']
    task, mp, br, pidx, aidx, coll, sidx = (E[k][:] for k in ['task', 'mp', 'branch', 'pair_idx', 'action_idx', 'coll', 'scene_idx'])
    ids = [p.decode() for p in h['pairs/pair_id'][:]]
    sp = json.load(open(str(C25).replace('.h5', '_splits.json')))
    best = None
    for p in [ids.index(x) for x in sp['test']]:
        for m in np.unique(mp[(pidx == p) & (mp >= 0) & (task == 1)]):
            es = np.nonzero((pidx == p) & (mp == m) & (task == 1))[0]
            if len(es) != 2 or coll[es[0]] == coll[es[1]] or min(coll[es]) < 0:
                continue
            hit, miss = es[coll[es] == 1][0], es[coll[es] == 0][0]
            mh = h['actions/full_mask'][aidx[hit]] >= 128; mm = h['actions/full_mask'][aidx[miss]] >= 128
            diff = (mh ^ mm).sum()                       # 見た目の違いが大きい組を選ぶ
            if best is None or diff > best[0]:
                best = (diff, hit, miss)
    _, hit, miss = best
    return h, int(sidx[hit]), int(aidx[hit]), int(aidx[miss])


def overlay(base, masks, color, alphas):
    out = base.copy()
    for m, a in zip(masks, alphas):
        out[m] = (1 - a) * out[m] + a * hexrgb(color)
    return out


def images():
    h, s, a_hit, a_miss = pick()
    rgb = h['scenes/initial_rgb'][s].transpose(1, 2, 0) / 255.0
    save_img(up(rgb), 'scene.png')
    # 入力 2：ゴール（シーンの上に、ゴールの位置を赤い輪で描く）
    K = np.asarray(h.attrs['K']); Tw = np.asarray(h.attrs['T_world_to_cam_cv'])
    gx, gz = h['scenes/goal_xz'][s]; y = h['scenes/target_init_pos'][s][1]
    pc = Tw @ np.array([gx, y, gz, 1.0]); u, v = (K @ pc[:3])[:2] / pc[2]
    big = up(rgb * 0.8 + 0.2, 4); yy, xx = np.mgrid[:big.shape[0], :big.shape[1]]
    r = np.hypot(xx - u * 4, yy - v * 4)
    big[(r > 16) & (r < 24)] = hexrgb(RED)
    big[r < 6] = hexrgb(RED)
    save_img(big, 'goal.png')
    mh = h['actions/full_mask'][a_hit] >= 128; mm = h['actions/full_mask'][a_miss] >= 128
    T = mh.shape[0]
    # 入力 3：腕の形を時刻ごとに薄く重ねる（白い背景）
    canvas = np.ones((128, 128, 3)) * hexrgb(BG)
    save_img(up(overlay(canvas, [mh[t] for t in range(0, T, 3)], RED, np.linspace(0.25, 0.8, len(range(0, T, 3))))), 'arm.png')
    # 手先だけの絵（同じ動き、グリッパーだけを描いたもの）
    me = h['actions/eef_mask'][a_hit] >= 128
    save_img(up(overlay(canvas, [me[t] for t in range(0, T, 3)], RED, np.linspace(0.25, 0.8, len(range(0, T, 3))))), 'eef.png')
    # 入力 1 の奥行き（近いほど明るい）
    d = h['scenes/initial_depth_mm'][s].astype(float); v = d > 0
    g = np.zeros_like(d); g[v] = 1 - (d[v] - d[v].min()) / (d[v].max() - d[v].min())
    save_img(up(np.stack([g] * 3, -1) * 0.9 + 0.05), 'depth.png')
    # matched pair：腕の形が一番違う時刻で、当たらない方（灰）→ 当たる方（赤）
    t = int(np.argmax([(mh[k] ^ mm[k]).sum() for k in range(T)]))
    pair = overlay(rgb * 0.75 + 0.25, [mm[t]], '#6E6663', [0.85])
    pair = overlay(pair, [mh[t]], RED, [0.85])
    save_img(up(pair), 'pair.png')
    # 3 通りの間隔：同じ動き（当たる方）を、各キャッシュの枚数で重ねる
    for key, fn in [('25', 'wm_128x25.h5'), ('hz1', 'wm_128xhz1.h5'), ('hz10', 'wm_128xhz10.h5')]:
        g = h5py.File(ROOT / 'Episodes/_main_v1v2/_cache' / fn, 'r')
        m = g['actions/full_mask'][a_hit] >= 128
        n = int(g['actions/raster_len'][a_hit]) if 'raster_len' in g['actions'] else m.shape[0]
        img = overlay(rgb * 0.55 + 0.45, [m[k] for k in range(n)], RED, [0.55] * n)
        save_img(up(img), f'strip_{key}.png')
        print(key, 'frames', n)


def sampling_chart():
    """2 段（数値 / 画像）× 3 タスク。点 = 5 回の学習の平均、縦線 = ±1 標準偏差。
    x 軸の真ん中（25 枚の等間隔）は、1 秒あたりの枚数で書く：Task 1 は約 2〜3 枚、Task 2・3 は約 7 枚"""
    res = json.load(open(ROOT / 'Docs/metrics_table/metrics_sampling.json', encoding='utf-8'))
    keys = ['hz1', '25', 'hz10']
    tasks = [('Task 1（押す＋円柱）', 'Task 1 · push, cylinder', ['1 / s', '2–3 / s', '10 / s']),
             ('Task 2（棚とりんご）', 'Task 2 · apple, shelf', ['1 / s', '≈7 / s', '10 / s']),
             ('Task 3（前腕で押す）', 'Task 3 · push with forearm', ['1 / s', '≈7 / s', '10 / s'])]
    rows = [('Numbers', '数値'), ('Pictures', '画像')]
    plt.rcParams.update({'font.size': 14, 'font.family': 'DejaVu Sans', 'axes.edgecolor': GRAY, 'xtick.color': INK2,
                         'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False})
    fig, axs = plt.subplots(2, 3, figsize=(9.6, 5.0), sharey=True)
    fig.patch.set_facecolor(BG)
    for r, (rlab, rj) in enumerate(rows):
        for c, (key, title, xl) in enumerate(tasks):
            ax = axs[r, c]; ax.set_facecolor(BG)
            C = res[key]
            for lab, col, scope, dx in [('Whole arm', RED, '腕全体', -0.04), ('Hand only', GRAY, '手先', 0.04)]:
                m = f'{scope}・{rj}'
                v = [C[k]['models'][m]['coll']['f1'][0] for k in keys]
                sd = [C[k]['models'][m]['coll']['f1'][1] for k in keys]
                x = [i + dx for i in range(3)]
                ax.errorbar(x, v, yerr=sd, color=col, lw=3, marker='o', ms=9, mec=BG, mew=1.5, elinewidth=1.6, capsize=0,
                            label=lab, zorder=3)
                if not (key.startswith('Task 2') and col == GRAY):
                    ax.text(2.18, v[-1], f'{v[-1]:.2f}', color=col, va='center', fontsize=13)
            ax.set_xticks(range(3)); ax.set_xticklabels(xl if r == 1 else [''] * 3); ax.set_xlim(-0.3, 2.6)
            if r == 0:
                ax.set_title(title, loc='left', color=INK, fontsize=14)
            ax.set_ylim(0, 1.05); ax.set_yticks([0, 0.5, 1]); ax.grid(axis='y', color='#E9E3E0'); ax.tick_params(length=0)
        axs[r, 0].set_ylabel(rlab, color=INK, fontsize=15, fontweight='bold')
    for r in range(2):
        axs[r, 1].text(1, 0.55, 'lines overlap', ha='center', color=INK2, fontsize=12)
    h_, l_ = axs[0, 0].get_legend_handles_labels()
    fig.legend(h_, l_, frameon=False, loc='lower center', ncol=2, bbox_to_anchor=(0.5, 0.0), fontsize=14)
    fig.tight_layout(rect=(0, 0.07, 1, 1), h_pad=1.2)
    fig.savefig(OUT / 'sampling.png', dpi=150, facecolor=BG)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    images(); sampling_chart()
    print('saved to', OUT)


def rule_gaps(h, s, a):
    dB = h['scenes/initial_depth_mm'][s].astype(int)
    r_, g_, b_ = h['scenes/initial_rgb'][s].astype(int)
    cyl = ((b_ - np.maximum(r_, g_)) > 25) & (dB > 0)
    m = h['actions/full_mask'][a] >= 128; d = h['actions/full_depth_mm'][a].astype(int)
    g = [np.abs(d[t][m[t] & cyl] - dB[m[t] & cyl]).min() for t in range(m.shape[0]) if (m[t] & cyl).any()]
    return min(g) if g else 9999


def pick_rule():
    """test の片方だけ当たる組で、ルールがはっきり当てる（当たる方の奥行きの差が小さく、もう一方は大きい）組。
    その中で、2 つの姿勢の見た目の違いが一番大きいもの"""
    h = h5py.File(C25, 'r'); E = h['episodes']
    task, mp, pidx, aidx, coll, sidx = (E[k][:] for k in ['task', 'mp', 'pair_idx', 'action_idx', 'coll', 'scene_idx'])
    ids = [p.decode() for p in h['pairs/pair_id'][:]]
    sp = json.load(open(str(C25).replace('.h5', '_splits.json')))
    best = None
    for p in [ids.index(x) for x in sp['test']]:
        for m in np.unique(mp[(pidx == p) & (mp >= 0) & (task == 1)]):
            es = np.nonzero((pidx == p) & (mp == m) & (task == 1))[0]
            if len(es) != 2 or coll[es[0]] == coll[es[1]] or min(coll[es]) < 0:
                continue
            hit, miss = es[coll[es] == 1][0], es[coll[es] == 0][0]
            s_ = int(sidx[hit]); gh = rule_gaps(h, s_, aidx[hit]); gm = rule_gaps(h, s_, aidx[miss])
            if gh > 15 or gm < 60 or gm == 9999:
                continue
            mh = h['actions/full_mask'][aidx[hit]] >= 128; mm = h['actions/full_mask'][aidx[miss]] >= 128
            diff = (mh ^ mm).sum()
            if best is None or diff > best[0]:
                best = (diff, s_, int(aidx[hit]), int(aidx[miss]), gh, gm)
    print('picked scene', best[1], 'gaps hit/miss', best[4], best[5])
    return h, best[1], best[2], best[3]


def pair_rule_images():
    """5・6 枚目用：matched pair の 2 つの姿勢（同じ時刻）と、学習なしのルールの 3 コマ。
    円柱は入力の RGB だけから色で取る（B − max(R, G) > 25、wm_img_depth_rule_single.py と同じ）"""
    h, s, a_hit, a_miss = pick_rule()
    rgb = h['scenes/initial_rgb'][s].transpose(1, 2, 0) / 255.0
    dB = h['scenes/initial_depth_mm'][s].astype(int)
    r_, g_, b_ = h['scenes/initial_rgb'][s].astype(int)
    cyl = ((b_ - np.maximum(r_, g_)) > 25) & (dB > 0)
    out = {}
    for name, a in [('hit', a_hit), ('miss', a_miss)]:
        m = h['actions/full_mask'][a] >= 128; d = h['actions/full_depth_mm'][a].astype(int)
        gaps = [(np.abs(d[t][m[t] & cyl] - dB[m[t] & cyl]).min(), t) for t in range(m.shape[0]) if (m[t] & cyl).any()]
        out[name] = (m, d, min(gaps) if gaps else (None, None))
    # 2 つの姿勢：当たる方が円柱に一番近づく時刻で、両方を描く
    t = out['hit'][2][1]
    base = rgb * 0.75 + 0.25
    save_img(up(CR(overlay(base, [out['hit'][0][t]], RED, [0.9])), 5), 'pose_hit.png')
    save_img(up(CR(overlay(base, [out['miss'][0][t]], '#6E6663', [0.9])), 5), 'pose_miss.png')
    # 3 コマ：① 円柱を見つける ② 腕を重ねる（重なった所を強調） ③ 重なった所の奥行きの差
    c1 = rgb * 0.35 + 0.65; c1[cyl] = hexrgb('#2a5bd7')
    save_img(up(CR(c1), 5), 'rule1_cyl.png')
    for name, col in [('hit', RED), ('miss', '#6E6663')]:
        m = out[name][0][t]
        c2 = overlay(rgb * 0.35 + 0.65, [cyl], '#2a5bd7', [0.6])
        c2 = overlay(c2, [m], col, [0.55])
        c2[m & cyl] = hexrgb('#F2B705')               # 重なった画素 = 黄
        save_img(up(CR(c2), 5), f'rule2_{name}.png')
    print('min depth gap (mm): hit', out['hit'][2][0], 'miss', out['miss'][2][0], 'at t', t,
          '| miss gap at same t:', (np.abs(out['miss'][1][t][out['miss'][0][t] & cyl] - dB[out['miss'][0][t] & cyl]).min()
                                    if (out['miss'][0][t] & cyl).any() else 'no overlap'))


def CR(img):
    return img[0:96, 12:100]


def top_view():
    """6 枚目用：上から見た図。奥行きの画像から、円柱の高さの範囲にある画素を 3D に戻して、
    横位置（x）とカメラからの距離（z）で描く。カメラは下。"""
    h, s, a_hit, a_miss = pick_rule()
    K = np.asarray(h.attrs['K']); fx, cx = K[0, 0], K[0, 2]
    dB = h['scenes/initial_depth_mm'][s].astype(float)
    r_, g_, b_ = h['scenes/initial_rgb'][s].astype(int)
    cyl = ((b_ - np.maximum(r_, g_)) > 25) & (dB > 0)
    rows = np.nonzero(cyl.any(1))[0]; r0, r1 = rows.min(), rows.max()
    band = np.zeros_like(cyl); band[r0:r1 + 1] = True       # 円柱が写っている高さの帯だけ
    t = 16
    def pts(mask, depth):
        v, u = np.nonzero(mask & band & (depth > 0))
        z = depth[v, u] / 1000; x = (u - cx) * z / fx
        return x, z
    fig, ax = plt.subplots(figsize=(4.6, 4.6)); fig.patch.set_facecolor('#FFFFFF'); ax.set_facecolor('#FFFFFF')
    for name, a, col, lab in [('miss', a_miss, '#6E6663', 'Arm B'), ('hit', a_hit, RED, 'Arm A')]:
        m = h['actions/full_mask'][a][t] >= 128; d = h['actions/full_depth_mm'][a][t].astype(float)
        x, z = pts(m, d); ax.scatter(x, z, s=14, color=col, label=lab, zorder=3)
    x, z = pts(cyl, dB); ax.scatter(x, z, s=14, color='#2a5bd7', label='Cylinder (front surface)', zorder=2)
    ax.annotate('camera', xy=(0.5, 0.02), xycoords='axes fraction', ha='center', fontsize=13, color=INK2)
    ax.invert_yaxis()                                        # 遠いほど上、カメラは下
    ax.set_xlabel('left ← → right (m)', color=INK2, fontsize=12); ax.set_ylabel('distance from camera (m)', color=INK2, fontsize=12)
    for sp in ['top', 'right']: ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, fontsize=11, loc='upper left')
    fig.tight_layout(); fig.savefig(OUT / 'topview.png', dpi=150)
    print('saved topview')


def depth_rule_images():
    """6 枚目 3 コマ目用：ルールが実際に使ったデプスイメージ（シーン = 円柱、腕 A、腕 B）。
    同じ色の目盛り（近い = 明るい黄、遠い = 暗い紫）。黄枠 = 腕と円柱が重なる画素（2 コマ目の黄色と同じ）"""
    from matplotlib import cm
    h, s, a_hit, a_miss = pick_rule()
    t = 16
    dB = h['scenes/initial_depth_mm'][s].astype(float)
    r_, g_, b_ = h['scenes/initial_rgb'][s].astype(int)
    cyl = ((b_ - np.maximum(r_, g_)) > 25) & (dB > 0)
    arms = {}
    for n, a in (('A', a_hit), ('B', a_miss)):
        m = h['actions/full_mask'][a][t] >= 128; d = h['actions/full_depth_mm'][a][t].astype(float)
        arms[n] = (m, d)
    vals = np.concatenate([dB[cyl]] + [d[m] for m, d in arms.values()])
    lo, hi = np.percentile(vals, 1), np.percentile(vals, 99)
    cmap = cm.get_cmap('plasma_r')
    def paint(mask, depth, ov=None):
        img = np.ones((128, 128, 3)) * 0.93
        z = np.clip((depth - lo) / (hi - lo), 0, 1)
        img[mask] = cmap(z[mask])[:, :3]
        if ov is not None:                                   # 重なりの輪郭
            e = ov & ~(np.roll(ov, 1, 0) & np.roll(ov, -1, 0) & np.roll(ov, 1, 1) & np.roll(ov, -1, 1))
            img[e] = (0.1, 0.1, 0.1)
        return img
    save_img(up(CR(paint(cyl, dB)), 5), 'depth_cyl.png')
    for n, (m, d) in arms.items():
        save_img(up(CR(paint(m, d, m & cyl)), 5), f'depth_arm{n}.png')
    print('depth range (m):', lo / 1000, hi / 1000)
