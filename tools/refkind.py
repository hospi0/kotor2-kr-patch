# -*- coding: utf-8 -*-
r"""번호별 참조 «종류»(12-20, 읽기만) — 어떤 자원의 어떤 칸이 tlk 번호를 쓰는지
  GFF: «형식.칸»(utp.LocName · dlg.Text · uts.LocName …) · 2da: «2da:이름» · ncs: «ncs»
  → work/refkind.json {번호: [종류…]}   (영어 남은 줄 중 화면에 뜨는 글 거르기용)
  python tools/refkind.py"""
import collections, glob, json, os, pickle, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora, gff, refscan
GFFT = {'uti', 'utc', 'utp', 'utd', 'ute', 'utm', 'utt', 'utw', 'uts', 'dlg', 'gui', 'are', 'git', 'ifo', 'jrl', 'fac', 'itp', 'bic'}
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    W = os.path.join(ROOT, 'work'); res = {}; kind = collections.defaultdict(set)
    R = aurora.Res(os.path.join(W, 'disc', 'chitin.key'), os.path.join(W, 'disc'))
    def add(n, t, d):
        if aurora.tname(t) in GFFT: res.setdefault(hash(d), (n, aurora.tname(t), d))
    for (n, t), (b, i) in R.k.res.items():
        if aurora.tname(t) in GFFT: add(n, t, R.bif(b).get(i))
    for p in glob.glob(os.path.join(W, 'disc', '**', '*.*'), recursive=True):
        if p.lower().endswith(('.rim', '.erf', '.mod')) and 'SWRC' not in p:
            try: r = aurora.Rim(p)
            except Exception: continue
            for (n, t), d in r.res.items(): add(n, t, d)
    for n, tn, d in res.values():
        try: sig, fs = gff.walk(d)
        except Exception: continue
        for lab, t, v in fs:
            if t == 12 and v[0] != 0xFFFFFFFF: kind[v[0]].add(tn + '.' + lab)
            elif t in (4, 5) and 'strref' in lab.lower() and v not in (0xFFFFFFFF, 0): kind[v].add(tn + '.' + lab)
    P = pickle.load(open(os.path.join(W, 'res_2da_ncs.pkl'), 'rb'))
    for h, (w, n, tn, d) in P.items():
        if tn == '2da':
            try: cols, cells = refscan.twoda(d)
            except Exception: continue
            for c in cells:
                if c.isdigit(): kind[int(c)].add('2da:' + n)
        elif tn == 'ncs':
            for m in re.finditer(rb'\x04\x03(....)', d, re.S):
                kind[struct.unpack('>i', m.group(1))[0]].add('ncs')
    json.dump({k: sorted(v) for k, v in kind.items()}, open(os.path.join(W, 'refkind.json'), 'w'), ensure_ascii=False)
    print('번호', len(kind))
if __name__ == '__main__':
    main()
