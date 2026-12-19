# -*- coding: utf-8 -*-
r"""화면 용어 통일 검사(12-20 하스피 «부수기밖에 없는데 강타가 어딨어 … 용어통일») — 읽기만
  화면에 뜨는 짧은 용어(gui·특기·능력·기술·클래스·아이템 종류 등 2da 이름, 영어 대문자 시작 28자 이하)의 «화면 번역»을 모으고,
  다른 줄(설명·도움말·대사) EN 에 그 용어가 나오는데 KO 에 화면 번역이 없는 줄 → work/ui_terms.tsv (용어, 화면 번역, id, EN, KO)
  python tools/ui_terms.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TERM = re.compile(r'^(gui\.|2da:)')   # 12-20: 표 전부(Fortitude=인내 등 내성 이름이 빠졌었음)
STOP = set('Name Back Select Play Use Open None All Other Both Type Amount Color Weight Normal Custom Standard Generic Short Medium Long Player Male Female Random Test Needed Easy Hard Default Close Cancel Save Load Options Dialog Fast Slow Light Kill Mine Post Sign Untitled Locked Energy Force Credits Human Neutral Item Items Level Area Time Map Note Total Status Done Accept Yes No OK'.split())
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    K = json.load(open(os.path.join(ROOT, 'work', 'refkind.json'), encoding='utf-8'))
    rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor2_ko.tsv'), encoding='utf-8'))[1:]]
    ui = collections.defaultdict(collections.Counter)
    for r in rows:
        if len(r) > 3 and 3 <= len(r[2]) <= 28 and re.fullmatch(r"[A-Z][A-Za-z'\- :]+", r[2].strip()) and re.search('[가-힣]', r[3]) and len(r[3]) <= 16 \
                and any(TERM.match(k) for k in K.get(r[0][1:], [])):
            ui[r[2].strip()][r[3].strip()] += 1
    terms = {e: c.most_common(1)[0][0] for e, c in ui.items() if e not in STOP}
    rx = re.compile(r'(?<![A-Za-z])(%s)(?![A-Za-z])' % '|'.join(re.escape(e) for e in sorted(terms, key=len, reverse=True)))
    out = []; cnt = collections.Counter()
    for r in rows:
        if len(r) < 4 or not re.search('[가-힣]', r[3]) or r[2].strip() in terms: continue
        for e in set(rx.findall(r[2])):
            if terms[e] not in r[3]:
                out.append((e, terms[e], r[0], r[2], r[3])); cnt[e] += 1
    with open(os.path.join(ROOT, 'work', 'ui_terms.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('용어\t화면 번역\tid\tEN\tKO\n')
        for x in sorted(out): o.write('\t'.join(x) + '\n')
    print('화면 용어 %d · 안 맞는 줄 %d · 용어 %d' % (len(terms), len(out), len(cnt)))
    for e, n in cnt.most_common(60): print(n, e, '→', terms[e])
if __name__ == '__main__':
    main()
