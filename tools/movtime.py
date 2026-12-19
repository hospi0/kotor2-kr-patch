# -*- coding: utf-8 -*-
r"""동영상 자막 시각을 실제 목소리에 맞춰 늘림(12-20 하스피 «오프닝 동영상에 음성이 있는데») — 원본 구운 자막은 목소리보다 늦게 뜨거나 긴 줄 중간에 꺼짐
  분리 목소리(work/vocals/<영상>.npy, demucs) 소리 크기 > 문턱인 구간 중 자막이 없는 곳을 가장 가까운 자막 구간에 붙여 늘림(이웃과 안 겹치게)
  → data/movie_time.tsv (영상, 구간, 시작 프레임, 끝 프레임) · movsub.py 가 원본 구간 대신 씀
  python tools/movtime.py"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import movsubscan as SC
TH = 0.02; STEP = 0.25
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    out = ['영상\t구간\t시작\t끝\t(원래 시작·끝)\n']
    for n in ('KreMov01', 'ScnMov01'):
        fr, W, H, fps = SC.info(os.path.join(ROOT, 'work', 'movies', 'orig', n + '.bik'))
        v = np.load(os.path.join(ROOT, 'work', 'vocals', n + '.npy')); sr = 16000; k = int(sr * STEP)
        on = [i * STEP for i in range(len(v) // k) if float(np.sqrt((v[i * k:(i + 1) * k] ** 2).mean())) > TH]
        S = [[int(l.split('\t')[1]) / fps, (int(l.split('\t')[2]) + 1) / fps] for l in open(os.path.join(ROOT, 'work', 'movsub', n + '.tsv'), encoding='utf-8').read().splitlines()[1:]]
        orig = [tuple(s) for s in S]
        gaps = []; s0 = None; p = None
        for t in on:
            if any(a - 0.3 <= t <= b + 0.3 for a, b in S): continue
            if s0 is None: s0 = t
            elif t - p > 0.8: gaps.append((s0, p + STEP)); s0 = t
            p = t
        if s0 is not None: gaps.append((s0, p + STEP))
        for g0, g1 in gaps:
            if g1 - g0 < 0.5: continue
            d = [(max(0, a - g1), 0, j) for j, (a, b) in enumerate(S) if a >= g1 - 0.3] + [(max(0, g0 - b), 1, j) for j, (a, b) in enumerate(S) if b <= g0 + 0.3]
            if not d: continue
            dist, side, j = min(d)
            if side == 0: S[j][0] = min(S[j][0], max(g0 - 0.2, S[j - 1][1] if j else 0))
            else: S[j][1] = max(S[j][1], min(g1 + 0.3, S[j + 1][0] if j + 1 < len(S) else fr / fps))
        for j, ((a, b), (oa, ob)) in enumerate(zip(S, orig)):
            out.append('%s\t%d\t%d\t%d\t%.1f-%.1f\n' % (n, j, round(a * fps), round(b * fps) - 1, oa, ob))
            print(n, j, '%.1f-%.1f → %.1f-%.1f' % (oa, ob, a, b))
    open(os.path.join(ROOT, 'data', 'movie_time.tsv'), 'w', encoding='utf-8', newline='').write(''.join(out))
if __name__ == '__main__':
    main()
