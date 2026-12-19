# -*- coding: utf-8 -*-
r"""build_xbe 결과 검산(12-19): 15곳마다 원본·패치 xbe 를 unicorn 으로 자리 → 원래 다음 명령까지 실행해 레지스터 비교
  글자 바이트: 'A'(0x41), 한글 앞+뒤(0x81 0xA5 → 256+96+5), 뒤 바이트 단독(0xC0), 앞 바이트 + 비정상 뒤(0x85 0x41)"""
import os, struct, sys
sys.stdout.reconfigure(encoding="utf-8")
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import *
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import build_xbe as B
ROOT = B.ROOT
R = dict(eax=UC_X86_REG_EAX, ebx=UC_X86_REG_EBX, ecx=UC_X86_REG_ECX, edx=UC_X86_REG_EDX, esi=UC_X86_REG_ESI, edi=UC_X86_REG_EDI, ebp=UC_X86_REG_EBP, esp=UC_X86_REG_ESP)


def load(path):
    b = open(path, 'rb').read(); P = lambda o: struct.unpack_from('<I', b, o)[0]
    hp = P(0x120) - 0x10000; mu = Uc(UC_ARCH_X86, UC_MODE_32); mu.mem_map(0x10000, 0x600000)
    for k in range(P(0x11C)):
        o = hp + 0x38 * k; va, ra, rs = P(o + 4), P(o + 12), P(o + 16); mu.mem_write(va, b[ra:ra + rs])
    mu.mem_map(0x7000000, 0x100000)                      # 글자·스택·구조체
    return mu


def run(path, site, end, reg, buf, small):
    mu = load(path); mu.mem_write(0x7000100, buf)
    st = dict(eax=0x11111111, ebx=0x7000200, ecx=0x22222200, edx=0x7000300, esi=0x7000400, edi=0x7000500, ebp=0x7000600, esp=0x7080000)
    st[reg] = 0x7000100
    if small: st['ecx'] = (st['ecx'] & ~0xFF) | buf[0]; st['eax'] = (st['eax'] & ~0xFF) | buf[0]
    for k, v in st.items(): mu.reg_write(R[k], v)
    mu.emu_start(site, end, count=200)
    return {k: mu.reg_read(R[k]) for k in R}


def expect(buf):
    a, c = buf[0], buf[1]
    if 0x80 <= a < 0xA0 and c >= 0xA0: return 256 + (a - 0x80) * 96 + (c - 0xA0)
    return a


src = os.path.join(ROOT, 'work', 'disc', 'default.xbe'); dst = os.path.join(ROOT, 'work', 'build', 'default.xbe')
_, patches = B.build(open(src, 'rb').read())
ok = n = 0
for s, old, new, take in patches:
    reg = B.SITES[s]; end = s + len(old); small = take[0].op_str in ('eax, al', 'eax, cl')
    for buf in (b'A\0', b'\x81\xa5', b'\xc0\0', b'\x85A'):
        a = run(src, s, end, reg, buf, small); p = run(dst, s, end, reg, buf, small)
        e = expect(buf); exp_eax = a['eax'] if e == buf[0] else None
        good = all(a[k] == p[k] for k in R if k != 'eax')
        if e == buf[0]: good &= a['eax'] == p['eax']
        else:   # 원래 코드의 eax 계산(×3 등)을 번호 e 로 다시
            a2 = run(src, s, end, reg, bytes([0x41]) + buf[1:], small)
            good &= (p['eax'] - a2['eax']) == (a['eax'] - a2['eax']) * 0 + ((e - 0x41) * (a['eax'] - a2['eax']) // (buf[0] - 0x41) if buf[0] != 0x41 else 0)
        n += 1; ok += good
        if not good: print('✗', hex(s), buf.hex(), {k: hex(v) for k, v in a.items()}, {k: hex(v) for k, v in p.items()})
print('흉내 %d/%d 통과' % (ok, n))
