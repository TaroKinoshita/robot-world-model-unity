'''
protocol 追記 14：action の時刻の取り方 3 条件（25 枚の等間隔 = 本番 / 10 Hz / 1 Hz）を、全タスクで 1 つの表にする。
指標は wm_metrics_table.py と同じ（しきい値 0.5、5 seed の平均 ± 標準偏差、混同行列は 5 seed の平均の件数）。
H5（matched pair の balanced accuracy）は、各条件の test_judgement.md（wm_test_judge.py の出力）から読む。
仮説の判定（H1〜H5）は 25 枚のまま。この表は追加の確認で、判定は変えない。

使い方: py -3.11 Learning/wm_sampling_table.py   → Docs/metrics_table/metrics_sampling.md と .json
'''
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wm_metrics_table as M

ROOT = M.ROOT
CONDS = [('25', '25 枚の等間隔（本番）', '', 'x25'),
         ('hz10', '10 Hz（0.1 秒ごと）', '_hz10', 'xhz10'),
         ('hz1', '1 Hz（1 秒ごと）', '_hz1', 'xhz1')]
RUNS_BASE = {'Docs/encoder_fix/results_main_v1v2_ckpt': 'Docs/encoder_fix/results_main'}   # Task 1 の 10 Hz・1 Hz は results_main_<hz>
FRAMES = {'Task 1': {'25': '25', 'hz10': '86〜123', 'hz1': '10〜14'},
          'Task 2': {'25': '25', 'hz10': '34', 'hz1': '5'},
          'Task 3': {'25': '25', 'hz10': '34', 'hz1': '5'}}


def runs_dir(runs, sfx):
    if not sfx:
        return runs
    return RUNS_BASE.get(runs, runs) + sfx


def read_h5(runs):
    t = (ROOT / runs / 'test_judgement.md').read_text(encoding='utf-8')
    out = {}
    for m in re.finditer(r'^\| (full_num|full_img) \| [0-9.]+ \[.*?\| \*\*([0-9.]+) \[([0-9.]+), ([0-9.]+)\]\*\* \|.*?\| \*\*(\w+)\*\* \|', t, re.M):
        out[m.group(1)] = {'bal': float(m.group(2)), 'lo': float(m.group(3)), 'hi': float(m.group(4)), 'verdict': m.group(5)}
    return out


def run():
    res = {}
    base = list(M.TASKS)
    for key, clab, sfx, cx in CONDS:
        for tname, runs, cache, *rest in base:
            r = runs_dir(runs, sfx)
            M.TASKS = [(tname, r, cache.replace('x25', cx), *rest)]
            T = M.run()[tname]
            T['h5'] = read_h5(r)
            T['runs'] = r
            res.setdefault(tname, {})[key] = T
    M.TASKS = base
    return res


def write(res):
    f = M.fmt
    L = ['# 時刻の取り方 3 条件の比較（test、4 モデル × 5 seed、protocol 追記 14）\n',
         '- action の入力（画像・数値とも同じ時刻）を、計画した軌道から 3 通りに取った：25 枚の等間隔（本番）、10 Hz（0.1 秒ごと）、1 Hz（1 秒ごと）。どちらも最初と最後の時刻を含む。',
         '- 条件ごとに同じ plan・同じ分割・同じ seed で学習し直し、test を 1 回だけ使った。変えたのは action の時刻だけ。',
         f'- しきい値は {M.THR} に固定。値は 5 seed の平均 ± 標準偏差。混同行列は 5 seed の平均の件数。1 件も「正」と予想しなかった seed は、precision・F1 を 0 として数える。',
         '- H5 は matched pair（手先の通り道が同じで腕の形だけ違う 2 本）の balanced accuracy（[ ] は 95% 区間、0.5 = 当てずっぽう）。腕全体のモデルだけで判定する。',
         '- 仮説の判定（H1〜H5）は本番（25 枚）のまま。この表は追加の確認で、判定は変えていない。\n']
    for tname, C in res.items():
        short = tname.split('（')[0]
        any_c = next(iter(C.values()))
        L.append(f'## {tname}\n')
        L.append('1 本の軌道あたりの枚数：' + '、'.join(f'{lab.split("（")[0]} {FRAMES[short][k]} 枚' for k, lab, _, _ in CONDS) + '\n')
        pr = any_c['models']['手先・数値']['coll']['pos_rate'][0]
        n = int(any_c['models']['手先・数値']['coll']['n'][0])
        L.append(f'### {any_c["collision_name"]}（test {n} 件、そのうち実際に起きた割合 {pr:.3f}）\n')
        L.append('| 時刻の取り方 | モデル | accuracy | precision | recall | F1 |')
        L.append('|---|---|---|---|---|---|')
        for k, lab, _, _ in CONDS:
            for rname, A in C[k]['models'].items():
                a = A['coll']
                L.append(f'| {lab} | {rname} | {f(a["acc"])} | {f(a["precision"])} | {f(a["recall"])} | {f(a["f1"])} |')
        L.append(f'| （比較） | 全部「正」と答える | {pr:.3f} | {pr:.3f} | 1.000 | {2 * pr / (pr + 1):.3f} |')
        L.append('\n混同行列（5 seed の平均の件数）\n')
        L.append('| 時刻の取り方 | モデル | 当たり：起きると予想して起きた（TP） | 空振り：起きると予想して起きなかった（FP） | 見逃し：起きないと予想して起きた（FN） | 当たり：起きないと予想して起きなかった（TN） |')
        L.append('|---|---|---|---|---|---|')
        for k, lab, _, _ in CONDS:
            for rname, A in C[k]['models'].items():
                a = A['coll']
                L.append(f'| {lab} | {rname} | {a["tp"][0]:.1f} | {a["fp"][0]:.1f} | {a["fn"][0]:.1f} | {a["tn"][0]:.1f} |')
        L.append('\n### H5：matched pair を区別できるか（balanced accuracy）\n')
        L.append('| 時刻の取り方 | 腕全体・数値 | 判定 | 腕全体・画像 | 判定 |')
        L.append('|---|---|---|---|---|')
        for k, lab, _, _ in CONDS:
            h = C[k]['h5']
            cell = lambda m: (f'{h[m]["bal"]:.3f} [{h[m]["lo"]:.3f}, {h[m]["hi"]:.3f}]', h[m]['verdict']) if m in h else ('—', '—')
            a, b = cell('full_num'), cell('full_img')
            L.append(f'| {lab} | {a[0]} | {a[1]} | {b[0]} | {b[1]} |')
        L.append('')
    L.append('## 元のファイル\n')
    L.append('| タスク | 25 枚 | 10 Hz | 1 Hz |')
    L.append('|---|---|---|---|')
    for tname, C in res.items():
        L.append(f'| {tname.split("（")[0]} | ' + ' | '.join(f'`{C[k]["runs"]}`' for k, *_ in CONDS) + ' |')
    d = ROOT / 'Docs/metrics_table'; d.mkdir(parents=True, exist_ok=True)
    (d / 'metrics_sampling.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    (d / 'metrics_sampling.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n'.join(L))


if __name__ == '__main__':
    write(run())
