# -*- coding: utf-8 -*-
r"""xemu 스냅샷(qcow2 내부 스냅샷) 목록·램 덤프 (2026-12-15) — 이미지는 읽기만
  python tools/xemu_snap.py list [qcow2]
  python tools/xemu_snap.py dump <스냅샷 이름|id> <출력.bin> [qcow2]   → vmstate 를 풀어 엑스박스 램(64MB) 평면 덤프
  qcow2 머리: +60 u32 스냅샷 수 · +64 u64 표 위치(BE). 항목 = l1 위치 u64 · l1 크기 u32 · id 길이 u16 · 이름 길이 u16 · date u32×2 · vm_clock u64
  · vm_state_size u32 · extra 크기 u32 · extra(+0 u64 vmstate 크기 · +8 u64 디스크 크기) · id · 이름 → 8 맞춤"""
import os, sys, struct
HDD = r'D:\hospi\XEMU\XEMU FILES\Pre-built Xbox HDD image\xbox_hdd.qcow2'


def header(f):
    f.seek(0); h = f.read(104)
    assert h[:4] == b'QFI\xfb', h[:4]
    ver, = struct.unpack_from('>I', h, 4)
    cb, = struct.unpack_from('>I', h, 20); size, = struct.unpack_from('>Q', h, 24)
    l1n, = struct.unpack_from('>I', h, 36); l1o, = struct.unpack_from('>Q', h, 40)
    nsn, = struct.unpack_from('>I', h, 60); sno, = struct.unpack_from('>Q', h, 64)
    return dict(ver=ver, cb=cb, size=size, l1n=l1n, l1o=l1o, nsn=nsn, sno=sno)


def snaps(f, H):
    f.seek(H['sno']); out = []
    for _ in range(H['nsn']):
        p = f.tell(); b = f.read(40)
        l1o, l1n, idl, nml, ds, dns, clk, vms, exs = struct.unpack('>QIHHIIQII', b)
        ex = f.read(exs); vms64 = struct.unpack_from('>Q', ex, 0)[0] if exs >= 8 else vms
        disk = struct.unpack_from('>Q', ex, 8)[0] if exs >= 16 else H['size']
        sid = f.read(idl).decode(); nm = f.read(nml).decode('utf-8', 'replace')
        q = f.tell(); f.seek(q + ((-(q - H['sno'])) % 8))
        out.append(dict(id=sid, name=nm, date=ds, l1o=l1o, l1n=l1n, vms=vms64, disk=disk))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd = sys.argv[1]; hdd = sys.argv[-1] if sys.argv[-1].endswith('.qcow2') else HDD
    with open(hdd, 'rb') as f:
        H = header(f); S = snaps(f, H)
        import time
        if cmd == 'list':
            print('qcow2 v%d · 클러스터 %d · 디스크 %d · 스냅샷 %d' % (H['ver'], H['cb'], H['size'], H['nsn']))
            for s in S: print('  id=%s  %-40s  %s  vmstate %.1f MB' % (s['id'], s['name'], time.strftime('%Y-%m-%d %H:%M', time.localtime(s['date'])), s['vms'] / 1e6))


class VDisk:
    """스냅샷 L1 기준으로 가상 주소 읽기(압축 클러스터 포함)"""
    def __init__(self, f, H, s):
        self.f, self.cb = f, H['cb']; self.cs = 1 << H['cb']
        f.seek(s['l1o']); self.l1 = struct.unpack('>%dQ' % s['l1n'], f.read(8 * s['l1n']))
        self.l2c = {}

    def cluster(self, vc):
        l2e = self.cs // 8; i1, i2 = divmod(vc, l2e)
        if i1 >= len(self.l1): return None
        o = self.l1[i1] & 0x00FFFFFFFFFFFE00
        if not o: return None
        if o not in self.l2c:
            self.f.seek(o); self.l2c = {o: struct.unpack('>%dQ' % l2e, self.f.read(self.cs))}
        e = self.l2c[o][i2]
        if e & (1 << 62):                                  # 압축
            import zlib
            x = 62 - (self.cb - 8); off = e & ((1 << x) - 1); ns = ((e >> x) & ((1 << (self.cb - 8)) - 1)) + 1
            self.f.seek(off); raw = self.f.read(ns * 512)
            return zlib.decompressobj(-12).decompress(raw)[:self.cs]
        h = e & 0x00FFFFFFFFFFFE00
        if not h: return None if not (e & 1) else bytes(self.cs)
        self.f.seek(h); return self.f.read(self.cs)

    def read(self, off, n):
        out = bytearray()
        while n > 0:
            vc, co = divmod(off, self.cs); k = min(n, self.cs - co)
            c = self.cluster(vc); out += (c[co:co + k] if c else bytes(k)); off += k; n -= k
        return bytes(out)


