# -*- coding: utf-8 -*-
r"""KOTOR 2 동영상 한글 자막 굽기(12-19, 1편 movsub 의 그리기 + 멕어썰트 movsub 의 Bink 제조법)
  · 구운 영어 자막(KreMov01·ScnMov01): data/movie_map.tsv(구간 → tlk 번호) + 번역(data/kotor2_ko.tsv, 없으면 poc_ko.tsv)
    → 구간(work/movsub/<영상>.tsv, tools/movsubscan.py) 동안 영어 글자 상자를 검게 지우고 같은 띠에 한글(원래 색)
    번역에 없는 줄은 영어 그대로 둠. 번역의 {연출 지시}는 뺌.
  · 크롤(PerMov01, 640×272): data/movie_ko.tsv(프레임 구간·KO) — 위 42·아래 46 검은 띠를 붙여 640×360, 아래 띠에 한글(1편 01a 와 같은 배치)
  · 글꼴 Noto Sans KR Bold 17px · 줄 높이 20 · 검은 테두리 1px · 줄 폭 560px 넘으면 띄어쓰기에서 꺾음(균형)
  · 인코딩: 그린 프레임 + 원본 소리 → AVI(rawvideo·pcm) → RAD Binkc /V100 /D<원본 크기÷재생시간> /M2.0 /T0 /R<원본 율> /C2
    ⛔ RAD 창이 안 닫힘 → 출력 크기 안정으로 끝 판정 · 출력은 .bik · subprocess 목록으로(Git Bash 경로 변환 피함)
    검사: 프레임 ±2 · 해상도(크롤은 640×360) · 소리 트랙(율·깃발·ID) 원본과 같음
  python tools/movsub.py preview [영상…] → work/preview/movsub/*.png (구간마다 가운데 프레임)
  python tools/movsub.py build [영상…]   → work/build/movies/<영상>.bik"""
import os, re, struct, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import movsubscan as SC
FF = 'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
RAD = r'C:\Program Files (x86)\RADVideo\radvideo64.exe'
FONT = r'C:\Windows\Fonts\NotoSansKR-VF.ttf'
SIZE, LINE, MAXW = 17, 20, 560
CRAWL = 'PerMov01'; PAD_TOP, PAD_BOT = 42, 46
MOVIES = ['KreMov01', 'ScnMov01', 'PerMov01', 'Trailer']
VOICE = {'Trailer': ((400, 470), (255, 255, 255))}   # 12-20: 구운 자막 없는 음성 영상(예고편 해설) — 화면 아래 흰 글자·검은 테두리 2
RATE_MUL = 2.5             # 원본 데이터율 배수(1.0 이면 별 배경 PSNR 29dB — 1편 «화질 쓰레기» 교훈)
ORIG = lambda n: os.path.join(ROOT, 'work', 'movies', 'orig', n + '.bik')


def font():
    f = ImageFont.truetype(FONT, SIZE); f.set_variation_by_name('Bold'); return f


