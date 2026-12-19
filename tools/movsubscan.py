# -*- coding: utf-8 -*-
r"""KOTOR 2 동영상 아래 띠에 구워진 청록 영어 자막 구간 찾기(12-19, 1편 movsubscan 을 Bink 로)
  프레임마다 띠(행 376~479)의 청록 글자 가림판 → 같은 가림판이 이어지는 구간 = 자막 한 줄
  → work/movsub/<영상>.tsv (번호·시작 프레임·끝 프레임·시작 ms·끝 ms·상자 x0,y0,x1,y1) + <영상>_NN.png(띠 그림)
  python tools/movsubscan.py KreMov01 ScnMov01"""
import os, struct, subprocess, sys
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = 'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
Y0 = 376


def info(p):
    d = open(p, 'rb').read(0x40); fr = struct.unpack_from('<I', d, 8)[0]; w, h, num, den = struct.unpack_from('<4I', d, 20)
    return fr, w, h, num / den


def frames(path, W, H):
    p = subprocess.Popen([FF, '-v', 'error', '-i', path, '-map', '0:v', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)


def mask(f):
    a = f[Y0:].astype(int)
    return (a[..., 1] > 80) & (a[..., 2] > 60) & (a[..., 0] < 120) & (a[..., 1] - a[..., 0] > 40)


def scan(name):
    src = os.path.join(ROOT, 'work', 'movies', 'orig', name + '.bik'); fr, W, H, fps = info(src)
    out = os.path.join(ROOT, 'work', 'movsub'); os.makedirs(out, exist_ok=True)
    segs = []; cur = None
    for i, f in enumerate(frames(src, W, H)):
        m = mask(f); on = m.sum() > 30
        if on:
            ys, xs = np.nonzero(m); box = (xs.min(), ys.min() + Y0, xs.max() + 1, ys.max() + 1 + Y0)
            if cur and (np.logical_and(m, cur['m']).sum() > 0.6 * min(m.sum(), cur['m'].sum())):
                cur['e'] = i; cur['box'] = tuple(min(a, b) if k < 2 else max(a, b) for k, (a, b) in enumerate(zip(cur['box'], box)))
                cur['m'] = cur['m'] | m
            else:
                if cur: segs.append(cur)
                cur = dict(s=i, e=i, box=box, m=m, img=f[Y0:].copy())
        elif cur:
            segs.append(cur); cur = None
    if cur: segs.append(cur)
    segs = [s for s in segs if s['e'] - s['s'] >= 5]
    with open(os.path.join(out, name + '.tsv'), 'w', encoding='utf-8') as o:
        o.write('번호\t시작\t끝\t시작ms\t끝ms\t상자\n')
        for k, s in enumerate(segs):
            o.write('%d\t%d\t%d\t%d\t%d\t%s\n' % (k, s['s'], s['e'], s['s'] * 1000 / fps, (s['e'] + 1) * 1000 / fps, ','.join(map(str, s['box']))))
            Image.fromarray(s['img']).save(os.path.join(out, '%s_%02d.png' % (name, k)))
    print(name, '구간', len(segs), '· %.2ffps · %d프레임' % (fps, fr))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for n in sys.argv[1:]: scan(n)
