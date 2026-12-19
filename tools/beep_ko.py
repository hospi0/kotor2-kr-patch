# -*- coding: utf-8 -*-
r"""드로이드 삑소리 한글 소리말(12-20 하스피 «Dwoooo... deet? Beep. 영어») — 규칙 변환으로 전부 한 꼴
  Bee→삐 · Deet→딧 · Dwooo→드우우 · Beep→삑 · Boop→붑 · 모음 겹침은 이/우 늘임 · 하이픈·부호 그대로
  [머리표]·{연출}은 기존 번역 것을 그대로 씀 → data/beep_ko.tsv (id, KO) · apply_glossary 가 덮음
  python tools/beep_ko.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
BEEP = re.compile(r"(?i)^(?=.*(?:bee|dee|dwo|ree|vee|bwee|boo|whee|beep|deet))[\s.!?,…\-:*'\"bdeghikoprtuvwyzl]+$")
CHO = {'g': 0, 'k': 15, 'n': 2, 'd': 3, 'r': 5, 'l': 5, 'm': 6, 'b': 7, 'v': 7, 's': 9, '': 11, 'z': 12, 't': 16, 'p': 17, 'h': 18, 'y': 11}
JONG = {'k': 1, 'g': 1, 'n': 4, 'l': 8, 'm': 16, 'p': 17, 'b': 17, 't': 19, 'd': 19, 'z': 19, 's': 19}
WORD = {'beep': '삑', 'beeps': '삑', 'boop': '붑', 'bip': '빕', 'bop': '밥', 'bwip': '뷥', 'bwop': '붭'}
def syl(c, j, k=0): return chr(0xAC00 + (c * 21 + j) * 28 + k)
def vowel(v, glide):
    """모음 덩어리 → (중성, 덧붙일 늘임)"""
    v = v.lower(); f = v[0]; n = len(v)
    if f == 'e' and n >= 2 and v[1] == 'e': base, ext = (16 if glide else 20), '이' * (len(re.match('e+', v).group(0)) - 2)
    elif f == 'e': base, ext = (15 if glide else 5), ''
    elif f == 'o' and n >= 2 and v[1] == 'o': base, ext = 13, '우' * (len(re.match('o+', v).group(0)) - 2)
    elif f == 'o': base, ext = (14 if glide else 8), ''
    elif f == 'i': base, ext = (16 if glide else 20), '이' * (n - 1)
    elif f == 'u': base, ext = 13, ''
    else: base, ext = (9 if glide else 0), ''
    rest = re.sub(r'^(e+|o+|i+|u|a)', '', v)
    ext += ''.join({'e': '에', 'o': '오', 'a': '아', 'i': '이', 'u': '우'}[ch] for ch in rest)
    return base, ext
def word(w):
    lw = w.lower()
    if lw in WORD: return WORD[lw]
    segs = re.findall(r'([^aeiou]*)([aeiou]+)', lw); tail = re.sub(r'^.*[aeiou]', '', lw) if re.search('[aeiou]', lw) else lw
    if not segs: return ''.join(syl(CHO.get(ch, 11), 18) for ch in lw)
    out = []
    for idx, (on, v) in enumerate(segs):
        pre = ''; glide = False
        on = re.sub(r'(.)\1+', r'\1', on)
        if on.startswith('wh'): on = 'w'
        if len(on) >= 2 and on[-1] == 'w':
            if on[-2] in 'bpv' and len(on) == 2: glide = True; on = on[0]
            else: pre += ''.join(syl(CHO.get(ch, 11), 18) for ch in on[:-1]); on = ''; glide = True
        elif on == 'w': on = ''; glide = True
        if len(on) >= 2:
            pre += ''.join(syl(CHO.get(ch, 11), 18) for ch in on[:-1]); on = on[-1]
        c = CHO.get(on, 11)
        if on == 'b' and not glide and (v[:2] == 'ee' or v[0] == 'i') and idx == 0: c = 8   # bee → 삐
        j, ext = vowel(v, glide)
        k = 0
        last = idx == len(segs) - 1
        if last and tail:
            t = re.sub(r'(.)\1+', r'\1', tail)
            if t[0] in JONG and not ext: k = JONG[t[0]]; t = t[1:]
            elif t[0] in JONG: ext = ext[:-1] + syl(11, 20 if ext[-1] == '이' else 13, JONG[t[0]]); t = t[1:]
            if t.startswith('r'): t = t[1:]; ext += '르' if not k else ''
            ext += ''.join(syl(CHO.get(ch, 11), 18) for ch in t if ch != 'r')
        out.append(pre + syl(c, j, k) + ext)
    return ''.join(out)
def conv(text):
    return re.sub(r"[A-Za-z]+", lambda m: word(m.group(0)), text)
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor2_ko.tsv'), encoding='utf-8'))[1:]]
    out = []
    for r in rows:
        if len(r) < 4: continue
        v = re.sub(r'\{[^}]*\}|\[[^\]]*\]', '', r[2]).strip()
        if not v or not BEEP.match(v) or re.search(r'(?i)door|wookie', v): continue
        en_br = re.findall(r'\{[^}]*\}|\[[^\]]*\]', r[2]); ko_br = re.findall(r'\{[^}]*\}|\[[^\]]*\]', r[3])
        parts = re.split(r'(\{[^}]*\}|\[[^\]]*\])', r[2]); bi = 0; res = ''
        for p in parts:
            if re.fullmatch(r'\{[^}]*\}|\[[^\]]*\]', p or 'x'):
                res += ko_br[bi] if len(ko_br) == len(en_br) else p; bi += 1
            else: res += conv(p)
        out.append((r[0], res, r[2]))
    with open(os.path.join(ROOT, 'data', 'beep_ko.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('id\tKO(12-20 드로이드 삑소리 규칙 변환 tools/beep_ko.py)\n')
        for i, k, e in out: o.write('%s\t%s\n' % (i, k))
    print('삑소리 %d줄 → data/beep_ko.tsv' % len(out))
    for i, k, e in out[:40]: print(' ', e[:60], '→', k[:60])
if __name__ == '__main__':
    main()
