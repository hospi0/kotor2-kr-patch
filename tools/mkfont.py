# -*- coding: utf-8 -*-
r"""KOTOR 2 한글 글꼴(12-19, 1편 mkfont 최종 구성 옮김) — 원본 = 2편 gui.erf 글꼴(work/font/gui_*.txb)
  · fnt_d16x16 자리 한 장(1편 교훈: 한글 큰 글꼴은 하나): 1024² DXT5 = 원래 dialogfont16x16 256² 그림(왼쪽 위, DXT 블록 그대로)
    + 한글 13px Noto Sans KR Medium 14×16 칸, TXI 머리는 dialogfont16x16(fontheight .16), u·v ×0.25, texturewidth ×4
    (그리기 0x2CA3AE(1편): 글자 높이 = fontheight 고정, 줄 간격 = 줄 첫 글자 Δv × 배율 → 정사각·칸 높이 16텍셀 지킬 것)
  · 안전판: dialogfont16x16·dialogfont10x10·fnt_console = 원본 그림 + 좌표표만 256+n 칸(훅이 표 밖을 안 읽게)
  · 글자 부호(data/charmap.tsv): n번째 = 앞 0x80+n//96 · 뒤 0xA0+n%96 → 글자 번호 256+n · 단독 0x80~0xFF 는 폭 0
  · 글자 모음 = data/kotor2_ko.tsv 의 한글 + EXTRA (번역 받으면 다시 돌림)
  python tools/mkfont.py → work/build/fnt_d16x16.txb · *_guard.txb · data/charmap.tsv · work/preview/font_sheet.png"""
import os, re, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\Windows\Fonts\NotoSansKR-VF.ttf'
EXTRA = ['…', '—', '·', '×']
SRC = lambda n: os.path.join(ROOT, 'work', 'font', 'gui_%s.txb' % n)
OUT = os.path.join(ROOT, 'work', 'build')


def charset():
    s = set()
    p = os.path.join(ROOT, 'data', 'kotor2_ko.tsv')
    if not os.path.exists(p): p = os.path.join(ROOT, 'data', 'poc_ko.tsv')     # 번역 오기 전 시험 입력
    if os.path.exists(p):
        for l in open(p, encoding='utf-8'):
            c = l.rstrip('\n').split('\t')
            if len(c) > 3: s.update(ch for ch in c[3] if '가' <= ch <= '힣')
    for l in open(os.path.join(ROOT, 'data', 'movie_ko.tsv'), encoding='utf-8') if os.path.exists(os.path.join(ROOT, 'data', 'movie_ko.tsv')) else []:
        s.update(ch for ch in l if '가' <= ch <= '힣')
    # 12-20 ★글자 순서 고정(하스피 실기 «책굴 레익적» = 옛 빌드 세이브의 아이템 이름 «채굴 레이저»가 한 칸 밀림):
    #  세이브에 아이템 이름이 부호 바이트로 남으므로, 배포한 순서(data/charmap_v09.tsv)는 그대로 두고 새 글자만 뒤에 붙인다
    base = os.path.join(ROOT, 'data', 'charmap_v09.tsv')
    if os.path.exists(base):
        old = [l.split('\t')[0] for l in list(open(base, encoding='utf-8'))[1:]]
        # 12-20: 기준(배포한 순서)에 기호(EXTRA)가 이미 들어 있으면 그 자리 그대로 — 빼서 뒤로 옮기면 뒤 글자가 밀림(10차 기준으로 29자 밀렸었음)
        return old + [e for e in EXTRA if e not in old] + sorted(s - set(old) - set(EXTRA))
    return sorted(s) + EXTRA


