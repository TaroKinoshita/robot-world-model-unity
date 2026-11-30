'''
protocol 追記 15・16（探索的、test は使わない）: CNN の作りの比較。⑦ 数値の mid（敷きつめ）・⑧ 手先・画像の mid も（追記 16）。今の本番（① late fusion、自作 5 層）と
② res18・③ mid・④ fused_nogoal（腕全体・画像）、⑥ 腕全体・数値 res18 を、H5 評価専用セット（主）と val で比べる。
H5 の balanced（主）と AUROC（副）は wm_fused_compare と同じ計算。CI はシーンペア単位の対応ありブートストラップ 2000 回。
②〜④ の H5 セットの balanced の差には、ブートストラップの両側 p 値で Holm の補正もかける。

    py -3.11 Learning/wm_cnn_compare.py
'''
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'Learning'))
import wm_eval                                       # noqa: E402
from wm_dataset import make_splits, load_excluded    # noqa: E402
from wm_h5_deep import items                         # noqa: E402
from wm_fused_compare import stats                   # noqa: E402

BASE = ROOT / 'Docs/encoder_fix/results_main_v1v2_ckpt'
CNN = ROOT / 'Docs/encoder_fix/results_cnn_cmp'
FUSED = ROOT / 'Docs/encoder_fix/results_fused_ss5'
NB = 2000
# (名前, rep, 予測の置き場（H5 セット / val）, ファイル名の頭, 末尾)
ARMS = {
    '① 本番（自作 5 層、late）': ('full_img', BASE, 'full_img__base__', '__main'),
    '② ResNet-18（late）': ('full_img', CNN, 'full_img__res18__', '__cnn'),
    '③ mid fusion': ('full_img', CNN, 'full_img__mid__', '__cnn'),
    '④ early fusion（ゴールの絵なし）': ('full_img', CNN, 'full_img__fused_nogoal__', '__cnn'),
    '（参考）early fusion（ゴールの絵あり、追記 11）': ('full_img', FUSED, 'full_img__fused__', '__fused'),
    '（参考）数値・本番': ('full_num', BASE, 'full_num__base__', '__main'),
    '⑥ 数値・シーンだけ ResNet-18': ('full_num', CNN, 'full_num__res18__', '__cnn'),
    '⑦ 数値・mid（敷きつめ、追記 16）': ('full_num', CNN, 'full_num__mid_tile__', '__cnn'),
    '（参考）手先・画像・本番': ('eef_img', BASE, 'eef_img__base__', '__main'),
    '⑧ 手先・画像・mid（追記 16）': ('eef_img', CNN, 'eef_img__mid__', '__cnn'),
}
EXTRA = [('⑦ 数値・mid（敷きつめ、追記 16）', '③ mid fusion')]   # 同じ形式の本番以外と比べる組
TESTED = ['② ResNet-18（late）', '③ mid fusion', '④ early fusion（ゴールの絵なし）']
REF = {'full_img': '① 本番（自作 5 層、late）', 'full_num': '（参考）数値・本番', 'eef_img': '（参考）手先・画像・本番'}


def load(arm, where):
    rep, d, head, tail = ARMS[arm]
    if where == 'h5':
        fs = sorted((d / 'preds_h5_v1').glob(f'{head}*{tail}.npz'))
    elif d == BASE:
        fs = sorted((d / 'preds').glob(f'{head}*{tail}__val.npz'))
    elif d == FUSED:
        fs = sorted((d / 'preds_val').glob(f'{head}*{tail}.npz'))
    else:
        fs = sorted((d / 'preds').glob(f'{head}*{tail}__val.npz'))
    return [dict(np.load(f)) for f in fs]


