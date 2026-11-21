'''
全タスクの test の予測（保存済み、preds_test/）から、分類の指標を計算し直して 1 つの表にする。
モデルは学習し直さない。しきい値は 0.5 に固定（データを見て選んでいない）。記述のための指標で、仮説の判定は変えない。

- 衝突（Task 1: 円柱への衝突、Task 2: 保護停止、Task 3: 箱との接触）と、ゴール到達（予測位置から、protocol 追記 6）
- accuracy / balanced accuracy / precision / recall / F1 / AUPRC / AUROC と混同行列（5 seed の平均の件数）
- 物体の最終位置の誤差（mm）と mask の IoU
- 比べる相手: 正例の割合（全部「正」と答えた場合の precision）

使い方: py -3.11 Learning/wm_metrics_table.py   → Docs/metrics_table/metrics_all_tasks.md と .json
'''
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wm_eval

ROOT = Path(__file__).resolve().parent.parent
# goal の予測: Task 1 は予測した最終位置から（protocol 追記 6）。Task 2・3 は学習した goal の出力（goal_head）。
#   Task 3 の goal は「箱が倒れた」で、ゴール座標は箱の最初の位置なので、「予測位置がゴールに近い」は goal と逆の意味になる
TASKS = [('Task 1（押す＋円柱）', 'Docs/encoder_fix/results_main_v1v2_ckpt', 'Episodes/_main_v1v2/_cache/wm_128x25.h5', 'main', '円柱への衝突', 'goal', 'ゴール到達（予測位置から、追記 6）'),
         ('Task 2（棚とりんご）', 'Docs/encoder_fix/results_t2', 'Episodes/_task2_v1/_cache/wm_128x25.h5', 't2', '保護停止', 'goal_head', 'りんごがかごに入った（goal の出力）'),
         ('Task 3（前腕で押す）', 'Docs/encoder_fix/results_t3', 'Episodes/_task3_v1/_cache/wm_128x25.h5', 't3', '箱との接触', 'goal_head', '箱が倒れた（goal の出力）')]
REPS = [('eef_num', '手先・数値'), ('full_num', '腕全体・数値'), ('eef_img', '手先・画像'), ('full_img', '腕全体・画像')]
THR = 0.5


