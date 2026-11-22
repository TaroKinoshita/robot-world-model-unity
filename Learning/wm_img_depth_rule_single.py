'''
学習なしの depth ルール（wm_img_depth_rule.py）を、モデルと同じ入力だけで回し直す（外部レビューの追加確認 1、探索的）。
- 元のルールは、円柱の画素を「円柱がないシーン（Task A）との depth の差」から取っていた = モデルが見ていない情報
- ここでは、モデルに入る Task B の初期 RGB-D 1 枚だけから、色のしきい値で円柱を取り出す
  - 円柱は青い。score = B − max(R, G)。しきい値は train のシーンだけで、差分マスクとの IoU が最大になる値に固定する
- 同じ val / test のペアで、差分マスク版と 1 枚版を並べる。円柱が取れなかった組も数える（「引き分け」= 0.5 点）

使い方: py -3.11 Learning/wm_img_depth_rule_single.py
'''
import sys
from pathlib import Path
import h5py, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from wm_dataset import make_splits

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / 'Episodes/_main_v1v2/_cache/wm_128x25.h5'


def color_score(rgb):                       # rgb: (3, H, W) uint8
    r, g, b = rgb.astype(int)
    return b - np.maximum(r, g)


def load(h):
    ids = [p.decode() for p in h['pairs/pair_id'][:]]
    return ids, h['scenes/pair_idx'][:], h['scenes/task'][:]


def scenes(spair, st, p):
    return np.nonzero((spair == p) & (st == 1))[0][0], np.nonzero((spair == p) & (st == 0))[0][0]


def fit_threshold(h, train_pairs):
    _, spair, st = load(h)
    SD, RGB = h['scenes/initial_depth_mm'], h['scenes/initial_rgb']
    data = []
    for p in train_pairs:
        sB, sA = scenes(spair, st, p)
        dB = SD[sB].astype(int); dA = SD[sA].astype(int)
        data.append((color_score(RGB[sB]), (np.abs(dB - dA) > 5) & (dB > 0), dB > 0))
    best = None
    for t in range(10, 160, 5):
        inter = sum(((s > t) & v & m).sum() for s, m, v in data)
        union = sum((((s > t) & v) | m).sum() for s, m, v in data)
        iou = inter / union
        if best is None or iou > best[1]:
            best = (t, iou)
    return best


def evaluate(h, pairs, thr):
    _, spair, st = load(h)
    E = h['episodes']
    task = E['task'][:]; mp = E['mp'][:]; br = E['branch'][:]; pidx = E['pair_idx'][:]; aidx = E['action_idx'][:]; coll = E['coll'][:]
    SD, RGB = h['scenes/initial_depth_mm'], h['scenes/initial_rgb']
    res = {'diff': {0: [], 1: []}, 'single': {0: [], 1: []}}
    ious, empty = [], 0
    for p in pairs:
        sB, sA = scenes(spair, st, p)
        dB = SD[sB].astype(int); dA = SD[sA].astype(int)
        masks = {'diff': (np.abs(dB - dA) > 5) & (dB > 0),
                 'single': (color_score(RGB[sB]) > thr) & (dB > 0)}
        u = (masks['diff'] | masks['single']).sum()
        ious.append((masks['diff'] & masks['single']).sum() / u if u else 1.0)
        empty += int(masks['single'].sum() == 0)
        for m in np.unique(mp[(pidx == p) & (mp >= 0) & (task == 1)]):
            es = np.nonzero((pidx == p) & (mp == m) & (task == 1))[0]
            if len(es) != 2 or (coll[es] < 0).any() or coll[es[0]] == coll[es[1]]:
                continue
            hit = 1 if coll[es[br[es] == 1][0]] == 1 else 0
            for name, cyl in masks.items():
                g = {}
                for e in es:
                    fm = h['actions/full_mask'][aidx[e]] >= 128; fd = h['actions/full_depth_mm'][aidx[e]].astype(int)
                    ov = fm & cyl[None]
                    gs = [np.abs(fd[t][ov[t]] - dB[ov[t]]).min() for t in range(fd.shape[0]) if ov[t].any()]
                    g[int(br[e])] = min(gs) if gs else 9999
                pred = 1 if g[1] < g[0] else (0 if g[0] < g[1] else 0.5)
                res[name][hit].append(float(pred == hit) if pred != 0.5 else 0.5)
    return res, float(np.mean(ious)), empty


def main():
    h = h5py.File(C, 'r')
    ids, _, _ = load(h)
    sp = make_splits(C)
    tr = [ids.index(p) for p in sp['train']]
    thr, iou = fit_threshold(h, tr)
    print(f'しきい値（train {len(tr)} ペアで決めた）: B − max(R, G) > {thr}、train の IoU {iou:.3f}')
    L = ['# 学習なしの depth ルール：モデルと同じ入力（初期 RGB-D 1 枚）で回し直す（探索的、外部レビューの追加確認 1）\n',
         f'- 円柱の取り出し方：Task B の初期 RGB だけで、B − max(R, G) > {thr}（しきい値は train {len(tr)} ペアで、差分マスクとの IoU が最大になる値に固定。train の IoU {iou:.3f}）',
         '- 比べる相手：元のルール（円柱を Task A との depth の差から取る = モデルが見ていない情報を使う）',
         '- 対象：片方だけ衝突する matched pair（Task 1）。腕と円柱が画面上で重なる画素の depth の差が小さい方を「衝突する側」とする。差が同じなら 0.5 点\n',
         '| データ | 円柱の取り方 | 円柱 mask の IoU（差分との一致） | 円柱が取れなかったシーン | wrist_down 側が衝突 | wrist_up 側が衝突 | **balanced** |',
         '|---|---|---|---|---|---|---|']
    for split in ['val', 'test']:
        pairs = [ids.index(p) for p in sp[split]]
        res, miou, empty = evaluate(h, pairs, thr)
        for name, lab in [('diff', 'Task A との差（元のルール）'), ('single', '初期 RGB-D 1 枚（モデルと同じ入力）')]:
            d, u = np.mean(res[name][0]), np.mean(res[name][1])
            L.append(f'| {split}（{len(pairs)} シーンペア） | {lab} | {"—" if name == "diff" else f"{miou:.3f}"} | {"—" if name == "diff" else empty} | '
                     f'{d:.3f}（{len(res[name][0])} 組） | {u:.3f}（{len(res[name][1])} 組） | **{(d + u) / 2:.3f}** |')
    out = ROOT / 'Docs/analysis_20261123'; out.mkdir(parents=True, exist_ok=True)
    (out / 'depth_rule_single_image.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
