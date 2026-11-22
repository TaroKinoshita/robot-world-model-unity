'''
外部レビューの追加確認 2（探索的、val だけ、test は使わない）。
Task 1 の腕全体モデル（数値・画像）について、同じ予測を 3 つの見方で分ける：
  (a) 並べる力：衝突全体の AUPRC（しきい値によらない）
  (b) しきい値 0.5 での判定：precision・recall・F1
  (c) matched pair：balanced（H5 と同じ）、AUROC（ずらしに強い）、偏り（両方同じ組での c_up − c_down の平均）、
      偏りを引いたあとの balanced（再中心化。偏りの量は val の「両方同じ組」から測るので、あくまで診断）
5 seed の平均 ± 標準偏差。

使い方: py -3.11 Learning/wm_rank_vs_pair.py   → Docs/analysis_20261123/rank_vs_pair_val.md
'''
import glob, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wm_eval
import wm_metrics_table as M
from wm_dataset import make_splits
from wm_h5_deep import items, stats

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / 'Episodes/_main_v1v2/_cache/wm_128x25.h5'
RUNS = ROOT / 'Docs/encoder_fix/results_main_v1v2_ckpt/preds'


def main():
    truth = wm_eval.load_truth(C)
    ids = [p.decode() if isinstance(p, bytes) else p for p in truth['pair_ids']]
    val = [ids.index(p) for p in make_splits(C)['val']]
    rows = {}
    for rep, lab in [('full_num', '腕全体・数値'), ('full_img', '腕全体・画像')]:
        per = []
        for f in sorted(glob.glob(str(RUNS / f'{rep}__*__val.npz'))):
            P = np.load(f)
            ep = P['ep']; c = truth['coll'][ep]; ok = (c >= 0) & (truth['task'][ep] == 1)
            m = M.cls_metrics(c[ok] == 1, P['coll'][ok])
            it = items(truth, P, val)
            s = stats(it)
            it_c = [(p, h, x - s['bias_same']) for p, h, x in it]      # 偏りを引く
            s_c = stats(it_c)
            per.append({'auprc': m['auprc'], 'precision': m['precision'], 'recall': m['recall'], 'f1': m['f1'],
                        'down': s['down'], 'up': s['up'], 'bal': s['bal'], 'auroc': s['auroc'], 'bias': s['bias_same'],
                        'bal_c': s_c['bal'], 'down_c': s_c['down'], 'up_c': s_c['up'], 'n': int(ok.sum())})
        rows[lab] = {k: (float(np.mean([p[k] for p in per])), float(np.std([p[k] for p in per]))) for k in per[0]}
        rows[lab]['seeds'] = len(per)
    f = lambda ms: f'{ms[0]:.3f} ± {ms[1]:.3f}'
    fs = lambda ms: f'{ms[0]:+.3f} ± {ms[1]:.3f}'
    L = ['# 衝突の「並べる力」「しきい値での判定」「matched pair の見分け」を分ける（Task 1、val、探索的）\n',
         '- 外部レビューの追加確認 2。保存済みの val の予測（`results_main_v1v2_ckpt/preds/*__val.npz`）を読むだけ。学習し直していない、test は使っていない',
         '- 5 seed の平均 ± 標準偏差。val 77 シーンペア',
         '- 偏り = 2 本とも同じ結果の組で、wrist_up 側の衝突確率 − wrist_down 側の衝突確率の平均（0 なら偏りなし）。再中心化 = その偏りを引いてから判定し直したもの。偏りを val で測って val に当てているので、性能ではなく「偏りで説明できる分」の診断\n',
         '## (a) 並べる力 と (b) しきい値 0.5 での判定（衝突全体）\n',
         '| モデル | AUPRC（並べる力） | precision | recall | F1 |', '|---|---|---|---|---|']
    for lab, r in rows.items():
        L.append(f'| {lab} | {f(r["auprc"])} | {f(r["precision"])} | {f(r["recall"])} | {f(r["f1"])} |')
    L += ['\n## (c) matched pair（片方だけ当たる組）\n',
          '| モデル | wrist_down 側が当たった組 | wrist_up 側が当たった組 | balanced | AUROC（ずらしに強い） | 偏り（up − down） | 再中心化後 down / up | 再中心化後 balanced |',
          '|---|---|---|---|---|---|---|---|']
    for lab, r in rows.items():
        L.append(f'| {lab} | {f(r["down"])} | {f(r["up"])} | {f(r["bal"])} | {f(r["auroc"])} | {fs(r["bias"])} | '
                 f'{r["down_c"][0]:.3f} / {r["up_c"][0]:.3f} | {f(r["bal_c"])} |')
    n, i = rows['腕全体・数値'], rows['腕全体・画像']
    L += ['\n## 読み方\n',
          f'- 並べる力（AUPRC）：数値 {n["auprc"][0]:.3f}、画像 {i["auprc"][0]:.3f}（差 {i["auprc"][0] - n["auprc"][0]:+.3f}）',
          f'- matched pair：balanced は数値 {n["bal"][0]:.3f}、画像 {i["bal"][0]:.3f}。偏りに強い AUROC では数値 {n["auroc"][0]:.3f}、画像 {i["auroc"][0]:.3f}',
          f'- 偏りを引くと、画像の balanced は {i["bal"][0]:.3f} → {i["bal_c"][0]:.3f}、数値は {n["bal"][0]:.3f} → {n["bal_c"][0]:.3f}']
    out = ROOT / 'Docs/analysis_20261123'; out.mkdir(parents=True, exist_ok=True)
    (out / 'rank_vs_pair_val.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