def table(name, truth, pairs, arms):
    vp = np.array(sorted(pairs)); rng = np.random.default_rng(0)
    draws = rng.integers(0, len(vp), size=(NB, len(vp)))
    its = {a: [items(truth, p, vp) for p in load(a, name)] for a in arms}
    its = {a: v for a, v in its.items() if v}
    w1 = {int(p): 1.0 for p in vp}
    mean = lambda il, w: np.array([stats(i, w) for i in il]).mean(0)
    pt = {a: mean(v, w1) for a, v in its.items()}
    bt = {a: [] for a in its}
    for b in range(NB):
        w = {}
        for p in vp[draws[b]]:
            w[int(p)] = w.get(int(p), 0.0) + 1.0
        for a, v in its.items():
            bt[a].append(mean(v, w))
    bt = {a: np.array(v) for a, v in bt.items()}
    ci = lambda x: f'[{np.nanpercentile(x, 2.5):.3f}, {np.nanpercentile(x, 97.5):.3f}]'
    rows, res = [], {}
    for a in its:
        rep = ARMS[a][0]; ref = REF[rep]
        r = {'n_seed': len(its[a]), 'bal': float(pt[a][0]), 'auroc': float(pt[a][1]),
             'per_seed_bal': [float(stats(i, w1)[0]) for i in its[a]]}
        diff = '—'
        if a != ref and ref in its:
            d = bt[a][:, 0] - bt[ref][:, 0]; dd = pt[a][0] - pt[ref][0]
            p = float(min(1.0, 2 * min((d <= 0).mean(), (d >= 0).mean())))
            r.update(diff=float(dd), diff_lo=float(np.nanpercentile(d, 2.5)), diff_hi=float(np.nanpercentile(d, 97.5)), p=p)
            diff = f'{dd:+.3f} {ci(d)}'
        res[a] = r
        rows.append(f'| {a} | {len(its[a])} | {pt[a][0]:.3f} {ci(bt[a][:, 0])} | {diff} | {pt[a][1]:.3f} | '
                    + ' / '.join(f'{x:.3f}' for x in r['per_seed_bal']) + ' |')
    for a, b in EXTRA:
        if a in its and b in its:
            d = bt[a][:, 0] - bt[b][:, 0]; dd = pt[a][0] - pt[b][0]
            p = float(min(1.0, 2 * min((d <= 0).mean(), (d >= 0).mean())))
            res[f'{a} − {b}'] = dict(diff=float(dd), diff_lo=float(np.nanpercentile(d, 2.5)), diff_hi=float(np.nanpercentile(d, 97.5)), p=p)
            rows.append(f'| {a} − {b} | | | {dd:+.3f} {ci(d)} | | |')
    md = [f'### {"H5 評価専用セット" if name == "h5" else "val"}（{len(vp)} シーンペア）', '',
          '*手先のモデルは matched pair の 2 本に同じ入力を受けるので、手先の行の balanced は判断に使わない（追記 16）。*', '',
          '| 作り | seed | balanced（主） | 差（− 同じ形式の本番） | AUROC（副） | seed ごとの balanced |', '|---|---|---|---|---|---|', *rows, '']
    return '\n'.join(md), res


def holm(res):
    ps = sorted([(res[a]['p'], a) for a in TESTED if a in res and 'p' in res[a]])
    m = len(ps); out = {}; run = 0.0
    for i, (p, a) in enumerate(ps):
        run = max(run, min(1.0, (m - i) * p)); out[a] = run
    return out


def verdict(r, padj=None):
    if r['diff_lo'] > 0:
        v = '良くなった'
    elif r['diff_hi'] < 0:
        v = '悪くなった'
    else:
        v = '差は分からない'
    if padj is not None:
        v += f'（Holm 補正後 p = {padj:.3f}）'
    return v


