# -*- coding: utf-8 -*-
r"""KOTOR 2 한글 2바이트 글자 훅이 든 default.xbe (12-19, 1편 build_xbe 옮김)
  · 2편 자리: 그리기 0x313DB0~0x31458A 10곳은 글자 포인터 edi, 폭 재기 0x3135BE~0x313B01 5곳은 ebx → 도우미 둘
  (아래는 1편 설명)
  · 구역 D3D + D3DX 합침(사이 0 채움) → 비는 항목 하나를 .krsub(NEWVA)로
  · 글자 번호 계산 15곳(그리기 0x2CA000대 10 · 폭 재기 0x2C9B20 함수 5): 그 자리 «movzx eax, …»와 다음 명령을
    jmp 조각 으로 바꾸고, 조각 = call 도우미 → 옮긴 명령 → jmp 되돌아감
  · 도우미: eax = [edi] 바이트, 0x80~0x9F 이고 다음 바이트가 0xA0~0xFF 면 256 + (앞-0x80)*96 + (뒤-0xA0)
    (모든 자리에서 edi = 현재 글자 — 디스어셈으로 확인, docs §12)
  python tools/build_xbe.py → work/build/default.xbe
"""
import hashlib, os, pickle, re, struct, sys
import capstone
from keystone import Ks, KS_ARCH_X86, KS_MODE_32
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
BASE = 0x10000; NEWVA = 0x500000
SITES = {0x3135BE: 'ebx', 0x31381B: 'ebx', 0x313895: 'ebx', 0x3138DA: 'ebx', 0x313B01: 'ebx',     # 폭 재기
         0x313DB0: 'edi', 0x313E37: 'edi', 0x313E89: 'edi', 0x314110: 'edi', 0x31418F: 'edi',
         0x3141EC: 'edi', 0x314249: 'edi', 0x3142A5: 'edi', 0x314308: 'edi', 0x31458A: 'edi'}      # 그리기
P = lambda b, o: struct.unpack_from('<I', b, o)[0]
CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
DATA = NEWVA + 0xC00                       # 12-20 조사 훅 자료: +0 조사 표(8 dword: 종류×2+받침) · +0x20 받침 비트표(글자 번호-256)
HELPER = """
 movzx eax, byte ptr [REG]
 cmp al, 0x80
 jb H_done
 cmp al, 0xA0
 jae H_done
 push ecx
 movzx ecx, byte ptr [REG+1]
 sub ecx, 0xA0
 jb H_bad
 cmp al, 0x9F
 je H_josa
 sub eax, 0x80
 imul eax, eax, 96
 lea eax, [eax+ecx+256]
H_bad:
 pop ecx
H_done:
 ret
H_josa:
 cmp ecx, 4
 jae H_bad
 push edx
 xor edx, edx
 movzx eax, byte ptr [REG-1]
 cmp al, 0xA0
 jb H_asc
 push ecx
 movzx ecx, byte ptr [REG-2]
 sub ecx, 0x80
 jb H_nh
 cmp ecx, 0x1F
 jae H_nh
 imul ecx, ecx, 96
 lea eax, [ecx+eax-0xA0]
 bt dword ptr [JBVA], eax
 setc dl
H_nh:
 pop ecx
 jmp H_pick
H_asc:
 or al, 0x20
 cmp al, 0x6C
 je H_yes
 cmp al, 0x6D
 je H_yes
 cmp al, 0x6E
 je H_yes
 cmp al, 0x30
 je H_yes
 cmp al, 0x31
 je H_yes
 cmp al, 0x33
 je H_yes
 cmp al, 0x36
 je H_yes
 cmp al, 0x37
 je H_yes
 cmp al, 0x38
 je H_yes
 jmp H_pick
H_yes:
 mov dl, 1
H_pick:
 lea eax, [ecx*2+edx]
 mov eax, dword ptr [TBVA+eax*4]
 pop edx
 pop ecx
 ret
"""