def vmstate(hdd, key):
    f = open(hdd, 'rb'); H = header(f); S = snaps(f, H)
    s = next(x for x in S if key in (x['id'], x['name']))
    return VDisk(f, H, s).read(s['disk'], s['vms'])


def ram(vm):
    """QEMU 저장 스트림에서 RAM 블록들 → {이름: bytearray}"""
    if vm[:4] == b'xemu': vm = vm[vm.find(b'QEVM'):]            # xemu 머리(디스크 경로·제목·PNG 썸네일) 건너뜀
    assert vm[:4] == b'QEVM', vm[:8]
    p = 8; blocks = {}; cur = None; secs = {}
    def u8():
        nonlocal p; v = vm[p]; p += 1; return v
    def u32():
        nonlocal p; v = struct.unpack_from('>I', vm, p)[0]; p += 4; return v
    def u64():
        nonlocal p; v = struct.unpack_from('>Q', vm, p)[0]; p += 8; return v
    def s8():
        nonlocal p; n = vm[p]; v = vm[p + 1:p + 1 + n]; p += 1 + n; return v
    if vm[p] == 0x07:                                      # 설정 섹션
        p += 1; n = u32(); p += n
    while p < len(vm):
        t = u8()
        if t in (1, 4):
            sid = u32(); name = s8(); inst = u32(); ver = u32(); secs[sid] = name
            if name != b'ram':
                return blocks                                # 장치 섹션(FULL) 시작 = 램 끝 뒤 — 여기서 멈춤
        elif t in (2, 3):
            sid = u32(); name = secs.get(sid)
            if name != b'ram': return blocks
        elif t == 0x7e:
            u32(); continue
        elif t == 0x08:                                     # QEMU_VM_COMMAND: u16 명령 · u16 길이 · 자료
            p += 2; n = struct.unpack_from('>H', vm, p)[0]; p += 2 + n; continue
        elif t == 0: break
        else: raise ValueError('섹션 %02x @%x' % (t, p - 1))
        # 램 자료
        while True:
            a = u64(); fl = a & 0xFFF; addr = a & ~0xFFF
            if fl & 0x04:                                   # MEM_SIZE: 블록 목록
                tot = addr; got = 0
                while got < tot:
                    nm = s8(); ln = u64(); blocks[nm] = bytearray(ln); got += ln
                    # 이후 필드(페이지 크기·주소)는 설정에 따라 — xemu 는 없음으로 가정
                continue
            if fl & 0x10: break                             # EOS
            if not (fl & 0x20): cur = s8()
            if fl & 0x02:
                v = u8()
                if v: blocks[cur][addr:addr + 4096] = bytes([v]) * 4096
            elif fl & 0x08:
                blocks[cur][addr:addr + 4096] = vm[p:p + 4096]; p += 4096
            else: raise ValueError('램 플래그 %x @%x' % (fl, p))
        if vm[p] == 0x7e: p += 5
    return blocks


if __name__ == '__main__' and sys.argv[1] == 'dump':
    vm = vmstate(hdd if False else (sys.argv[4] if len(sys.argv) > 4 else HDD), sys.argv[2])
    B = ram(vm)
    for k, v in B.items(): print(k, len(v))
    big = (b'xbox.ram', B[b'xbox.ram']) if b'xbox.ram' in B else max(B.items(), key=lambda kv: len(kv[1]))
    open(sys.argv[3], 'wb').write(big[1]); print('→', sys.argv[3], big[0], len(big[1]))
