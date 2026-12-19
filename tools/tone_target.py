# -*- coding: utf-8 -*-
r"""말투 목표 검사(12-20, 하스피 결정) — 동료 대화 파일 안 줄을 «정한 말투»와 대조해 벗어난 줄 전부.
  목표: 동료→주인공 = TARGET, 주인공→동료 = 반말(하스피 «전부 반말»)
  단계: 존대합쇼(합쇼만) · 존대(합쇼·해요) · 하오 · 반말(반말·하게)
  → work/tone_target.tsv (묶음, 목표, id, 줄 말투, EN, KO)  — 상대가 주인공이 아닌 줄(적·리모트 등)은 사람이 거름
  python tools/tone_target.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import tone_scan as T
# 1편 결정 이어 씀(HK→PC 합쇼, 동료 반말) + 12-20 하스피(바오두르·비사스·시녀·디사이플 합쇼, 제즈카이 엘 하오, PC→동료 전부 반말)
TARGET = {'kreia': '반말', 'atton': '반말', 'mira': '반말', 'hanharr': '반말', 'mandalore': '반말', 'g0t0': '반말',
          'hk47': '합쇼', 'baodur': '합쇼', 'visasmarr': '합쇼', 'handmaiden': '합쇼', 'disciple': '합쇼', 'zezkaiel': '하오'}
COMPDLG = {'kreia', '904kreia', '003kreia', 'krealone', 'atton', '101atton', '003atton', '262atton', 'mira', 'hanharr',
           'mandalore', 'mandalor', 'g0t0', 't3m4', 'hk47', 'baodur', 'visasmarr', 'handmaiden', 'disciple', 'zezkaiel'}
OK = {'반말': {'반말', '하게'}, '합쇼': {'합쇼', '해요'}, '하오': {'하오'}}   # 12-20: 하스피 손질본이 합쇼에 해요(~지요·~거든요)를 섞어 둠 → 존대면 통과
JONG_B = lambda ch: '가' <= ch <= '힣' and (ord(ch) - 0xAC00) % 28 == 17   # ㅂ 받침
VERB_END = re.compile(r'(다|어|아|야|지|래|게|자|냐|니|라|해|걸|군|네|데|든|나|가|까|죠|요|오|소|세|마|렴|래|대|걔|봐|줘|와|써|돼|해|거|뭐|고)$')


def styles(k):
    out = []
    k = re.sub(r'\{[^}]*\}|\[[^\]]*\]|<[^>]*>', ' ', k.replace('\\n', ' '))
    for sent in re.split(r'(?<=[.!?])\s+', k):
        s = re.sub(r'[\s.!?…~\-"\')\]*—]+$', '', sent.strip())
        if len(re.findall('[가-힣]', s)) < 3 or re.search(r'(\.\.\.|…|,)\s*$', sent.strip()):
            continue
        s = re.sub(r'만$', '', s)                     # 습니다만·입니다만
        m = re.search(r'(.)(니다|니까)$', s)
        if m:
            out.append('합쇼' if (m.group(1) == '습' or JONG_B(m.group(1))) else '반말'); continue
        if not VERB_END.search(s):
            continue                                  # 명사로 끝남(장군님.) — 판정 안 함
        st = T.style(s)
        if st: out.append(st)
    return out
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    spk = json.load(open(os.path.join(ROOT, 'work', 'speakers.json'), encoding='utf-8'))
    rows = {l.split('\t')[0]: l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor2_ko.tsv'), encoding='utf-8'))[1:]}
    out = []; cnt = collections.Counter(); seen = set()
    for k, v in spk.items():
        r = rows.get('T' + k)
        if not r or len(r) < 4 or not re.search('[가-힣]', r[3]):
            continue
        for d, role, sp in v:
            if role == 'npc':
                w = T.who(d, sp)
                if w not in TARGET:
                    continue
                grp, tgt = w, TARGET[w]
            else:
                w = T.who(d, sp)                 # 12-20: sp = 이 주인공 줄을 부른 NPC 줄 화자(speakers.py) — 지역 dlg 도 상대로 판정
                if w not in TARGET and w != 't3m4':
                    continue
                grp, tgt = 'PC→' + w, '반말'
            if (grp, k) in seen:
                continue
            seen.add((grp, k))
            st = styles(r[3])
            bad = [s for s in st if s not in OK[tgt]]
            if bad:
                out.append((grp, tgt, 'T' + k, ','.join(st), r[2], r[3])); cnt[grp] += 1
    out.sort()
    with open(os.path.join(ROOT, 'work', 'tone_target.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('묶음\t목표\tid\t줄말투\tEN\tKO\n')
        for x in out:
            o.write('\t'.join(x) + '\n')
    print('벗어난 줄 %d → work/tone_target.tsv' % len(out)); print(cnt.most_common())
if __name__ == '__main__':
    main()
