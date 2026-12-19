# -*- coding: utf-8 -*-
r"""저장소용 번역 — data/kotor2_ko.tsv 에서 id·한글만(영어 원문 빼고) → data/kotor2_ko_only.tsv (1편과 같은 꼴)
  python tools/ko_only.py"""
import os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'kotor2_ko.tsv'), encoding='utf-8'))[1:]]
out = ['id\tKO\n'] + ['%s\t%s\n' % (r[0], r[3]) for r in rows if len(r) > 3 and re.search('[가-힣]', r[3])]
open(os.path.join(ROOT, 'data', 'kotor2_ko_only.tsv'), 'w', encoding='utf-8', newline='').write(''.join(out))
print('kotor2_ko_only.tsv', len(out) - 1)