def code(n): return bytes([0x80 + n // 96, 0xA0 + n % 96])


def dxt5_white(alpha):
    h, w = alpha.shape; out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            a = alpha[by:by + 4, bx:bx + 4].astype(int).reshape(16)
            a0, a1 = int(a.max()), int(a.min())
            if a0 == a1: out += bytes([a0, a1]) + b'\0' * 6
            else:
                pal = np.array([a0, a1] + [(a0 * (7 - i) + a1 * i) // 7 for i in range(1, 7)])
                idx = np.abs(a[:, None] - pal[None, :]).argmin(1); bits = 0
                for i, x in enumerate(idx): bits |= int(x) << (3 * i)
                out += bytes([a0, a1]) + bits.to_bytes(6, 'little')
            out += struct.pack('<HHI', 0xFFFF, 0xFFFF, 0)
    return bytes(out)


def parse_txi(t):
    lines = t.replace('\r', '').split('\n')
    i0 = [k for k, l in enumerate(lines) if l.startswith('upperleftcoords')][0]
    i1 = [k for k, l in enumerate(lines) if l.startswith('lowerrightcoords')][0]
    n = int(lines[i0].split()[1])
    U = [list(map(float, x.split()[:2])) for x in lines[i0 + 1:i0 + 1 + n]]
    L = [list(map(float, x.split()[:2])) for x in lines[i1 + 1:i1 + 1 + n]]
    return [l for l in lines[:i0] if l.strip()], U, L


def txi(head, U, L):
    N = len(U); head = [re.sub(r'^numchars \d+', 'numchars %d' % N, l) for l in head]
    return ('\n'.join(head) + '\nupperleftcoords %d\n' % N + ''.join('%f %f 0\n' % tuple(p) for p in U) +
            'lowerrightcoords %d\n' % N + ''.join('%f %f 0\n' % tuple(p) for p in L)).encode('latin1')


def split(src):
    s = struct.unpack_from('<I', src, 0)[0]; return bytearray(src[:128]), src[128:128 + s], parse_txi(src[128 + s:].decode('latin1'))


def render(alpha, chars, cells, cw=14, ch=16, px=13, top=3):
    f4 = ImageFont.truetype(FONT, px * 4); f4.set_variation_by_name('Medium'); H, W = alpha.shape; UV = []
    for c, (cx, cy) in zip(chars, cells):
        g = Image.new('L', (cw * 4, ch * 4), 0); d = ImageDraw.Draw(g); bb = d.textbbox((0, 0), '가', font=f4)
        d.text(((cw * 4 - d.textlength(c, font=f4)) / 2, top * 4 - bb[1]), c, fill=255, font=f4)
        g = np.asarray(g.resize((cw, ch), Image.LANCZOS))
        assert not alpha[cy:cy + ch, cx:cx + cw].any(), ('칸 겹침', cx, cy)
        alpha[cy:cy + ch, cx:cx + cw] = np.flipud(g)              # 위아래 뒤집어 저장(화면 위 = 큰 v)
        UV.append(([cx / W, (cy + ch) / H], [(cx + cw) / W, cy / H]))
    return UV


def shelf(cw, ch, regions, n):
    out = []
    for (x0, y0, x1, y1) in regions:
        for y in range(y0, y1 - ch + 1, ch):
            for x in range(x0, x1 - cw + 1, cw):
                out.append((x, y))
                if len(out) >= n: return out
    sys.exit('⛔칸 모자람 %d/%d' % (len(out), n))


def main_font(chars):
    W = H = 1024; hdr, d0, (head, U, L) = split(open(SRC('dialogfont16x16'), 'rb').read())
    W0 = struct.unpack_from('<H', hdr, 8)[0]; assert W0 == 256 and len(d0) == 256 * 256 and len(U) == 256
    alpha = np.zeros((H, W), np.uint8)
    cells = shelf(14, 16, [(256, 0, 1024, 256), (0, 256, 1024, 1024)], len(chars))
    HUV = render(alpha, chars, cells)
    blk = bytearray(dxt5_white(alpha)); bw = W // 4; ow = W0 // 4
    for r in range(W0 // 4): blk[(r * bw) * 16:(r * bw + ow) * 16] = d0[r * ow * 16:(r + 1) * ow * 16]
    s = W0 / W
    U2 = [[u * s, v * s] for u, v in U]; L2 = [[u * s, v * s] for u, v in L]
    for i in range(0x80, 0x100): U2[i] = [0.0, 0.0]; L2[i] = [0.0, 0.0]
    U2 += [a for a, b in HUV]; L2 += [b for a, b in HUV]
    tw = float([l for l in head if l.startswith('texturewidth')][0].split()[1]) / s
    head = ['texturewidth %f' % tw if l.startswith('texturewidth') else l for l in head]
    struct.pack_into('<I', hdr, 0, len(blk)); struct.pack_into('<HH', hdr, 8, W, H)
    out = bytes(hdr) + bytes(blk) + txi(head, U2, L2)
    open(os.path.join(OUT, 'fnt_d16x16.txb'), 'wb').write(out)
    print('fnt_d16x16 1024² DXT5 · 글자', len(U2), '· texturewidth', tw, '·', len(out), 'B')
    return alpha


def guard(name, n):
    hdr, d0, (head, U, L) = split(open(SRC(name), 'rb').read())
    U = U + [[0.0, 0.0]] * (n - len(U)); L = L + [[0.0, 0.0]] * (n - len(L))
    open(os.path.join(OUT, name + '_guard.txb'), 'wb').write(bytes(hdr) + d0 + txi(head, U, L))
    print(name, '안전판(원본 그림 + 표 %d칸)' % n)


def main():
    sys.stdout.reconfigure(encoding='utf-8'); os.makedirs(OUT, exist_ok=True)
    chars = charset()
    with open(os.path.join(ROOT, 'data', 'charmap.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('글자\t부호\t번호\n')
        for n, c in enumerate(chars): o.write('%s\t%s\t%d\n' % (c, code(n).hex(), 256 + n))
    a = main_font(chars)
    for nm in ('dialogfont16x16', 'dialogfont10x10', 'fnt_console'): guard(nm, 256 + len(chars))
    os.makedirs(os.path.join(ROOT, 'work', 'preview'), exist_ok=True)
    Image.fromarray(np.flipud(a)).save(os.path.join(ROOT, 'work', 'preview', 'font_sheet.png'))
    print('글자 수', len(chars))


if __name__ == '__main__':
    main()
