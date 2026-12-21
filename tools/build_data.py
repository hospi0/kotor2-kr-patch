# -*- coding: utf-8 -*-
r"""KOTOR 2 글·글꼴 자원 빌드(12-19, 1편 build_data 최종 구성 옮김)
  · dialog.TLK: data/kotor2_ko.tsv(T<번호>, apply_glossary 결과) + data/tlk_dups.tsv(같은 영어 문장 → 대표 번호 번역)
    → 2바이트 한글(data/charmap.tsv, mkfont 결과). 표에 없는 글자는 빌드 실패. 번역 없는 번호는 원문 그대로.
    G(gui 직접 글)·D(dlg 직접 글) 줄은 tlk 끝에 새 번호로 붙이고, 그 자리 STRREF 를 새 번호로(제자리 4B)
  · dataxbox/gui.bif: 글꼴 이름 dialogfont16x16·fnt_console·dialogfont10x10·dialogfont32x32 → fnt_d16x16(1편 교훈: 한글 큰 글꼴 하나)
    + 끝에 0 GUI_PAD(HDD 캐시가 크기로만 비교 — 1편 4차), chitin.key 의 gui.bif 크기도 맞춤
  · Modules/904MAL_dlg.erf: 904kreia 직접 글 두 줄(CExoLocString strref -1) → 새 tlk 번호, 내장 글 수 0(제자리)
  · gui.erf: fnt_d16x16 = 한글 글꼴(mkfont), dialogfont16x16·dialogfont10x10·fnt_console = 안전판 — 원본 바이트 두고 끝에 붙여 위치·크기만
    (1편 18차 교훈: 늘 램에 올라가는 묶음에 큰 글꼴을 여러 벌 넣지 말 것 — 2편은 gui.erf 한 곳)
  · 번역 입력이 없으면 data/poc_ko.tsv(시험 몇 줄)로
  python tools/build_data.py → work/build/dialog.TLK · gui.bif · chitin.key · gui.erf · 904MAL_dlg.erf
"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import aurora
DISC = os.path.join(ROOT, 'work', 'disc'); OUT = os.path.join(ROOT, 'work', 'build')
GUI_PAD = 12288
FONT_NAMES = (b'dialogfont16x16', b'fnt_console', b'dialogfont10x10', b'dialogfont32x32')
NEWREF = {}            # (종류, 원문) → 새 tlk 번호


def ko_path():
    p = os.path.join(ROOT, 'data', 'kotor2_ko.tsv')
    return p if os.path.exists(p) else os.path.join(ROOT, 'data', 'poc_ko.tsv')


def unesc(s):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t', '\\': '\\'}.get(m.group(1), '\\' + m.group(1)), s)


def charmap():
    m = {}
    for l in list(open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'))[1:]:
        c, h, n = l.rstrip('\n').split('\t'); m[c] = bytes.fromhex(h)
    return m


# 12-21 하스피(스위치 1편 «<A>을 눌러» → «A를»): A·B·X·Y 단추 토큰은 받침 없는 글자(에이·비·엑스·와이) → 뒤 조사를 받침 없는 꼴로
#  (번역 표뿐 아니라 보충·전용 번역까지 다 거치도록 대사 파일을 만드는 마지막 자리에서) · whbutton·blbutton 은 기종마다 그림이 달라 그대로
BTN_JOSA_K = [('을(를)', '를'), ('을', '를'), ('은', '는'), ('이', '가'), ('과', '와'), ('으로', '로'), ('이나', '나'), ('이라', '라')]


def button_josa(t):
    for a, b in BTN_JOSA_K:
        t = re.sub(r'(<[abxy]button>)' + re.escape(a) + (r'(?![가-힣])' if a in ('을', '은', '이', '과') else ''), r'\1' + b, t)
    return t


def encode(s, cm, sid):
    s = button_josa(s)                         # 12-21 단추 토큰 뒤 조사
    out = bytearray()
    for ch in s:
        if ord(ch) < 0x80: out.append(ord(ch))
        elif ch in cm: out += cm[ch]
        elif 0xA0 <= ord(ch) <= 0xFF: out.append(ord(ch))   # 12-20: 원문 Latin-1(102PER£) — 훅 첫 바이트(0x80~0x9F) 밖이라 원래 글자로 찍힘
        else: sys.exit('⛔글꼴 밖 글자 %r (%s) — mkfont 를 먼저 돌렸는지' % (ch, sid))
    return bytes(out)


def rows():
    out = []
    for l in list(open(ko_path(), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 4 and c[0]: out.append(c)
    return out


# 12-20 조사 훅(하스피 «은는은 … 병합 전역규칙»): 조사 짝·토큰 뒤 맨 조사 → 표식 9F A0~A3, 글자 훅이 앞 글자 받침으로 고름
JOSA_MARK = {'은(는)': 0, '는(은)': 0, '이(가)': 1, '가(이)': 1, '을(를)': 2, '를(을)': 2, '과(와)': 3, '와(과)': 3}
JOSA_TOK = re.compile(r'(<(?:FullName|FirstName|LastName|PlayerName|CUSTOM\d+)>)(은|는|이|가|을|를|과|와)(?![가-힣])')
JOSA_KIND = {'은': 0, '는': 0, '이': 1, '가': 1, '을': 2, '를': 2, '과': 3, '와': 3}


def josa_mark(s):
    for k, v in JOSA_MARK.items():
        s = s.replace(k, chr(0xE000 + v))
    return JOSA_TOK.sub(lambda m: m.group(1) + chr(0xE000 + JOSA_KIND[m.group(2)]), s)


def build_tlk():
    cm = charmap(); ko = {}; direct = []
    for k in range(4): cm[chr(0xE000 + k)] = bytes([0x9F, 0xA0 + k])   # 조사 표식
    for c in rows():
        if c[0].startswith('T') and c[3].strip(): ko[int(c[0][1:])] = c[3]
        elif c[0][:1] in 'GD' and re.search('[가-힣]', c[3]): direct.append(c)
    for l in list(open(os.path.join(ROOT, 'data', 'tlk_dups.tsv'), encoding='utf-8'))[1:]:
        c = l.rstrip('\n').split('\t')
        if len(c) >= 2 and c[0].startswith('T'):
            a, b = int(c[0][1:]), int(c[1][1:])
            if b in ko and a not in ko: ko[a] = ko[b]
    name = [f for f in os.listdir(DISC) if f.lower() == 'dialog.tlk'][0]
    b = open(os.path.join(DISC, name), 'rb').read(); assert b[:8] == b'TLK V3.0'
    lang, n, so = struct.unpack_from('<III', b, 8)
    ents = bytearray(b[20:20 + 40 * n]); pool = bytearray(); done = 0
    for i in range(n):
        fl, snd, vv, vp, off, ln, sl = struct.unpack_from('<I16sIIIIf', ents, 40 * i)
        s = b[so + off:so + off + ln] if fl & 1 else b''
        if i in ko and fl & 1:
            s = encode(josa_mark(unesc(ko[i]).rstrip(' ') if not s.endswith(b' ') else unesc(ko[i])), cm, 'T%d' % i); done += 1
        struct.pack_into('<II', ents, 40 * i + 28, len(pool), len(s)); pool += s
    tail = bytearray()
    for k, c in enumerate(direct):
        s = encode(josa_mark(unesc(c[3])), cm, c[0]); NEWREF[(c[0][0], c[2])] = n + k
        e = bytearray(40); struct.pack_into('<I16sIIIIf', e, 0, 1, b'', 0, 0, len(pool), len(s), 0.0)
        tail += e; pool += s
    n2 = n + len(direct)
    out = bytearray(b[:20] + bytes(ents) + bytes(tail) + bytes(pool)); struct.pack_into('<II', out, 12, n2, 20 + 40 * n2)
    open(os.path.join(OUT, 'dialog.TLK'), 'wb').write(out)
    t = aurora.tlk(os.path.join(OUT, 'dialog.TLK')); assert len(t) == n2
    print('dialog.TLK 문자열 %d · 번역 넣음 %d · 직접 글 %d · %d B (입력 %s)' % (n2, done, len(direct), len(out), os.path.basename(ko_path())))


def gff_strref(d, base, kind, want_type):
    """GFF(bytearray d, 시작 base) 안 구조: kind G = TEXT(10)+STRREF(4)=-1 · kind D = Text(12) strref -1 내장 글 → NEWREF 번호(제자리)"""
    so, sc, fo, fc, lo, lc, fdo, fdc, fio, fic, lio, lic = struct.unpack_from('<12I', d, base + 8)
    lab = [bytes(d[base + lo + 16 * i:base + lo + 16 * i + 16]).rstrip(b'\0').decode('latin1') for i in range(lc)]
    hit = []
    for s_ in range(sc):
        st, dd, cnt = struct.unpack_from('<III', d, base + so + 12 * s_)
        idx = [dd] if cnt == 1 else [struct.unpack_from('<I', d, base + fio + dd + 4 * j)[0] for j in range(cnt)] if cnt > 1 else []
        f = {}
        for i in idx:
            t, li, v = struct.unpack_from('<III', d, base + fo + 12 * i); f[lab[li]] = (i, t, v)
        if kind == 'G' and 'TEXT' in f and 'STRREF' in f and f['TEXT'][1] == 10 and f['STRREF'][1] == 4:
            o = base + fdo + f['TEXT'][2]; ln = struct.unpack_from('<I', d, o)[0]; txt = bytes(d[o + 4:o + 4 + ln]).decode('latin1')
            if ('G', txt) in NEWREF and f['STRREF'][2] == 0xFFFFFFFF:
                struct.pack_into('<I', d, base + fo + 12 * f['STRREF'][0] + 8, NEWREF[('G', txt)]); hit.append(txt)
        if kind == 'D' and 'Text' in f and f['Text'][1] == 12:
            o = base + fdo + f['Text'][2]; tot, sref, cn = struct.unpack_from('<III', d, o)
            if sref == 0xFFFFFFFF and cn:
                sid, ln = struct.unpack_from('<II', d, o + 12); txt = bytes(d[o + 20:o + 20 + ln]).decode('latin1')
                if ('D', txt) in NEWREF:
                    struct.pack_into('<II', d, o + 4, NEWREF[('D', txt)], 0); hit.append(txt)
    return hit


# 12-20 v0.91: 대화 답 목록 LB_REPLIES 높이 57(19×3줄) → 두 줄 선택지가 섞여 4줄 넘으면 줄 단위로 밀려 선택 엉킴(스위치판 실기 확인, 같은 GUI)
#  → 5줄(95)·스크롤바 같이·패널 66→101(378+101=479, 화면 480 안쪽) — 정수 값만 제자리
GUI_EXTENT = {'dialog_x': {('LB_REPLIES', 'HEIGHT'): (57, 95), ('SCROLLBAR', 'HEIGHT'): (57, 95), ('TGuiPanel', 'HEIGHT'): (66, 101)},
# 12-21 하스피 제보 «A 버튼과 글자 사이가 너무 넓다»: 카메라 화면 LBL_RETURN(74~570) 오른쪽 정렬(20) — 영어는 칸을 거의 채워 단추(LBL_A 83~105) 옆에 붙었지만 한글은 짧아 벌어짐
#  → 왼쪽 정렬(17, 세로 가운데 그대로) + 칸 시작을 단추 바로 오른쪽(108, INNEROFFSET 8)으로
              'computercam_x': {('LBL_RETURN', 'LEFT'): (74, 108), ('LBL_RETURN', 'WIDTH'): (496, 462), ('LBL_RETURN', 'ALIGNMENT'): (20, 17)}}


def gff_extent(d, base, edits):
    """GFF(bytearray d, 시작 base) 안 TAG 가 붙은 구조의 EXTENT 정수 값만 제자리로 — 칸마다 정확히 한 번"""
    so, sc, fo, fc, lo, lc, fdo, fdl, fio, fil, lio, lil = struct.unpack_from('<12I', d, base + 8)
    labels = [bytes(d[base + lo + 16 * i:base + lo + 16 * i + 16]).rstrip(b'\0').decode() for i in range(lc)]
    def fields(si):
        t, o, n = struct.unpack_from('<iII', d, base + so + 12 * si)
        return [o] if n == 1 else list(struct.unpack_from('<%dI' % n, d, base + fio + o))
    def get(fi): return struct.unpack_from('<III', d, base + fo + 12 * fi)
    done = {}
    def walk(si, tag):
        fl = fields(si); mytag = tag
        for fi in fl:
            t, l, v = get(fi)
            if labels[l] == 'TAG' and t == 10:
                n = struct.unpack_from('<I', d, base + fdo + v)[0]; mytag = bytes(d[base + fdo + v + 4:base + fdo + v + 4 + n]).decode('latin1')
        for fi in fl:
            t, l, v = get(fi)
            if t == 14:
                if labels[l] in ('EXTENT', 'TEXT'):                 # 12-21: TEXT 안 ALIGNMENT 도(정수 값 제자리)
                    for fj in fields(v):
                        t2, l2, v2 = get(fj); key = (mytag, labels[l2])
                        if key in edits:
                            old, new = edits[key]; assert t2 == 5 and v2 == old, (key, t2, v2)
                            struct.pack_into('<i', d, base + fo + 12 * fj + 8, new); done[key] = done.get(key, 0) + 1
                else: walk(v, mytag)
            elif t == 15:
                n = struct.unpack_from('<I', d, base + lio + v)[0]
                for x in struct.unpack_from('<%dI' % n, d, base + lio + v + 4): walk(x, mytag)
    walk(0, '')
    assert set(done) == set(edits) and all(c == 1 for c in done.values()), done
    return len(done)


def build_gui():
    g = bytearray(open(os.path.join(DISC, 'dataxbox', 'gui.bif'), 'rb').read()); n = 0
    for nm in FONT_NAMES:
        for m in list(re.finditer(re.escape(bytes([len(nm)]) + nm), g)):
            L = len(m.group()); g[m.start():m.start() + L] = (b'\x0afnt_d16x16' + b'\0' * L)[:L]; n += 1
    assert n == 3135 + 478 + 101 + 2 + 2, n                # dialogfont16x16 3,135(+ 뒤에 «8» 붙은 2) · fnt_console 478 · 10x10 101 · 32x32 2
    nv, nf, vo = struct.unpack_from('<III', g, 8); seen = []
    for k in range(nv):
        rid, off, sz, typ = struct.unpack_from('<IIII', g, vo + 16 * k)
        if g[off:off + 4] == b'GUI ': seen += gff_strref(g, off, 'G', 10)
    miss = {t for (k, t) in NEWREF if k == 'G'} - set(seen); assert not miss, ('gui 직접 글 못 찾음', miss)
    key = aurora.Key(os.path.join(DISC, 'chitin.key')); ne = 0
    for nm, ed in GUI_EXTENT.items():
        ri = key.res[(nm, 2047)][1]
        ent = [(off, sz) for k_ in range(nv) for rid, off, sz, typ in [struct.unpack_from('<IIII', g, vo + 16 * k_)] if rid & 0xFFFFF == ri]
        assert len(ent) == 1 and g[ent[0][0]:ent[0][0] + 4] == b'GUI ', (nm, ent)
        ne += gff_extent(g, ent[0][0], ed)
    print('GUI 칸 크기 %d곳(%s)' % (ne, ', '.join(GUI_EXTENT)))
    g += b'\0' * GUI_PAD
    open(os.path.join(OUT, 'gui.bif'), 'wb').write(g)
    k = bytearray(open(os.path.join(DISC, 'chitin.key'), 'rb').read())
    nb, nk, ob, okk = struct.unpack_from('<4I', k, 8); hit = 0
    for i in range(nb):
        sz, no, nl, dr = struct.unpack_from('<IIHH', k, ob + 12 * i)
        if k[no:no + nl].rstrip(b'\0').decode('latin1').replace('\\', '/').lower().endswith('gui.bif'):
            assert sz == len(g) - GUI_PAD; struct.pack_into('<I', k, ob + 12 * i, len(g)); hit += 1
    assert hit == 1; open(os.path.join(OUT, 'chitin.key'), 'wb').write(k)
    print('gui.bif 글꼴 이름 %d곳 → fnt_d16x16 · 직접 글 STRREF %d곳 · %d B' % (n, len(seen), len(g)))


def erf_replace(src, dst, repl=None, edit=None):
    """ERF V1.0 다시 쓰기(12-19 2편): edit(이름.확장자, bytearray) = 같은 크기 제자리 고치기 · repl {이름.확장자: 새 바이트} = 크기 바뀜
    → 자원 자료를 «원래 순서·사이 바이트 그대로» 다시 깔고 뒤만 민다(끝에 붙이면 원본이 남아 묶음이 커짐 — 1편 18차 상주 메모리 교훈)"""
    d = bytes(open(src, 'rb').read()); assert d[4:8] == b'V1.0', d[:8]
    nl, ls, n, ol, ok, orl = struct.unpack_from('<6I', d, 8); repl = dict(repl or {}); data = {}
    ent = []
    for i in range(n):
        nm = d[ok + 24 * i:ok + 24 * i + 16].rstrip(b'\0').decode('latin1').lower()
        rid, t = struct.unpack_from('<IH', d, ok + 24 * i + 16); key = '%s.%s' % (nm, aurora.tname(t))
        off, sz = struct.unpack_from('<II', d, orl + 8 * rid); ent.append((off, sz, rid, key))
        b = d[off:off + sz]
        if key in repl: data[rid] = repl[key]
        elif edit:
            bb = bytearray(b)
            if edit(key, bb): assert len(bb) == sz; data[rid] = bytes(bb); repl[key] = data[rid]
    ent.sort(); first = ent[0][0]; assert first >= orl + 8 * n
    out = bytearray(d[:first]); pos = first; prev_end = first
    for off, sz, rid, key in ent:
        assert off >= prev_end, ('자원 겹침', key)
        out += d[prev_end:off]                                  # 사이 바이트 그대로
        new = data.get(rid, d[off:off + sz])
        struct.pack_into('<II', out, orl + 8 * rid, len(out), len(new)); out += new; prev_end = off + sz
    out += d[prev_end:]                                         # 꼬리 그대로
    open(dst, 'wb').write(out)
    r = aurora.Rim(dst); o = aurora.Rim(src)
    for k in o.res:
        kk = '%s.%s' % (k[0], aurora.tname(k[1]))
        assert r.res[k] == (repl[kk] if kk in repl else o.res[k]), kk
    return len(data), len(out)


def build_dlg():
    got = []
    def edit(key, b):
        if not key.endswith('.dlg'): return False
        h = gff_strref(b, 0, 'D', 12); got.extend(h); return bool(h)
    h, sz = erf_replace(os.path.join(DISC, 'Modules', '904MAL_dlg.erf'), os.path.join(OUT, '904MAL_dlg.erf'), edit=edit)
    miss = {t for (k, t) in NEWREF if k == 'D'} - set(got); assert not miss, ('dlg 직접 글 못 찾음', miss)
    print('904MAL_dlg.erf 직접 글 %d줄 · dlg %d개 · %d B' % (len(got), h, sz))


def bif_replace(bifname, repl):
    """12-19 PoC 1차 실기: 글꼴 텍스처는 gui.erf 가 아니라 chitin.key → dataxbox/textures.bif 에서 읽음(메인 메뉴 = 원본 fnt_d16x16 모양)
    → bif 끝에 새 자원을 붙이고 변수 자원표의 위치·크기만 고침(bif 는 필요할 때만 읽어 메모리 안 늘어남) + chitin.key 의 bif 크기"""
    kp = os.path.join(OUT, 'chitin.key'); k = bytearray(open(kp, 'rb').read())
    key = aurora.Key(kp); bi = [i for i, b in enumerate(key.bifs) if b.lower() == bifname.lower()]; assert len(bi) == 1, bifname; bi = bi[0]
    d = bytearray(open(os.path.join(DISC, *bifname.split('/')), 'rb').read()); assert d[:8] == b'BIFFV1  '
    nv, nf, vo = struct.unpack_from('<3I', d, 8); ent = {}
    for i in range(nv):
        rid, off, sz, ty = struct.unpack_from('<4I', d, vo + 16 * i); ent[rid & 0xFFFFF] = i
    old = len(d); hit = 0
    for name, new in repl.items():
        nm, e = name.rsplit('.', 1); b, r = key.res[(nm, aurora.EXT[e])]; assert b == bi, name
        d += b'\0' * (-len(d) % 16); pos = len(d); d += new
        struct.pack_into('<II', d, vo + 16 * ent[r] + 4, pos, len(new)); hit += 1
    open(os.path.join(OUT, os.path.basename(bifname)), 'wb').write(d)
    nb, nk, ob, okk = struct.unpack_from('<4I', k, 8); n = 0
    for i in range(nb):
        sz, no, nl, dr = struct.unpack_from('<IIHH', k, ob + 12 * i)
        if i == bi: assert sz == old; struct.pack_into('<I', k, ob + 12 * i, len(d)); n += 1
    assert n == 1; open(kp, 'wb').write(k)
    R = aurora.Res(kp, OUT if False else os.path.join(DISC))   # 검사: 새 bif 로 꺼내 보기
    B = aurora.Bif(os.path.join(OUT, os.path.basename(bifname)))
    for name, new in repl.items():
        nm, e = name.rsplit('.', 1); b, r = key.res[(nm, aurora.EXT[e])]; assert B.get(r) == new, name
    print('%s 글꼴 교체 %d · %d → %d B' % (bifname, hit, old, len(d)))


def build_fonts():
    B = lambda n: open(os.path.join(OUT, n), 'rb').read()
    repl = {'fnt_d16x16.txb': B('fnt_d16x16.txb'), 'dialogfont16x16.txb': B('dialogfont16x16_guard.txb'),
            'dialogfont10x10.txb': B('dialogfont10x10_guard.txb'), 'fnt_console.txb': B('fnt_console_guard.txb')}
    h, sz = erf_replace(os.path.join(DISC, 'gui.erf'), os.path.join(OUT, 'gui.erf'), repl)
    assert h == 4; print('gui.erf 글꼴 교체 %d · %d B' % (h, sz))
    bif_replace('dataxbox/textures.bif', repl)


def main():
    sys.stdout.reconfigure(encoding='utf-8'); os.makedirs(OUT, exist_ok=True)
    build_tlk(); build_gui(); build_dlg(); build_fonts()


if __name__ == '__main__':
    main()
