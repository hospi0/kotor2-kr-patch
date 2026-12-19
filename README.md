# 스타워즈 구공화국의 기사단 2: 시스 로드 (KOTOR 2, Xbox USA판) 한글 패치

Star Wars: Knights of the Old Republic II - The Sith Lords(Xbox)의 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Star Wars - Knights of the Old Republic II - The Sith Lords (USA).xiso.iso

## 방식

- 글: `dialog.tlk`(TLK V3.0) 문자열을 한글로 바꾸고, GUI 파일(gui.bif 안 GFF)과 대화 파일에 박힌 직접 글은 tlk 끝에 새 항목을 더해 STRREF 로 잇습니다.
- 글자: 실행 파일의 글자 그리기·폭 재기 15곳에 2바이트 한글 훅을 넣고, 한글 글꼴은 큰 텍스처 하나(fnt_d16x16)로 대사·메뉴가 함께 씁니다. 글꼴은 gui.erf 와 textures.bif 두 곳 모두 바꿉니다.
- 조사: 주인공 이름·숫자 토큰 뒤 «은(는)·이(가)·을(를)·과(와)»는 표식으로 넣고, 글자 훅이 앞 글자 받침을 보고 고릅니다.
- 캐시: 하드디스크 캐시(z:\cache)에 옛 대사 파일이 남지 않도록 캐시 표식 이름에 빌드 내용 해시를 넣습니다.
- 동영상: Bink 동영상 3편(오프닝 크롤 포함)에 한글 자막을 구워 다시 인코딩합니다. 소리는 원본과 같습니다.

## 폴더

- `data/` — 번역(`kotor2_ko_only.tsv`, id·한글)·용어(`glossary.tsv`·`spelling.tsv`)·말투 손질(`tone_ko.tsv`·`tone_claude.tsv`)·1편 화면 글 통일(`k1_ui.tsv`)·동영상 자막(`movie_ko.tsv`·`movie_map.tsv`)·글자표(`charmap.tsv`)
- `tools/` — 한 번에 빌드(`build.py`)·용어 적용(`apply_glossary.py`)·글꼴(`mkfont.py`)·대사와 GUI(`build_data.py`)·훅(`build_xbe.py`, 흉내 `sim_xbe.py`·`sim_josa.py`)·동영상(`movsub.py`)·디스크(`build_iso.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

원본 게임 데이터(디스크·대사 원문·음성·영상)와 글꼴 파일은 들어 있지 않습니다.
