# -*- coding: utf-8 -*-
r"""KOTOR 2 한 번에 빌드(12-19, 하스피 «번역 오면 넣기만 하면 다 끝나게»)
  순서: ① 번역 검사(check_tr → work/check_tr.tsv) ② 용어집·말투·표기 적용(apply_glossary --write → data/kotor2_ko.tsv)
        ③ 글꼴(mkfont: 번역 글자 모음 → fnt_d16x16·안전판·charmap) ④ 자원(build_data: tlk·gui.bif·chitin.key·904MAL_dlg.erf·gui.erf)
        ⑤ xbe(build_xbe) + 흉내 검산(sim_xbe 60/60) ⑥ 동영상 자막(movsub build: KreMov01·ScnMov01·PerMov01)
        ⑦ ISO(build_iso → work/build/kotor2_kr.iso)  ⑧ --install 일 때만 F: 덮어쓰기 + md5 대조(빌드·설치는 하스피 허락 뒤)
  python tools/build.py [번역 폴더(기본 my files/번역)] [--no-movie] [--install]
  번역 폴더가 없으면 ①② 건너뛰고 data/kotor2_ko.tsv(없으면 시험 입력 data/poc_ko.tsv)로 빌드"""
import hashlib, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PY = sys.executable
SRC = r'D:\hospi\My Documents\한글패치\xbox\xbox\Star Wars - Knights of the Old Republic II - The Sith Lords (USA).xiso.iso'
ISO = os.path.join(ROOT, 'work', 'build', 'kotor2_kr.iso')
INST = os.path.join(r'F:\hospi\roms\xbox roms', os.path.basename(SRC))


def run(*a):
    print('▶', ' '.join(os.path.basename(x) if i == 0 else x for i, x in enumerate(a)), flush=True)
    r = subprocess.run([PY, *a], cwd=ROOT)
    if r.returncode: sys.exit('⛔ 실패: %s' % ' '.join(a))


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    return h.hexdigest()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    tr = args[0] if args else os.path.join(ROOT, 'my files', '번역')
    T = lambda n: os.path.join(HERE, n + '.py')
    if os.path.isdir(tr):
        run(T('check_tr'), tr)
        run(T('apply_glossary'), tr, '--write')
    else:
        print('번역 폴더 없음 → 있는 입력으로 빌드:', 'data/kotor2_ko.tsv' if os.path.exists(os.path.join(ROOT, 'data', 'kotor2_ko.tsv')) else 'data/poc_ko.tsv(시험)')
    run(T('mkfont')); run(T('build_data')); run(T('build_xbe')); run(T('sim_xbe')); run(T('sim_josa'))
    if '--no-movie' not in sys.argv:
        mv = os.path.join(ROOT, 'work', 'build', 'movies')
        if os.path.isdir(mv): shutil.rmtree(mv)              # 옛 자막 영상이 남아 ISO 에 들어가지 않게
        run(T('movsub'), 'build')
    else:                                                    # 12-20 하스피 «동영상도 빼고»: 옛 자막 영상이 ISO 에 들어가지 않게 옮겨 둠
        mv = os.path.join(ROOT, 'work', 'build', 'movies')
        if os.path.isdir(mv):
            off = mv + '_off'
            if os.path.isdir(off): shutil.rmtree(off)
            os.rename(mv, off); print('동영상 뺌 → work/build/movies_off')
    run(T('build_iso'), SRC, ISO)
    m = md5(ISO); print('ISO', ISO, m)
    if '--install' in sys.argv:
        shutil.copyfile(ISO, INST); m2 = md5(INST)
        assert m2 == m, ('F: 설치본 md5 다름', m2); print('✅ F: 설치', INST, m2)


if __name__ == '__main__':
    main()
