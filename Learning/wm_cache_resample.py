'''
protocol 追記 14: 今のキャッシュ（25 枚の等間隔）の action だけを、別の時刻の取り方に差し替えた新しいキャッシュを作る。
初期画像・ゴール・ラベル・episode・pair は元のキャッシュのまま（分け方も同じになる）。

- 画像：Unity の ActionRerenderer が描き直した 256 px の depth（<candidate>/actions_rerender/hz10.bin.gz）から、
  元と同じ縮め方（wm_cache.down_area / down_depth）で 128 px にする。mask は depth > 0 → 255（記録のときと同じ条件）
- 時刻：hz10 = step 0, 5, 10, … と最後の step。hz1 = そのうち step 0, 50, 100, … と最後の step
- 数値：50 Hz の全 step（元のキャッシュの eef_num・full_num）はそのまま。raster_steps を新しい時刻にする
  （wm_dataset の num_steps="raster" で、その時刻だけ取り出す）
- 枚数が action ごとに違うので、タスクの中で最も多い枚数まで後ろを 0 で埋める。本当の枚数は actions/raster_len。
  raster_steps の埋めた所は最後の step（wm_dataset は raster_len までしか使わない）
- matched pair の EEF：元のキャッシュと同じく、共有先（eef_shared_from ≥ 0）には共有元の EEF 画像を入れる
- action の番号 → candidate のフォルダは、元のキャッシュを作ったときと同じ順番（ペアの順 × candidates.json の順）で
  たどり直す。数値の長さ（num_len）と最初の step の関節角が CSV と一致することを、全 action で確かめる

使い方:
  py -3.11 Learning/wm_cache_resample.py --cache Episodes/_task2_v1/_cache/wm_128x25.h5 --mode hz10
  → Episodes/_task2_v1/_cache/wm_128xhz10.h5
'''
import argparse
import csv
import datetime as dt
import json
import os
import sys
from pathlib import Path

import h5py
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wm_cache import down_area, down_depth    # noqa: E402
from wm_rerender import read_rerender         # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def candidate_dirs(h):
    """元のキャッシュの action の順番に、candidate のフォルダを並べる（wm_cache / wm_cache_t2 / t3 と同じたどり方）"""
    roots = [Path(r) for r in h.attrs['source_root'].split(';')]
    scene_ids = [s.decode() for s in h['scenes/scene_id'][:]]
    task = h['scenes/task'][:]
    n_pairs = len(h['pairs/pair_id'])
    out = []
    for pi in range(n_pairs):
        sid = scene_ids[2 * pi]                       # task 0 の行（Task 1 では Task A のシーン。action は A/B で同じ）
        assert task[2 * pi] == 0
        sd = next((r / sid for r in roots if (r / sid).is_dir()), None)
        if sd is None:
            sys.exit(f'シーンのフォルダが無い: {sid}')
        cands = json.loads((sd / 'candidates.json').read_text(encoding='utf-8'))['candidates']
        out += [sd / 'candidates' / c['candidate_id'] for c in cands]
    return out


