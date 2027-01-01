# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""Build full-envelope VerifiedRoot policy bundle from the local userdata image.

Header-only policies in kernel.macho.vroot need hash-table objects inside the
userdata image ("<window>.vroot"), which the flashed v1 manifest lacks. Instead
we append each window's SHA-256-per-4K-block table (computed here from the same
userdata image) to its signed 544-byte header+signature, producing full
envelopes: vr_open() then authenticates the table against the signed digest
and NativeUfs no longer needs the manifest objects.

Environment:
  CAIHONG_FW    directory with author-ramdisk-fat.img (default: script dir)
  CAIHONG_SIMG  path to userdata-root-22G100-unixnu100g.simg
                (default: ../userdata/userdata-root-22G100-unixnu100g.simg)
"""
import os, struct, hashlib, time
from pathlib import Path
from pyfatfs.PyFatFS import PyFatFS

FW = Path(os.environ.get("CAIHONG_FW", Path(__file__).resolve().parent))
SIMG = Path(os.environ.get("CAIHONG_SIMG", FW.parent / 'userdata' / 'userdata-root-22G100-unixnu100g.simg'))
BLK = 4096

def sparse_chunks(path):
    with open(path, 'rb') as f:
        hdr = f.read(28)
        magic, maj, minr, fhs, chs, blk, total_blks, total_chunks, chksum = struct.unpack('<IHHHHIIII', hdr)
        assert magic == 0xed26ff3a and blk == BLK
        f.seek(fhs)
        lba = 0
        while lba < total_blks:
            ch = f.read(chs)
            ctype, csize, ctot = struct.unpack_from('<III', ch, 0)
            data_off = f.tell()
            yield lba, ctype, csize, data_off, ctot
            lba += csize
            f.seek(data_off + (ctot - chs))

def read_range(path, start, end):
    """Generator of bytes covering [start,end) sequentially."""
    with open(path, 'rb') as f:
        for lba, ctype, csize, data_off, ctot in sparse_chunks(path):
            seg_start = lba * BLK
            seg_end = (lba + csize) * BLK
            if seg_end <= start or seg_start >= end:
                continue
            s = max(start, seg_start); e = min(end, seg_end)
            if ctype == 0xCAC1:
                f.seek(data_off + (s - seg_start))
                pos = s
                while pos < e:
                    take = min(e - pos, 8 << 20)
                    buf = f.read(take)
                    yield buf
                    pos += take
            elif ctype == 0xCAC2:
                f.seek(data_off); pat = f.read(4)
                n = e - s
                while n > 0:
                    take = min(n, 8 << 20)
                    yield pat * (take // 4)
                    n -= take
            elif ctype == 0xCAC3:
                n = e - s
                while n > 0:
                    take = min(n, 8 << 20)
                    yield b'\0' * take
                    n -= take

def table_for(start, size):
    blocks = size // BLK
    assert blocks * BLK == size
    out = bytearray()
    buf = bytearray()
    pos = 0
    nxt = 250000
    t0 = time.time()
    for chunk in read_range(SIMG, start, start + size):
        buf += chunk
        n = (len(buf) // BLK) * BLK
        if n:
            data = bytes(buf[:n])
            for off in range(0, n, BLK):
                out += hashlib.sha256(data[off:off + BLK]).digest()
            del buf[:n]
            pos += n // BLK
            if pos >= nxt:
                print('  block', pos, '/', blocks, round(time.time() - t0, 1), 's', flush=True)
                nxt += 250000
    assert not buf and pos == blocks, (len(buf), pos, blocks)
    return bytes(out)

def main():
    fs = PyFatFS(str(FW / 'author-ramdisk-fat.img'), read_only=True)
    b = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.vroot')
    fs.close()
    count = struct.unpack_from('<Q', b, 16)[0]
    entries = [struct.unpack_from('<QQ', b, 32 + i * 16) for i in range(count)]
    print('bundle', len(b), 'count', count, entries)
    m = b''.join(read_range(SIMG, 0, 4096))
    print('manifest magic', m[:8])
    n = struct.unpack_from('<I', m, 12)[0]
    wins = {}
    for i in range(n):
        e = m[24 + 128 * i: 24 + 128 * (i + 1)]
        name = e[:32].split(b'\0')[0].decode()
        off, size = struct.unpack_from('<QQ', e, 32)
        wins[name] = (off, size)
    print(wins)

    envelopes = []
    for i, (o, s) in enumerate(entries):
        hdr = b[o:o + s]
        imgbytes, blocks = struct.unpack_from('<QQ', hdr, 24)
        name = None
        for k, (woff, wsize) in wins.items():
            if wsize == imgbytes:
                name = k; woff_ = woff
        assert name, 'no window matches policy'
        print('policy', i, 'window', name, 'off', hex(woff_), 'size', hex(imgbytes), 'blocks', blocks, flush=True)
        t0 = time.time()
        table = table_for(woff_, imgbytes)
        print(' table bytes', len(table), 'expected', blocks * 32, 'in', round(time.time() - t0, 1), 's', flush=True)
        assert len(table) == blocks * 32
        digest = hashlib.sha256(table).digest()
        print(' table digest', digest.hex()[:16], 'signed', hdr[88:120].hex()[:16], 'MATCH' if digest == hdr[88:120] else 'MISMATCH', flush=True)
        assert digest == hdr[88:120], 'table digest mismatch'
        envelopes.append(hdr + table)
        print(' envelope', len(envelopes[-1]), flush=True)

    count = len(envelopes)
    total = 32 + count * 16 + sum(len(e) for e in envelopes)
    out = bytearray()
    out += b'VROOTB01'
    out += struct.pack('<QQQ', 1, count, total)
    cur = 32 + count * 16
    for e in envelopes:
        out += struct.pack('<QQ', cur, len(e))
        cur += len(e)
    for e in envelopes:
        out += e
    assert len(out) == total
    open(FW / 'kernel.macho.vroot.full', 'wb').write(out)
    print('wrote kernel.macho.vroot.full', len(out), hashlib.sha256(out).hexdigest()[:16])

if __name__ == '__main__':
    main()
