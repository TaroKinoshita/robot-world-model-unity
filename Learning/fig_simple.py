'''
打ち合わせ・論文用の、やさしい図 3 枚（専門用語をなるべく使わない）。
  fig_io       : 何を入れて、何が出てくるか（② 入力 → 出力）
  fig_results  : 腕全体を見せると、ぶつかる予想は良くなるか（① 全タスク、本番 25 枚）
  fig_sampling : 時刻の取り方を変えても、結果は同じか（① 3 条件）
数値は Docs/metrics_table/metrics_all_tasks.json と metrics_sampling.json から読む。
出力: Docs/figures_simple/*.pdf（ベクター）と *.png。幅は A4 の本文幅（約 16 cm）、文字 11pt。

使い方: py -3.11 Learning/fig_simple.py
'''
import json
from pathlib import Path
import h5py, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'Docs/figures_simple'
W = 6.3                                   # inch（A4 の本文幅）
INK, INK2, MUTED = '#0b0b0b', '#52514e', '#9a998f'
HAND, ARM = '#eb6834', '#2a78d6'          # 手先だけ = orange、腕全体 = blue（検証済みの隣り合う 2 色）
plt.rcParams.update({'font.size': 11, 'font.family': 'DejaVu Sans', 'axes.edgecolor': MUTED, 'axes.labelcolor': INK2,
                     'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none'})
TASKS = [('Task 1（押す＋円柱）', 'Task 1', 'Push a box\n(cylinder nearby)'),
         ('Task 2（棚とりんご）', 'Task 2', 'Apple into\na shelf'),
         ('Task 3（前腕で押す）', 'Task 3', 'Push a box\nwith the forearm')]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f'{name}.pdf', bbox_inches='tight')
    fig.savefig(OUT / f'{name}.png', dpi=200, bbox_inches='tight')
    plt.close(fig)


# ---------- ② 入力 → 出力 ----------
def example():
    """Task 1 の test から、片方だけ円柱に当たる matched pair を 1 組選ぶ（腕が当たる方を使う）"""
    C = ROOT / 'Episodes/_main_v1v2/_cache/wm_128x25.h5'
    h = h5py.File(C, 'r'); E = h['episodes']
    task, mp, br, pidx, aidx, coll, sidx = (E[k][:] for k in ['task', 'mp', 'branch', 'pair_idx', 'action_idx', 'coll', 'scene_idx'])
    ids = [p.decode() for p in h['pairs/pair_id'][:]]
    sp = json.load(open(str(C).replace('.h5', '_splits.json')))
    for p in [ids.index(x) for x in sp['test']]:
        for m in np.unique(mp[(pidx == p) & (mp >= 0) & (task == 1)]):
            es = np.nonzero((pidx == p) & (mp == m) & (task == 1))[0]
            if len(es) == 2 and coll[es[0]] != coll[es[1]] and min(coll[es]) >= 0:
                e = es[coll[es] == 1][0]
                rgb = h['scenes/initial_rgb'][sidx[e]].transpose(1, 2, 0)
                mask = h['actions/full_mask'][aidx[e]] >= 128
                goal = h['scenes/goal_xz'][sidx[e]]
                return rgb, mask
    raise RuntimeError('no example')


def box(ax, x, y, w, h, text, fc='#f3f2ee', ec=MUTED, fs=11, weight='normal', color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.04', fc=fc, ec=ec, lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, weight=weight, color=color, linespacing=1.3)


def arrow(ax, x0, y0, x1, y1):
    ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='-|>', color=INK2, lw=1.4))


