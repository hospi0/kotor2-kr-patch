# -*- coding: utf-8 -*-
r"""1편 화면 글 통일(12-20 하스피 «1편은 간편 캐릭터 아니었냐 … 통일좀해라»)
  2편 줄 중 영어 원문이 1편과 «글자 그대로» 같고 화면 글(gui·2da·아이템·인물·물건·문·일지·지도 표시, 참조 없음=실행 파일)인 줄
  → 1편 배포 번역(kotor-kr-patch/data/kotor_ko.tsv, 같은 원문 여러 번역이면 가장 많은 것)
  대사(dlg)는 40자 넘으면 번역 그대로(사람 번역 존중), 짧은 대사 겸 화면 글은 1편 따름
  → data/k1_ui.tsv (id, KO) · apply_glossary 가 받은 번역 위에 덮음
  python tools/k1_unify.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
K1 = os.path.join(os.path.dirname(ROOT), 'kotor-kr-patch', 'data', 'kotor_ko.tsv')
UI = re.compile(r'^(gui\.|2da:|uti\.|utc\.|utp\.|utd\.|jrl\.|are\.|git\.MapNote|utw\.MapNote|utm\.)')
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    K = json.load(open(os.path.join(ROOT, 'work', 'refkind.json'), encoding='utf-8'))
    k1 = {}
    for l in open(K1, encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if len(c) > 3 and re.search('[가-힣]', c[3]): k1.setdefault(c[2], collections.Counter())[c[3]] += 1
    src = {}
    import glob
    for p in sorted(glob.glob(os.path.join(ROOT, 'my files', 'tsv', 'kotor2_[0-9][0-9][0-9].tsv'))):
        for l in list(open(p, encoding='utf-8-sig'))[1:]:
            c = l.rstrip('\n').split('\t')
            if len(c) > 2: src[c[0]] = c[2]
    out = []
    for i, en in src.items():
        if en not in k1: continue
        ks = K.get(i[1:], [])
        if not (any(UI.match(k) for k in ks) or not ks): continue
        if any(k.startswith('dlg.') for k in ks) and len(en) > 40: continue
        out.append((i, k1[en].most_common(1)[0][0]))
    with open(os.path.join(ROOT, 'data', 'k1_ui.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('id\tKO(1편 같은 원문 화면 글)\n')
        for i, k in sorted(out, key=lambda x: int(x[0][1:])): o.write('%s\t%s\n' % (i, k))
    print('1편 통일 %d줄 → data/k1_ui.tsv' % len(out))
if __name__ == '__main__':
    main()
