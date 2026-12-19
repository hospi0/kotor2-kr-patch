# -*- coding: utf-8 -*-
r"""화자 표(12-19) — 모든 dlg 의 EntryList(NPC 줄: Speaker 태그, 비면 대화 주인)·ReplyList(주인공 줄)
  → work/speakers.json: {strref: [[dlg, 'npc'|'pc', speaker 태그]]}
  · 다른 dlg 에도 같은 번호가 나올 수 있어 목록으로 둠
  · 12-20: 주인공 줄은 «그 줄로 이어지는 NPC 줄의 화자»를 상대로 적음(pc 항목 세 번째 칸 = 상대 태그, 비면 대화 주인 '')
    — 하스피 «말투검사가 제대로 된거야?»: 페라거스 크레이아 대화(지역 dlg) 주인공 줄이 검사에서 빠졌었음
  python tools/speakers.py"""
import collections, glob, json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora


def tree(d):
    """GFF → 최상위 구조 dict (List 는 dict 목록, Struct 는 dict, 숫자·문자열·LocString strref)"""
    so, sc, fo, fc, lo, lc, fdo, fds, fio, fis, lio, lis = struct.unpack_from('<12I', d, 8)
    labels = [d[lo + 16 * i:lo + 16 * i + 16].rstrip(b'\0').decode('latin1') for i in range(lc)]
    def st(si):
        typ, di, n = struct.unpack_from('<3I', d, so + 12 * si)
        idx = [di] if n == 1 else ([struct.unpack_from('<I', d, fio + di + 4 * k)[0] for k in range(n)] if n else [])
        o = {}
        for fi in idx:
            ft, li, v = struct.unpack_from('<3I', d, fo + 12 * fi); lab = labels[li]
            if ft == 10:
                m, = struct.unpack_from('<I', d, fdo + v); o[lab] = d[fdo + v + 4:fdo + v + 4 + m].decode('latin1')
            elif ft == 12:
                o[lab] = struct.unpack_from('<I', d, fdo + v + 4)[0]
            elif ft == 14:
                o[lab] = st(v)
            elif ft == 15:
                k, = struct.unpack_from('<I', d, lio + v)
                o[lab] = [st(struct.unpack_from('<I', d, lio + v + 4 + 4 * q)[0]) for q in range(k)]
            elif ft in (0, 1, 2, 3, 4, 5):
                o[lab] = v
        return o
    return st(0)


def dlg_lines(d):
    top = tree(d); E = top.get('EntryList', []); R = top.get('ReplyList', [])
    to = collections.defaultdict(set)                  # 주인공 줄 번호 → 그 줄을 부르는 NPC 줄 화자들
    for e in E:
        for r in e.get('RepliesList', []):
            if 'Index' in r: to[r['Index']].add(e.get('Speaker', '').lower())
    out = []
    for e in E:
        s = e.get('Text', 0xFFFFFFFF)
        if s != 0xFFFFFFFF: out.append((s, 'npc', e.get('Speaker', '')))
    for k, r in enumerate(R):
        s = r.get('Text', 0xFFFFFFFF)
        if s == 0xFFFFFFFF: continue
        for sp in (to.get(k) or {''}):
            out.append((s, 'pc', sp))
    return out


def main():
    W = os.path.join(ROOT, 'work'); seen = set(); res = []
    R = aurora.Res(os.path.join(W, 'disc', 'chitin.key'), os.path.join(W, 'disc'))
    for (n, t), (b, i) in R.k.res.items():
        if aurora.tname(t) == 'dlg':
            res.append((n, R.bif(b).get(i)))
    for p in glob.glob(os.path.join(W, 'disc', '**', '*.*'), recursive=True):
        if p.lower().endswith(('.rim', '.erf', '.mod')) and 'SWRC' not in p:
            try: r = aurora.Rim(p)
            except Exception: continue
            for (n, t), d in r.res.items():
                if aurora.tname(t) == 'dlg':
                    res.append((n, d))
    m = collections.defaultdict(list); bad = 0
    for n, d in res:
        n = n.decode('latin1') if isinstance(n, bytes) else n
        try: L = dlg_lines(d)
        except Exception: bad += 1; continue
        for sref, role, spk in L:
            k = (n, role, spk.lower())
            if k not in m[sref]: m[sref].append(k)
    json.dump(m, open(os.path.join(W, 'speakers.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('dlg %d개(못 읽음 %d) · 번호 %d개 · npc %d · pc %d' % (len(res), bad, len(m),
          sum(1 for v in m.values() if any(x[1] == 'npc' for x in v)), sum(1 for v in m.values() if any(x[1] == 'pc' for x in v))))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