def fig_io():
    rgb, mask = example()
    fig = plt.figure(figsize=(W, 3.6))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 10); ax.set_ylim(-0.8, 5.7); ax.axis('off')
    # 入力（左）
    ax.text(1.55, 5.45, 'What goes in', ha='center', fontsize=11, weight='bold', color=INK)
    ia = fig.add_axes([0.07, 0.56, 0.21, 0.33]); ia.imshow(rgb); ia.axis('off')
    ia.text(0.5, -0.04, '1. The scene before moving\n(camera picture + depth) and the goal', transform=ia.transAxes, ha='center', va='top', fontsize=9.5, color=INK2)
    # action：3 時刻の腕の形を重ねて描く
    ib = fig.add_axes([0.07, 0.12, 0.21, 0.24])
    T = mask.shape[0]; canvas = np.ones((128, 128, 3))
    for k, t in enumerate([0, T // 2, T - 1]):
        a = 0.35 + 0.3 * k
        canvas[mask[t]] = (1 - a) * canvas[mask[t]] + a * np.array([0x2a, 0x78, 0xd6]) / 255
    ib.imshow(canvas[20:110]); ib.axis('off')
    ib.text(0.5, -0.04, '2. The planned motion\n(arm drawn at each moment,\nor the same motion as numbers)', transform=ib.transAxes, ha='center', va='top', fontsize=9.5, color=INK2)
    # モデル（中央）
    box(ax, 5.05, 2.15, 1.6, 1.4, 'World\nmodel', fc='#e6eef9', ec=ARM, fs=12, weight='bold')
    arrow(ax, 3.1, 3.9, 5.0, 3.1); arrow(ax, 3.1, 1.3, 5.0, 2.6)
    # 出力（右）
    ax.text(8.4, 5.45, 'What comes out', ha='center', fontsize=11, weight='bold', color=INK)
    outs = ['Where will the box\nend up?', 'Will the arm hit\nsomething?', 'Will the box reach\nthe goal?']
    for i, t in enumerate(outs):
        y = 3.85 - i * 1.45
        box(ax, 7.2, y, 2.45, 1.1, t, fs=10)
        arrow(ax, 6.7, 2.85, 7.15, y + 0.55)
    ax.text(5.85, 2.0, 'predicts the result\nbefore the robot moves', ha='center', va='top', fontsize=9, color=MUTED, style='italic')
    save(fig, 'fig_io')


# ---------- ① 結果 ----------
def f1(T, model):
    return T['models'][model]['coll']['f1'][0], T['models'][model]['coll']['pos_rate'][0]


def fig_results():
    res = json.load(open(ROOT / 'Docs/metrics_table/metrics_all_tasks.json', encoding='utf-8'))
    fig, axs = plt.subplots(1, 3, figsize=(W, 2.9), sharey=True)
    for ax, (key, short, desc) in zip(axs, TASKS):
        T = res[key]
        x = np.arange(2); wbar = 0.34
        for j, (lab, col, models) in enumerate([('Hand only', HAND, ['手先・数値', '手先・画像']),
                                                ('Whole arm', ARM, ['腕全体・数値', '腕全体・画像'])]):
            v = [f1(T, m)[0] for m in models]
            bars = ax.bar(x + (j - 0.5) * (wbar + 0.03), v, wbar, color=col, label=lab, zorder=2)
            for b, val in zip(bars, v):
                ax.text(b.get_x() + b.get_width() / 2, val + 0.02, f'{val:.2f}', ha='center', fontsize=7.5, color=INK2)
        pr = f1(T, '手先・数値')[1]
        base = 2 * pr / (pr + 1)
        ax.axhline(base, color=MUTED, ls='--', lw=1.2, zorder=1, label='Always answers "hit" (no model)')
        ax.set_xticks(x); ax.set_xticklabels(['Numbers', 'Pictures'])
        ax.set_title(f'{short}\n{desc}', fontsize=9.5, color=INK, loc='left')
        ax.set_ylim(0, 1.05); ax.grid(axis='y', color='#e8e7e2', lw=0.8, zorder=0); ax.tick_params(length=0)
    axs[0].set_ylabel('How well it predicts a hit\n(F1 score, 1 = perfect)', fontsize=9.5)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=9, loc='lower center', bbox_to_anchor=(0.5, -0.1), ncol=3)
    save(fig, 'fig_results')


def fig_sampling():
    res = json.load(open(ROOT / 'Docs/metrics_table/metrics_sampling.json', encoding='utf-8'))
    conds = [('hz1', '1 / s'), ('25', '25 even'), ('hz10', '10 / s')]
    fig, axs = plt.subplots(1, 3, figsize=(W, 2.6), sharey=True)
    for ax, (key, short, _) in zip(axs, TASKS):
        C = res[key]
        for lab, col, model, mk in [('Whole arm', ARM, '腕全体・数値', 'o'), ('Hand only', HAND, '手先・数値', 'o')]:
            v = [C[k]['models'][model]['coll']['f1'][0] for k, _ in conds]
            ax.plot(range(3), v, color=col, lw=2, marker=mk, ms=7, mec='white', mew=1.5, label=lab, zorder=3)
        ax.set_xticks(range(3)); ax.set_xticklabels([c for _, c in conds], fontsize=8.5)
        ax.set_title(short, fontsize=10, color=INK, loc='left')
        ax.set_ylim(0, 1.0); ax.grid(axis='y', color='#e8e7e2', lw=0.8, zorder=0); ax.tick_params(length=0)
    axs[0].set_ylabel('How well it predicts a hit\n(F1 score)', fontsize=9.5)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=9, loc='lower center', bbox_to_anchor=(0.5, -0.22), ncol=2)
    axs[1].set_title('Task 2 (lines overlap)', fontsize=10, color=INK, loc='left')
    fig.text(0.5, -0.06, 'How often the planned motion is shown to the model', ha='center', fontsize=9.5, color=INK2)
    save(fig, 'fig_sampling')


if __name__ == '__main__':
    fig_io(); fig_results(); fig_sampling()
    print('saved to', OUT)
