'''
protocol 追記 14: Unity の ActionRerenderer が描き直した action 画像（<candidate>/actions_rerender/<name>.bin.gz）を読む。

  read_rerender(path) → steps (n,), eef_depth (n,H,W) u16 mm, full_depth (n,H,W) u16 mm（行 0 = 画像の上、0 = 何も無い）
  mask は depth > 0 → 255（記録のときの mask と同じ条件）

確認（check25 = 今の raster_steps を描き直したもの が、今の PNG と一致するか）:
  py -3.11 Learning/wm_rerender.py check --roots Episodes/_main_v1 [--name check25] [--max 20]
'''
import argparse
import gzip
import sys
from pathlib import Path

import numpy as np
import cv2

ROOT = Path(__file__).resolve().parent.parent


def read_rerender(path):
    with gzip.open(path, 'rb') as f:
        b = f.read()
    if b[:4] != b'ARR1':
        raise ValueError(f'{path}: 形式が違う')
    W, H, n = np.frombuffer(b, '<i4', 3, 4)
    o = 16
    steps = np.frombuffer(b, '<i4', n, o).copy(); o += 4 * n
    d = np.frombuffer(b, '<u2', 2 * n * H * W, o).reshape(2, n, H, W)
    return steps, d[0].copy(), d[1].copy()


def to_mask(depth):
    return np.where(depth > 0, 255, 0).astype(np.uint8)


def check(roots, name, nmax):
    files = []
    for r in roots:
        files += sorted((ROOT / r).glob(f'scene_*/candidates/*/actions_rerender/{name}.bin.gz'))
    if nmax:
        files = files[:nmax]
    if not files:
        sys.exit('描き直した画像が無い')
    worst = {'mask_px': 0, 'depth_mm': 0, 'depth_px_over1mm': 0}
    bad = 0
    for f in files:
        cd = f.parent.parent
        steps, de, dfu = read_rerender(f)
        for rep, dd, mdir, ddir in [('eef', de, 'eef_raster', 'eef_depth'), ('full', dfu, 'fullbody_raster', 'fullbody_depth')]:
            for k, s in enumerate(steps):
                m0 = cv2.imread(str(cd / 'actions' / mdir / f'step_{s:04d}.png'), cv2.IMREAD_UNCHANGED)
                d0 = cv2.imread(str(cd / 'actions' / ddir / f'step_{s:04d}.png'), cv2.IMREAD_UNCHANGED)
                if m0 is None or d0 is None:
                    print(f'  {cd}: step {s} の PNG が無い'); bad += 1; continue
                if m0.ndim == 3:
                    m0 = m0[:, :, 0]
                if d0.ndim == 3:
                    d0 = d0[:, :, 0]
                mp = int((to_mask(dd[k]) != m0).sum())
                both = (dd[k] > 0) & (d0 > 0)
                dm = int(np.abs(dd[k][both].astype(int) - d0[both].astype(int)).max()) if both.any() else 0
                over = int((np.abs(dd[k].astype(int) - d0.astype(int))[both] > 1).sum())
                worst['mask_px'] = max(worst['mask_px'], mp)
                worst['depth_mm'] = max(worst['depth_mm'], dm)
                worst['depth_px_over1mm'] = max(worst['depth_px_over1mm'], over)
                if mp or over:
                    bad += 1
    print(f'{len(files)} candidate を確認。違いのあった画像 {bad} 枚。最大: {worst}')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check')
    c.add_argument('--roots', nargs='+', required=True)
    c.add_argument('--name', default='check25')
    c.add_argument('--max', type=int, default=0)
    a = ap.parse_args()
    if a.cmd == 'check':
        check(a.roots, a.name, a.max)


if __name__ == '__main__':
    main()
