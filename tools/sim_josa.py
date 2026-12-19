# -*- coding: utf-8 -*-
r"""조사 훅 흉내(12-20) — 빌드된 default.xbe 의 .krsub 도우미(edi·ebx 두 벌)를 unicorn 으로 직접 돌려
  앞 글자(영문 이름·숫자·받침 있는/없는 한글) + 표식 9F A0~A3 → 고른 글자 번호가 맞는지. 일부러 틀린 기대값 하나 넣어 검출 확인.
  python tools/sim_josa.py"""
import os, struct, sys
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import *
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    x = open(os.path.join(ROOT, 'work', 'build', 'default.xbe'), 'rb').read()
    base = struct.unpack_from('<I', x, 0x104)[0]; hp = struct.unpack_from('<I', x, 0x120)[0] - base
    sec = None
    for i in range(struct.unpack_from('<I', x, 0x11C)[0]):
        fl, va, vs, ra, rs, na = struct.unpack_from('<6I', x, hp + 56 * i)
        if va == 0x500000: sec = x[ra:ra + rs]
    cm = {}; enc = {}
    for l in list(open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'))[1:]:
        c, h, n = l.rstrip('\n').split('\t'); cm[c] = int(n); enc[c] = bytes.fromhex(h)
    # 도우미 시작 = 구역 처음(edi), 다음 16 정렬 뒤 ebx 판: 앞 판 끝(ret 뒤 0xCC 채움)에서 찾음
    hv = {'edi': 0x500000}
    o = sec.index(b'\xcc'); o += -o % 16
    while sec[o] == 0xCC: o += 1
    hv['ebx'] = 0x500000 + o
    def run(reg, buf):
        mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(0x500000, 0x1000); mu.mem_write(0x500000, sec[:0x1000])
        mu.mem_map(0x100000, 0x1000); mu.mem_write(0x100000, buf)
        mu.mem_map(0x200000, 0x1000); mu.reg_write(UC_X86_REG_ESP, 0x200800); mu.mem_write(0x200800, struct.pack('<I', 0x300000))
        mu.mem_map(0x300000, 0x1000)
        p = 0x100000 + buf.index(b'\x9f')
        mu.reg_write(UC_X86_REG_EDI if reg == 'edi' else UC_X86_REG_EBX, p)
        mu.reg_write(UC_X86_REG_ECX, 0x11111111); mu.reg_write(UC_X86_REG_EDX, 0x22222222)
        mu.emu_start(hv[reg], 0x300000, count=200)
        assert mu.reg_read(UC_X86_REG_ECX) == 0x11111111 and mu.reg_read(UC_X86_REG_EDX) == 0x22222222, '레지스터 보존 실패'
        return mu.reg_read(UC_X86_REG_EAX)
    K = lambda s: b''.join(enc[c] if c in enc else c.encode('latin1') for c in s)
    cases = [('HOSPI', 0, '는'), ('Aril Daris', 2, '를'), ('Daril', 0, '은'), ('Atton', 1, '이'), ('Kreiam', 3, '과'),
             ('3', 1, '이'), ('2', 1, '가'), ('10', 2, '을'), ('9', 3, '와'), ('반', 2, '을'), ('바스틸라', 0, '는'),
             ('제다이', 1, '가'), ('레반', 3, '과'), ('검', 0, '은')]
    ok = 0; bad = 0
    for reg in ('edi', 'ebx'):
        for name, kind, want in cases:
            if not all(c in enc or ord(c) < 0x80 for c in name): continue
            got = run(reg, K(name) + bytes([0x9F, 0xA0 + kind]) + b'\0')
            if got == cm[want]: ok += 1
            else: bad += 1; print('✗', reg, name, kind, want, got)
    seeded = run('edi', K('HOSPI') + b'\x9f\xa0\0') == cm['은']      # 일부러 틀린 기대(받침 없는 HOSPI → 은)는 거짓이어야
    print('조사 흉내 %d 통과 · %d 실패 · 일부러 틀린 기대 검출 %s' % (ok, bad, '✅' if not seeded else '✗'))
    sys.exit(1 if bad or seeded else 0)
if __name__ == '__main__':
    main()