def ko_rows():
    p = os.path.join(ROOT, 'data', 'kotor2_ko.tsv')
    if not os.path.exists(p): p = os.path.join(ROOT, 'data', 'poc_ko.tsv')
    out = {}
    for l in list(open(p, encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 4 and c[3].strip(): out[c[0]] = c[3]
    return out


def clean(s):
    s = re.sub(r'\{[^}]*\}', '', s).replace('\\n', ' ')
    s = re.sub(r'([,.!?…])\s+', r'\1 ', s)          # 부호 뒤 공백 하나(문장 사이) — 화면 원문과 같은 꼴
    return re.sub(r'\s+', ' ', s).strip()


def wrap(text, f):
    if '|' in text: return text.split('|')
    w = lambda s: f.getlength(s)
    if w(text) <= MAXW: return [text]
    words = text.split(' '); best = None
    for n in (2, 3):                                   # 줄 수 n 에서 가장 고른 꺾기
        import itertools
        for cut in itertools.combinations(range(1, len(words)), n - 1):
            parts = [' '.join(words[a:b]) for a, b in zip((0,) + cut, cut + (len(words),))]
            m = max(w(p) for p in parts)
            if m <= MAXW and (best is None or m < best[0]): best = (m, parts)
        if best: return best[1]
    sys.exit('⛔자막 줄이 너무 김: %s' % text)


def table():
    """{영상: [(시작, 끝, [줄…], 지울 상자 또는 None)]}"""
    t = {}; ko = ko_rows(); f = font()
    for l in list(open(os.path.join(ROOT, 'data', 'movie_ko.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 4: t.setdefault(c[0], []).append((int(c[1]), int(c[2]), wrap(c[3], f), None))   # 12-20: | 없으면 자동 균형 줄바꿈(예고편 긴 줄)
    seg = {}; tm = {}
    pt = os.path.join(ROOT, 'data', 'movie_time.tsv')
    for l in (list(open(pt, encoding='utf-8'))[1:] if os.path.exists(pt) else []):
        c = l.rstrip('\n').split('\t'); tm[(c[0], int(c[1]))] = (c[2], c[3])
    for l in list(open(os.path.join(ROOT, 'data', 'movie_map.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t'); name, k, tid = c[0], int(c[1]), c[2]
        if name not in seg:
            seg[name] = [list(map(lambda x: x, r.rstrip('\n').split('\t'))) for r in list(open(os.path.join(ROOT, 'work', 'movsub', name + '.tsv'), encoding='utf-8'))[1:]]
        r = list(seg[name][k])
        if (name, k) in tm: r[1], r[2] = tm[(name, k)]          # 12-20: 목소리 시각에 맞춘 구간(data/movie_time.tsv)
        if tid in ko:
            x0, y0, x1, y1 = map(int, r[5].split(','))
            t.setdefault(name, []).append((int(r[1]), int(r[2]), wrap(clean(ko[tid]), f), (x0 - 6, y0 - 4, x1 + 6, y1 + 4)))
    return t


def sub_color(name):
    if name == CRAWL: return (10, 148, 238)
    if name in VOICE: return VOICE[name][1]
    src = ORIG(name); fr, W, H, fps = SC.info(src); s = int(open(os.path.join(ROOT, 'work', 'movsub', name + '.tsv'), encoding='utf-8').read().split('\n')[1].split('\t')[1])
    for i, fm in enumerate(SC.frames(src, W, H)):
        if i == s + 10:
            m = SC.mask(fm); a = fm[SC.Y0:][m].astype(int); top = a[a.sum(1) > np.percentile(a.sum(1), 80)]
            return tuple(int(v) for v in top.mean(0))


def draw(img, lines, f, color, band):
    """img: PIL RGB · band = (y0, y1) 띠 · 줄 가운데 정렬, 띠 가운데"""
    d = ImageDraw.Draw(img); W = img.width; tot = LINE * len(lines); y = band[0] + (band[1] - band[0] - tot) // 2
    for ln in lines:
        x = (W - f.getlength(ln)) / 2
        d.text((x, y), ln, font=f, fill=color, stroke_width=2 if color == (255, 255, 255) else 1, stroke_fill=(0, 0, 0)); y += LINE


def render(name, fm, i, T, f, color):
    """원본 프레임 → 자막 그린 프레임(크롤은 띠 붙임)"""
    if name == CRAWL:
        img = Image.new('RGB', (fm.shape[1], fm.shape[0] + PAD_TOP + PAD_BOT)); img.paste(Image.fromarray(fm), (0, PAD_TOP))
        band = (PAD_TOP + fm.shape[0], img.height)
    else:
        img = Image.fromarray(fm.copy()); band = VOICE[name][0] if name in VOICE else None
    for s, e, lines, box in T:
        if s <= i <= e:
            if box:
                ImageDraw.Draw(img).rectangle(box, fill=(0, 0, 0)); bd = (box[1], max(box[3], box[1] + LINE * len(lines)))
                draw(img, lines, f, color, bd)
            else:
                draw(img, lines, f, color, band)
    return img


def preview(names):
    out = os.path.join(ROOT, 'work', 'preview', 'movsub'); os.makedirs(out, exist_ok=True); T = table(); f = font()
    for name in names:
        if name not in T: print(name, '번역된 자막 없음'); continue
        src = ORIG(name); fr, W, H, fps = SC.info(src); color = sub_color(name)
        want = {(s + e) // 2: k for k, (s, e, l, b) in enumerate(T[name])}
        for i, fm in enumerate(SC.frames(src, W, H)):
            if i in want:
                render(name, fm, i, T[name], f, color).save(os.path.join(out, '%s_%02d.png' % (name, want[i])))
        print(name, '미리보기', len(want), '장 · 색', color)


def rad(args, out, settle=4):
    if os.path.exists(out): os.remove(out)
    p = subprocess.Popen([RAD] + args)
    for _ in range(600):
        if os.path.exists(out) and os.path.getsize(out) > 0: break
        time.sleep(1)
    else:
        p.kill(); sys.exit('⛔ RAD 가 출력을 안 만듦: %r' % args)
    last, still = -1, 0
    while still < settle:
        time.sleep(3); cur = os.path.getsize(out); still = still + 1 if cur == last else 0; last = cur
    p.kill(); time.sleep(1)


def tracks(p):
    d = open(p, 'rb').read(0x80); w, h, num, den, fl, ntr = struct.unpack_from('<6I', d, 20); q = 44 + 4 * ntr
    rf = [struct.unpack_from('<HH', d, q + 4 * i) for i in range(ntr)]; ids = struct.unpack_from('<%dI' % ntr, d, q + 4 * ntr)
    return struct.unpack_from('<I', d, 8)[0], (w, h), [(r, fl_, i) for (r, fl_), i in zip(rf, ids)]


def build(names):
    T = table(); f = font(); tmp = os.path.join(ROOT, 'work', 'movies', 'tmp'); out = os.path.join(ROOT, 'work', 'build', 'movies')
    cache = os.path.join(ROOT, 'work', 'movsub_out')     # 12-20 하스피 «동영상 구워놔 언제든 같이 병합»: 자막 글·설정이 같으면 다시 안 구움
    for d in (tmp, out, cache): os.makedirs(d, exist_ok=True)
    import hashlib, shutil
    me = hashlib.md5(open(os.path.abspath(__file__), 'rb').read()).hexdigest()
    for name in names:
        if name not in T: print(name, '번역된 자막 없음 — 건너뜀'); continue
        stamp = hashlib.md5((repr(T[name]) + me).encode()).hexdigest()
        cb, cs = os.path.join(cache, name + '.bik'), os.path.join(cache, name + '.stamp')
        if os.path.exists(cb) and os.path.exists(cs) and open(cs).read() == stamp:
            shutil.copyfile(cb, os.path.join(out, name + '.bik')); print('%-9s 자막 %2d줄 · 구워 둔 것 그대로(자막 글 같음)' % (name, len(T[name]))); continue
        src = ORIG(name); fr, W, H, fps = SC.info(src); color = sub_color(name); F0, S0, TR0 = tracks(src)
        rate = int(RATE_MUL * os.path.getsize(src) / (fr / fps)); ar = TR0[0][0]
        OH = H + PAD_TOP + PAD_BOT if name == CRAWL else H
        avi = os.path.join(tmp, name + '.avi')
        enc = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, OH), '-r', '%.6f' % fps, '-i', '-',
                                '-i', src, '-map', '0:v', '-map', '1:a:0', '-c:v', 'rawvideo', '-pix_fmt', 'bgr24', '-c:a', 'pcm_s16le', '-ar', str(ar), '-ac', '2', avi],
                               stdin=subprocess.PIPE)
        for i, fm in enumerate(SC.frames(src, W, H)):
            enc.stdin.write(np.asarray(render(name, fm, i, T[name], f, color)).tobytes())
        enc.stdin.close(); assert enc.wait() == 0
        dst = os.path.join(out, name + '.bik')
        rad(['Binkc', avi, dst, '/V100', '/D%d' % rate, '/M2.0', '/K30', '/T0', '/R%d' % ar, '/B16', '/C2', '/L4', '/#'], dst)
        F1, S1, TR1 = tracks(dst)
        ok = abs(F1 - F0) <= 2 and S1 == (W, OH) and TR1 == TR0
        print('%-9s 자막 %2d줄 · %d→%d 프레임 · %dx%d · 소리 %s · %.1f→%.1f MB · %s' % (name, len(T[name]), F0, F1, S1[0], S1[1], TR1 == TR0,
              os.path.getsize(src) / 1e6, os.path.getsize(dst) / 1e6, '✅' if ok else '⛔'), flush=True)
        assert ok, (F0, F1, S1, TR0, TR1)
        os.remove(avi)
        shutil.copyfile(dst, cb); open(cs, 'w').write(stamp)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1]; names = sys.argv[2:] or MOVIES
    preview(names) if cmd == 'preview' else build(names)