def auroc(y, s):
    y = np.asarray(y, bool); s = np.asarray(s, float)
    if y.all() or (~y).all():
        return np.nan
    r = np.argsort(np.argsort(s, kind='mergesort'), kind='mergesort').astype(float) + 1
    for v in np.unique(s):                      # 同じ値は順位を平均
        m = s == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    n1 = y.sum(); n0 = (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def cls_metrics(y, s):
    y = np.asarray(y, bool); p = np.asarray(s) >= THR
    tp = int((p & y).sum()); fp = int((p & ~y).sum()); fn = int((~p & y).sum()); tn = int((~p & ~y).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0     # 1 件も「正」と予想しなかったら 0（sklearn の zero_division=0 と同じ）
    rec = tp / (tp + fn) if tp + fn else np.nan
    spec = tn / (tn + fp) if tn + fp else np.nan
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {'acc': (tp + tn) / len(y), 'bal_acc': (rec + spec) / 2, 'precision': prec, 'recall': rec, 'specificity': spec,
            'f1': f1, 'auprc': wm_eval.average_precision(y, s), 'auroc': auroc(y, s),
            'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn, 'n': len(y), 'pos_rate': float(y.mean())}


def run():
    out = {}
    for tname, runs, cache, tag, cname, gkey, gname in TASKS:
        truth = wm_eval.load_truth(ROOT / cache)
        out[tname] = {'collision_name': cname, 'goal_name': gname, 'models': {}}
        for rep, rname in REPS:
            files = sorted((ROOT / runs / 'preds_test').glob(f'{rep}__*{tag}.npz'))
            per = []
            for f in files:
                P = np.load(f)
                ep = P['ep']
                c = truth['coll'][ep]; cv = c >= 0
                m_coll = cls_metrics(c[cv] == 1, P['coll'][cv])
                m_goal = cls_metrics(truth['goal'][ep] == 1, P[gkey])
                err = np.linalg.norm(P['final_pos'] - truth['final_pos'][ep], axis=1) * 1000
                per.append({'coll': m_coll, 'goal': m_goal, 'pos_err_mm': float(np.mean(err)),
                            'mask_iou': float(np.nanmean(P['mask_iou_ep']))})
            agg = {}
            for k in ['coll', 'goal']:
                agg[k] = {m: (float(np.nanmean([p[k][m] for p in per])), float(np.nanstd([p[k][m] for p in per])))
                          for m in per[0][k]}
            for k in ['pos_err_mm', 'mask_iou']:
                agg[k] = (float(np.mean([p[k] for p in per])), float(np.std([p[k] for p in per])))
            agg['n_seeds'] = len(per)
            out[tname]['models'][rname] = agg
    return out


def fmt(ms, nd=3):
    m, s = ms
    return f'{m:.{nd}f} ± {s:.{nd}f}'


def write(res):
    """表は、打ち合わせで決めた最小の構成: accuracy・precision・recall・F1 ＋ 混同行列 ＋ 比較の 1 行（全部「正」と答えた場合）。
    ほかの指標（balanced accuracy・AUPRC・AUROC、位置の誤差・mask IoU）は json に残す"""
    L = ['# 全タスクの指標（test、4 モデル × 5 seed）\n',
         '- 保存してある test の予測から計算し直した。モデルは学習し直していない。',
         '- action の入力：計画した軌道を、最初と最後を含めて等間隔の 25 時刻に区切ったもの（画像・数値とも同じ時刻）。',
         f'- しきい値は {THR} に固定（データを見て選んでいない）。値は 5 seed の平均 ± 標準偏差。混同行列は 5 seed の平均の件数。1 件も「正」と予想しなかった seed は、precision・F1 を 0 として数える。',
         '- 「全部『正』と答える」は、何も考えずに全部「起きる」と答えた場合の値。正例が多いタスク（Task 2）では、これでも accuracy・F1 が高く出る。',
         '- 仮説の判定（H1〜H5）は、各タスクの test_judgement.md のまま。この表で判定は変えていない。\n']
    for tname, T in res.items():
        L.append(f'## {tname}\n')
        first = next(iter(T['models'].values()))
        for key, label in [('coll', T['collision_name']), ('goal', T['goal_name'])]:
            pr = first[key]['pos_rate'][0]
            n = int(first[key]['n'][0])
            L.append(f'### {label}（test {n} 件、そのうち実際に起きた割合 {pr:.3f}）\n')
            L.append('| モデル | accuracy | precision | recall | F1 |')
            L.append('|---|---|---|---|---|')
            for rname, A in T['models'].items():
                a = A[key]
                L.append(f'| {rname} | {fmt(a["acc"])} | {fmt(a["precision"])} | {fmt(a["recall"])} | {fmt(a["f1"])} |')
            L.append(f'| （比較）全部「正」と答える | {pr:.3f} | {pr:.3f} | 1.000 | {2 * pr / (pr + 1):.3f} |')
            L.append('\n混同行列（5 seed の平均の件数）\n')
            L.append('| モデル | 当たり：起きると予想して起きた（TP） | 空振り：起きると予想して起きなかった（FP） | 見逃し：起きないと予想して起きた（FN） | 当たり：起きないと予想して起きなかった（TN） |')
            L.append('|---|---|---|---|---|')
            for rname, A in T['models'].items():
                a = A[key]
                L.append(f'| {rname} | {a["tp"][0]:.1f} | {a["fp"][0]:.1f} | {a["fn"][0]:.1f} | {a["tn"][0]:.1f} |')
            L.append('')
    d = ROOT / 'Docs/metrics_table'; d.mkdir(parents=True, exist_ok=True)
    (d / 'metrics_all_tasks.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    (d / 'metrics_all_tasks.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n'.join(L))


if __name__ == '__main__':
    write(run())
