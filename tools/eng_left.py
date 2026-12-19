# -*- coding: utf-8 -*-
r"""영어 남은 줄 중 «화면에 뜨는 글»만(12-20, 하스피) — work/check_tr.tsv(영어 그대로·영어 섞임) + work/refkind.json + work/refs.json
  · 빼는 것: {} 안(엔진이 안 띄움)·웨이포인트/트리거/소리/조우/모듈 이름·Ambient Bed·Do Not Translate·밑줄 이름표·드로이드 삑소리·:: 효과음 ::
  · 영어 섞임: {} 밖에 영어 낱말(허용: HK-47·T3-M4·G0-T0 등 이름표·<CUSTOM> 토큰)이 남은 줄만
  → work/eng_left.tsv (id, 종류, 참조, EN, KO)
  python tools/eng_left.py"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
HIDE = re.compile(r'^(git\.LocalizedName|utt\.|uts\.|utw\.LocalizedName|ute\.|ifo\.|itp\.|2da:(ambientsound|soundset|bindablekeys|pack|combatanimations|portraits|appearance|footstep))')
BEEP = re.compile(r"(?i)^(?=.*(?:([eiou])\1|-))[\s.!?,…\-:*bdeikoprtuvwz]+$")   # 12-20: 옛 식은 Dexterity·Delete·Repair 까지 삼킴 → 삑소리 글자만·모음 겹침/하이픈 필수
OKW = re.compile(r'HK-?\d+|T3-?M4|G0-?T0|T1-?\w+|<[^>]*>|\b(?:PC|NPC|DC\d*|XP|HP|FP|ID|OK|TSF|CSD|NND|K1|K2|II|III|IV|V)\b|\b[A-Z0-9]*\d[A-Z0-9]*(?:-[A-Z0-9]+)*\b|\bCAM-[\w-]+')
BEEPW = re.compile(r'(?i)^(?=.*e{2,}|.*-)[bdeikprtvwz\-]+$')
ALLOW = set('TSF CSD CNS GNS HUD BACK START TAB Xbox VII VIII PER TEL LTED LDET LEDT ELTD LTDE TLED ETLD feb dce eba fac fdc acd void main switch case return include else null lvalue StartingConditional localn'.split())
DEV = re.compile(r'\(ID \d+\)|^Sample \d|^\*{3,}|\bSet (?:my |the )?\w+ to \d|\[Set \w|\bflag\b|^Full (?:Left|Right)|^Ceiling \(\d')
def vis(s): return re.sub(r'\{[^}]*\}', ' ', s).strip()
def hidden_text(v):
    return (not v or re.search(r'(?i)do not translate|should not be translated|ambient bed|\btrigger\b|^waypoint$', v)
            or re.fullmatch(r'[\w\-\.\'£]+', v) and (re.search(r'[_0-9£]', v) or v.islower() or re.search(r'[a-z][A-Z]', v))
            or re.fullmatch(r'\s*::.*::\s*', v) or BEEP.match(v))
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    K = json.load(open(os.path.join(ROOT, 'work', 'refkind.json'), encoding='utf-8'))
    S = json.load(open(os.path.join(ROOT, 'work', 'refs.json'), encoding='utf-8'))
    rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, 'work', 'check_tr.tsv'), encoding='utf-8')][1:]
    out = []; cnt = collections.Counter()
    for r in rows:
        if r[1] not in ('영어 그대로', '영어 섞임'):
            continue
        i, en, ko = r[0], r[3], r[4]
        ks = K.get(i[1:], []); src = S.get(i[1:], [])
        shown = [k for k in ks if not HIDE.match(k)]
        if any(k == '2da:credits' for k in ks):
            cnt['제작진(손 안 댐)'] += 1; continue
        if DEV.search(en):
            cnt['개발용 대화'] += 1; continue
        if ks and not shown:
            cnt['숨은 자원'] += 1; continue
        if not ks and not any(s.startswith('xbe') for s in src):
            cnt['참조 없음'] += 1; continue
        v = vis(en if r[1] == '영어 그대로' else ko)
        if r[1] == '영어 그대로':
            if hidden_text(v):
                cnt['이름표·삑소리'] += 1; continue
            words = [v]
        else:
            rest = re.sub(r'\[[^\]]*\]', lambda m: m.group(0) if re.search('[A-Za-z]{3}', m.group(0)) and not re.search('[가-힣]', m.group(0)) else ' ', v)
            rest = OKW.sub(' ', rest.replace('\\n', ' '))
            words = [w for w in re.findall(r"[A-Za-z][A-Za-z'\-]{2,}", rest) if not BEEP.match(w) and not BEEPW.match(w) and w not in ALLOW]
            if not words:
                cnt['섞임(괜찮음)'] += 1; continue
        cnt[r[1]] += 1
        out.append((i, r[1], ','.join(shown[:3]) or 'xbe', ' '.join(dict.fromkeys(words)) if r[1] == '영어 섞임' else '', en, ko))
    with open(os.path.join(ROOT, 'work', 'eng_left.tsv'), 'w', encoding='utf-8', newline='') as o:
        o.write('id\t종류\t참조\t남은 영어\tEN\tKO\n')
        for x in out: o.write('\t'.join(x) + '\n')
    print(len(out), cnt.most_common())
if __name__ == '__main__':
    main()