def first_q(cd, joint_cols):
    with open(cd / 'actions' / 'fullbody_numeric.csv', newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        rows = list(r)
    return len(rows), np.array([float(rows[0][c]) for c in joint_cols], np.float32)


def build(cache, mode, out, log=print):
    with h5py.File(cache, 'r') as h:
        R = int(h.attrs['res'])
        cds = candidate_dirs(h)
        N = h['actions/num_len'].shape[0]
        if len(cds) != N:
            sys.exit(f'action の数が合わない: キャッシュ {N}、フォルダ {len(cds)}')
        num_len = h['actions/num_len'][:]
        full_cols = json.loads(h['actions'].attrs['full_cols'])
        qcols = [c for c in full_cols if c.startswith('q_')]
        qidx = [full_cols.index(c) for c in qcols]
        shared = h['actions/eef_shared_from'][:]

        # 確かめる: 長さと最初の関節角
        for i, cd in enumerate(cds):
            L, q0 = first_q(cd, qcols)
            if L != num_len[i]:
                sys.exit(f'{cd}: step 数が合わない（CSV {L}、キャッシュ {num_len[i]}）')
            if np.abs(q0 - h['actions/full_num'][i, 0, qidx]).max() > 1e-5:
                sys.exit(f'{cd}: 最初の関節角が合わない')
        log(f'[resample] {N} action のフォルダを確かめた（長さ・最初の関節角）')

        def steps_of(L):
            s = np.array([t for t in range(L) if t % 5 == 0 or t == L - 1], np.int32)
            if mode == 'hz1':
                s = np.array([t for t in s if t % 50 == 0 or t == L - 1], np.int32)
            return s
        T = max(len(steps_of(int(L))) for L in num_len)
        log(f'[resample] mode {mode}: 枚数 {min(len(steps_of(int(L))) for L in num_len)}〜{T}')

        tmp = Path(str(out) + '.tmp')
        comp = dict(compression='lzf', shuffle=True)
        with h5py.File(tmp, 'w') as g:
            # actions 以外はそのまま写す
            for k in h.keys():
                if k != 'actions':
                    h.copy(k, g)
            for k, v in h.attrs.items():
                g.attrs[k] = v
            ga = g.create_group('actions')
            for k in h['actions'].keys():
                if k in ('eef_mask', 'full_mask', 'eef_depth_mm', 'full_depth_mm', 'raster_steps'):
                    continue
                h.copy(f'actions/{k}', ga)
            for k, v in h['actions'].attrs.items():
                ga.attrs[k] = v
            ds = {k: ga.create_dataset(k, (N, T, R, R), dtp, chunks=(1, T, R, R), **comp)
                  for k, dtp in [('eef_mask', np.uint8), ('full_mask', np.uint8), ('eef_depth_mm', np.uint16), ('full_depth_mm', np.uint16)]}
            rs = np.zeros((N, T), np.int32); rl = np.zeros(N, np.int32)
            t0 = dt.datetime.now()
            for i, cd in enumerate(cds):
                f = cd / 'actions_rerender' / 'hz10.bin.gz'
                if not f.is_file():
                    sys.exit(f'描き直した画像が無い: {f}')
                steps, de, dfu = read_rerender(f)
                want = steps_of(int(num_len[i]))
                if not set(want) <= set(steps.tolist()):
                    sys.exit(f'{f}: 要る step が無い')
                k = np.searchsorted(steps, want)
                n = len(want)
                for rep, dd in [('eef', de), ('full', dfu)]:
                    m = np.zeros((T, R, R), np.uint8); d = np.zeros((T, R, R), np.uint16)
                    for j, kk in enumerate(k):
                        m[j] = np.round(down_area(np.where(dd[kk] > 0, 255.0, 0.0).astype(np.float32), R)).astype(np.uint8)
                        d[j] = np.round(down_depth(dd[kk], R)).astype(np.uint16)
                    ds[f'{rep}_mask'][i] = m; ds[f'{rep}_depth_mm'][i] = d
                rs[i, :n] = want; rs[i, n:] = want[-1]; rl[i] = n
                if (i + 1) % 500 == 0 or i == N - 1:
                    sec = (dt.datetime.now() - t0).total_seconds()
                    log(f'[resample] {i + 1}/{N}（{sec / 60:.1f} 分）')
            # matched pair の EEF 画像を共有元のものにする（元のキャッシュと同じ）
            for dst in np.nonzero(shared >= 0)[0]:
                src = int(shared[dst])
                if rl[src] != rl[dst]:
                    sys.exit(f'matched pair の枚数が違う: {src} {dst}')
                ds['eef_mask'][dst] = ds['eef_mask'][src]; ds['eef_depth_mm'][dst] = ds['eef_depth_mm'][src]
                rs[dst] = rs[src]
            ga.create_dataset('raster_steps', data=rs)
            ga.create_dataset('raster_len', data=rl)
            g.attrs['frames'] = T
            g.attrs['version'] = str(h.attrs['version']) + f'+resample_{mode}'
            g.attrs['resample'] = json.dumps({'mode': mode, 'from_cache': str(cache), 'frames_min': int(rl.min()), 'frames_max': int(T),
                                              'created': dt.datetime.now().isoformat(timespec='seconds'),
                                              'note': 'protocol addendum 14; images re-rendered by ActionRerenderer (hz10.bin.gz)'})
    os.replace(tmp, out)
    # 分け方は元のキャッシュと同じものを使う（make_splits は <cache>_splits.json を読む）。除外ペアの一覧は量産フォルダ直下なので共通
    sp_src = Path(cache).with_name(Path(cache).stem + '_splits.json')
    sp_dst = Path(out).with_name(Path(out).stem + '_splits.json')
    if sp_src.is_file():
        sp_dst.write_text(sp_src.read_text(encoding='utf-8'), encoding='utf-8')
        log(f'[resample] 分け方を写した: {sp_dst.name}')
    log(f'[resample] 書いた: {out}（{Path(out).stat().st_size / 1e9:.2f} GB）')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache', required=True)
    ap.add_argument('--mode', choices=['hz10', 'hz1'], required=True)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    cache = Path(a.cache) if Path(a.cache).is_absolute() else ROOT / a.cache
    out = Path(a.out) if a.out else cache.parent / f'wm_128x{a.mode}.h5'
    build(cache, a.mode, out)


if __name__ == '__main__':
    main()