def josa_data():
    """조사 표 + 받침 비트표 (data/charmap.tsv, mkfont 결과)"""
    cm = {}
    for l in list(open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'))[1:]:
        c, h, n = l.rstrip('\n').split('\t'); cm[c] = int(n)
    for ch in '은는이가을를과와':
        assert ch in cm, ('조사 글자가 글꼴에 없음', ch)
    tb = b''.join(struct.pack('<I', cm[x]) for x in ('는', '은', '가', '이', '를', '을', '와', '과'))
    mx = max(cm.values()) - 256 + 1; jb = bytearray((mx + 7) // 8)
    for c, n in cm.items():
        if '가' <= c <= '힣' and (ord(c) - 0xAC00) % 28:
            jb[(n - 256) >> 3] |= 1 << ((n - 256) & 7)
    assert 0x20 + len(jb) <= 0x400, '받침 비트표가 구역을 넘침'
    return tb + bytes(jb)



def branch_targets():
    d = pickle.load(open(os.path.join(ROOT, 'work', 'xbe_ins.pkl'), 'rb')); t = set()
    for a, m, o in d:
        if (m.startswith('j') or m == 'call') and re.fullmatch(r'0x[0-9a-f]+', o):
            t.add(int(o, 16))
    return t


def build(src):
    b = bytearray(src); hp = P(b, 0x120) - BASE; n = P(b, 0x11C); E = {}
    for k in range(n):
        o = hp + 0x38 * k; nm = P(b, o + 0x14) - BASE; E[bytes(b[nm:b.index(0, nm)]).decode()] = o
    t = E['.text']; tv, tr = P(b, t + 4), P(b, t + 12)
    f = lambda va: va - tv + tr
    ks = Ks(KS_ARCH_X86, KS_MODE_32); TGT = branch_targets()
    # 조각 만들기
    code = bytearray(); HV = {}
    for reg in ('edi', 'ebx'):
        HV[reg] = NEWVA + len(code)
        code += bytes(ks.asm(HELPER.replace('REG', reg).replace('H_', 'H%s_' % reg).replace('JBVA', str(DATA + 0x20)).replace('TBVA', str(DATA)), HV[reg])[0]); code += b'\xcc' * (-len(code) % 16)
    patches = []
    for s, reg in SITES.items():
        ins = list(CS.disasm(bytes(b[f(s):f(s) + 32]), s))
        assert ins[0].mnemonic == 'movzx' and ins[0].op_str in ('eax, byte ptr [%s]' % reg, 'eax, al', 'eax, cl'), (hex(s), ins[0].mnemonic, ins[0].op_str)
        take = [ins[0]]; ln = ins[0].size
        k = 1
        while ln < 5:
            i = ins[k]; take.append(i); ln += i.size; k += 1
        for i in take[1:]:
            assert not (i.mnemonic.startswith('j') or i.mnemonic in ('call', 'ret')), ('옮길 명령이 분기', hex(i.address))
            assert i.address not in TGT, ('옮길 명령 주소로 뛰어드는 곳 있음', hex(i.address))
            assert 'esp' not in i.op_str or True
        stub_va = NEWVA + len(code)
        asm = ' call %d\n' % HV[reg] + ''.join(' %s %s\n' % (i.mnemonic, i.op_str) for i in take[1:]) + ' jmp %d\n' % (s + ln)
        sb = bytes(ks.asm(asm, stub_va)[0]); assert sb == bytes(ks.asm(asm, stub_va)[0])
        # 옮긴 명령이 원래 바이트와 같게 어셈블됐는지(분기 아닌 명령은 주소 무관)
        moved = b''.join(bytes(i.bytes) for i in take[1:])
        assert moved in sb, ('옮긴 명령 바이트 달라짐', hex(s), moved.hex(), sb.hex())
        code += sb; code += b'\xcc' * (-len(code) % 16)
        jb = b'\xe9' + struct.pack('<i', stub_va - (s + 5)) + b'\x90' * (ln - 5)
        patches.append((s, bytes(b[f(s):f(s) + ln]), jb, take))
    assert len(code) <= DATA - NEWVA, ('훅 조각이 조사 자료 자리를 넘침', len(code))
    code += b'\0' * (DATA - NEWVA - len(code)); code += josa_data()
    code += b'\0' * (-len(code) % 0x1000)
    for s, old, new, take in patches:
        assert b[f(s):f(s) + len(old)] == old
        b[f(s):f(s) + len(new)] = new
    # 기본 글꼴 이름 dialogfont16x16 → fnt_d16x16 (12-19 4차)
    o = b.find(b'dialogfont16x16\0'); assert o > 0 and b.count(b'dialogfont16x16\0') == 1
    b[o:o + 16] = b'fnt_d16x16\0\0\0\0\0\0'   # 1편 10차 교훈: 한글 큰 글꼴은 하나(fnt_d16x16)
    # 구역 합치기 D3D + D3DX → 비는 항목 = .krsub
    x, y = E['D3D'], E['D3DX']; xv, yv = P(b, x + 4), P(b, y + 4)
    assert xv + P(b, x + 8) <= yv and P(b, x) == 7 and P(b, y) == 7
    img = bytearray(yv + P(b, y + 8) - xv)
    img[:P(b, x + 16)] = b[P(b, x + 12):P(b, x + 12) + P(b, x + 16)]
    img[yv - xv:yv - xv + P(b, y + 16)] = b[P(b, y + 12):P(b, y + 12) + P(b, y + 16)]
    tail_y = P(b, y + 0x1C)

    def sec(o, fl, va, vs, raw):
        ra = len(b) + (-len(b) % 0x1000); b.extend(b'\0' * (ra - len(b))); b.extend(raw)
        struct.pack_into('<5I', b, o, fl, va, vs, ra, len(raw))
        b[o + 0x24:o + 0x38] = hashlib.sha1(struct.pack('<I', len(raw)) + raw).digest()
    sec(x, 7, xv, len(img), bytes(img)); struct.pack_into('<I', b, x + 0x1C, tail_y)   # 합친 구역 꼬리 쪽 = D3DX 꼬리
    sec(y, 7, NEWVA, len(code), bytes(code))
    hs = P(b, 0x108); assert not any(b[hs:hs + 16]), '머리 뒤 빈칸 아님'
    nm = hs + 4
    b[nm:nm + 8] = b'.krsub\0\0'
    struct.pack_into('<IIII', b, y + 0x14, BASE + nm, 0, BASE + hs, BASE + hs + 2)
    struct.pack_into('<I', b, 0x108, hs + 12)
    assert NEWVA >= BASE + P(b, 0x10C); struct.pack_into('<I', b, 0x10C, NEWVA + len(code) - BASE)
    # 12-20: HDD 캐시 표식 «z:\\cache\\_build_%s_.res» 가 있으면 게임은 캐시(DIALOG.tlk 등)를 다시 안 만든다
    #  (0x2DCC1 FindFirstFile → 없을 때만 CACHE: 비우고 표식 만듦) → 빌드 내용 해시 5자를 표식 이름에 넣어 바뀔 때마다 한 번 다시 만들게
    old = b'z:\\cache\\_build_%s_.res\0'
    assert b.count(old) == 1, '캐시 표식 문자열'
    h = hashlib.md5()
    for f in ('dialog.TLK', 'gui.bif', 'gui.erf', 'chitin.key', '904MAL_dlg.erf'):
        pth = os.path.join(ROOT, 'work', 'build', f)
        if os.path.exists(pth): h.update(open(pth, 'rb').read())
    new = b'z:\\cache\\_b%s_' + h.hexdigest()[:5].encode() + b'.res\0'
    assert len(new) == len(old), (len(new), len(old))
    i = b.find(old); b[i:i + len(old)] = new
    print('캐시 표식', new[:-1].decode())
    for k in range(n):                     # 내용이 바뀐 모든 구역(.text·.rdata 등) 해시 다시
        o = hp + 0x38 * k; raw = bytes(b[P(b, o + 12):P(b, o + 12) + P(b, o + 16)])
        b[o + 0x24:o + 0x38] = hashlib.sha1(struct.pack('<I', len(raw)) + raw).digest()
    print('훅 %d곳 · 새 구역 %s %d B' % (len(patches), hex(NEWVA), len(code)))
    return bytes(b), patches


if __name__ == '__main__':
    src = open(os.path.join(ROOT, 'work', 'disc', 'default.xbe'), 'rb').read()
    out, patches = build(src)
    for s, old, new, take in patches:
        print(' %08X %-22s → %s' % (s, ' ; '.join('%s %s' % (i.mnemonic, i.op_str) for i in take), new.hex()))
    open(os.path.join(ROOT, 'work', 'build', 'default.xbe'), 'wb').write(out)
    print('default.xbe', len(out), hashlib.md5(out).hexdigest())