def val_metrics():
    '''val の衝突 AUPRC（Task B）・位置の誤差（Task A）、5 seed の平均 ± 標準偏差（学習のときの runs/*.json）と、パラメータ数・best epoch'''
    out = {}
    for a, (rep, d, head, tail) in ARMS.items():
        fs = sorted((d / 'runs').glob(f'{head}*{tail}.json'))
        if not fs:
            continue
        R = [json.loads(f.read_text(encoding='utf-8')) for f in fs]
        g = lambda f: np.array([f(r) for r in R], float)
        out[a] = {'n': len(R), 'params': R[0]['params'], 'coll': g(lambda r: r['val']['B']['coll_auprc']),
                  'pos': g(lambda r: r['val']['A']['pos_err_mm']), 'goal': g(lambda r: r['val']['A']['goal_from_pos_auprc']), 'best': g(lambda r: r['best_epoch'] or np.nan),
                  'sec': g(lambda r: r['train_sec'])}
    md = ['### val のほかの指標（学習のときの記録、5 seed の平均 ± 標準偏差）', '',
          '| 作り | パラメータ数 | 衝突 AUPRC（Task B） | 位置の誤差 mm（Task A） | goal AUPRC（Task A、予測位置から） | best epoch | 学習時間（分） |', '|---|---|---|---|---|---|---|']
    for a, v in out.items():
        f = lambda x, k=3: f'{np.nanmean(x):.{k}f} ± {np.nanstd(x):.{k}f}'
        md.append(f"| {a} | {v['params']:,} | {f(v['coll'])} | {f(v['pos'], 1)} | {f(v['goal'])} | {f(v['best'], 1)} | {np.nanmean(v['sec']) / 60:.1f} |")
    md += ['', '#### 腕全体 − 手先（画像、val、5 seed の平均の差。記述だけ、H1・H2 の判定はしない。追記 16）', '',
           '| 合わせ方 | 衝突 AUPRC の差（Task B） | 位置の誤差の差 mm（Task A、負 = 腕全体が良い） | goal AUPRC の差（Task A） |', '|---|---|---|---|']
    for lab, fa, ea in [('late（本番）', '① 本番（自作 5 層、late）', '（参考）手先・画像・本番'), ('mid fusion', '③ mid fusion', '⑧ 手先・画像・mid（追記 16）')]:
        if fa in out and ea in out:
            dm = lambda k: np.nanmean(out[fa][k]) - np.nanmean(out[ea][k])
            md.append(f"| {lab} | {dm('coll'):+.3f} | {dm('pos'):+.1f} | {dm('goal'):+.3f} |")
    return '\n'.join(md) + '\n', {a: {k: (x.tolist() if hasattr(x, 'tolist') else x) for k, x in v.items()} for a, v in out.items()}


def main():
    md = ['# CNN の作りの比較（protocol 追記 15・16、探索的、test は使っていない）', '',
          '- 主な判断：H5 評価専用セットの balanced の、同じ形式の本番との差の 95% CI（下限 > 0 = 良くなった、上限 < 0 = 悪くなった）', '']
    h5c = ROOT / 'Episodes/_h5_v1/_cache/wm_128x25.h5'
    t = wm_eval.load_truth(h5c); ex, _ = load_excluded(h5c)
    s, rh = table('h5', t, [i for i, p in enumerate(t['pair_ids']) if p not in ex], list(ARMS))
    md.append(s)
    adj = holm(rh)
    md += ['#### 判断（主、H5 評価専用セット）', '']
    for a in TESTED + ['⑥ 数値・シーンだけ ResNet-18', '⑦ 数値・mid（敷きつめ、追記 16）'] + [f'{x} − {y}' for x, y in EXTRA]:
        if a in rh and 'diff' in rh[a]:
            md.append(f'- {a}：**{verdict(rh[a], adj.get(a))}** — 差 {rh[a]["diff"]:+.3f} [{rh[a]["diff_lo"]:+.3f}, {rh[a]["diff_hi"]:+.3f}]')
    md.append('')
    mc = ROOT / 'Episodes/_main_v1v2/_cache/wm_128x25.h5'
    t = wm_eval.load_truth(mc)
    s, rv = table('val', t, [t['pair_ids'].index(p) for p in make_splits(mc)['val']], list(ARMS))
    md.append(s)
    s, vm = val_metrics()
    md.append(s)
    text = '\n'.join(md)
    CNN.mkdir(parents=True, exist_ok=True)
    (CNN / 'compare.md').write_text(text, encoding='utf-8')
    (CNN / 'compare.json').write_text(json.dumps({'h5': rh, 'val': rv, 'holm': adj, 'val_metrics': vm}, indent=1, ensure_ascii=False), encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
