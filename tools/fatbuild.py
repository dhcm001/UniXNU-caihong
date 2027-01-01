# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""Minimal FAT32 volume builder (LFN support) for CAIHONGESP payload (Windows/local fallback)."""
import struct
from pathlib import Path

BPS = 512


def lfn_checksum(short11):
    s = 0
    for b in short11:
        s = ((((s & 1) << 7) | ((s & 0xFE) >> 1)) + b) & 0xFF
    return s


def valid_short_upper(name):
    if name != name.upper():
        return False
    if name.count('.') > 1:
        return False
    base, _, ext = name.partition('.')
    if not base or len(base) > 8 or len(ext) > 3:
        return False
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$%'-_@~`!(){}^#&")
    return all(c in allowed for c in base + ext)


def short_alias(name, used):
    up = name.upper()
    base, _, ext = up.partition('.')
    clean = lambda s: ''.join(c for c in s if c.isalnum() or c in "$%'-_@~`!(){}^#&")
    base, ext = clean(base), clean(ext)
    if valid_short_upper(name):
        cand = (base.ljust(8)[:8] + ext.ljust(3)[:3]).encode('ascii')
        if cand not in used:
            used.add(cand)
            return cand, False
    stem = (base[:6] or 'FILE').ljust(6)
    for n in range(1, 1000):
        alias = (stem + '~' + str(n))[:8]
        cand = (alias.ljust(8) + ext[:3].ljust(3)).encode('ascii')
        if cand not in used:
            used.add(cand)
            return cand, True
    raise RuntimeError('no short alias')


def lfn_entries(name, short11):
    chars = list(name)
    count = (len(chars) + 12) // 13
    chk = lfn_checksum(short11)
    ents = []
    for i in range(count - 1, -1, -1):
        part = chars[i * 13:(i + 1) * 13]
        part = part + ['\x00'] + ['\uffff'] * (13 - len(part) - 1)
        e = bytearray(32)
        e[0] = (i + 1) | (0x40 if i == count - 1 else 0)
        e[1:11] = b''.join(struct.pack('<H', ord(c)) for c in part[0:5])
        e[11] = 0x0F
        e[12] = 0
        e[13] = chk
        e[14:26] = b''.join(struct.pack('<H', ord(c)) for c in part[5:11])
        e[26:28] = b'\0\0'
        e[28:32] = b''.join(struct.pack('<H', ord(c)) for c in part[11:13])
        ents.append(bytes(e))
    return ents


def dir_slot(short11, attr, cluster, size):
    e = bytearray(32)
    s = short11 if isinstance(short11, bytes) else short11.encode('ascii')
    e[0:11] = s[:11].ljust(11, b' ')
    e[11] = attr
    e[12] = 0
    e[13] = 0
    struct.pack_into('<HHHH', e, 14, 0, 0x21, 0x21, 0x21)
    struct.pack_into('<H', e, 20, (cluster >> 16) & 0xFFFF)
    struct.pack_into('<HH', e, 22, 0, 0x21)
    struct.pack_into('<H', e, 26, cluster & 0xFFFF)
    struct.pack_into('<I', e, 28, size)
    return bytes(e)


class Fat32:
    def __init__(self, size_mib, label, volid=0x53484E47):
        self.total_sectors = size_mib * 2048
        self.spc = 4
        self.rsv = 32
        self.nf = 2
        fatsz = 1
        while True:
            clusters = (self.total_sectors - self.rsv - self.nf * fatsz) // self.spc
            if fatsz * 128 >= clusters + 2:
                break
            fatsz += 1
        self.fatsz = fatsz
        self.data_lba = self.rsv + self.nf * fatsz
        self.clusters = (self.total_sectors - self.data_lba) // self.spc
        self.size_bytes = self.total_sectors * BPS
        self.label = label
        self.volid = volid
        self.fat = bytearray(fatsz * BPS)
        for i, v in enumerate((0x0FFFFFF8, 0x0FFFFFFF, 0x0FFFFFFF)):
            struct.pack_into('<I', self.fat, i * 4, v)
        self.next_cluster = 3
        self.img = bytearray(self.size_bytes)

    def alloc(self, n):
        if n <= 0:
            return 0
        start = self.next_cluster
        if start + n - 1 > self.clusters + 1:
            raise RuntimeError(f'FAT full: want {n} clusters at {start}, max {self.clusters+1}')
        for i in range(n):
            c = start + i
            struct.pack_into('<I', self.fat, c * 4, 0x0FFFFFFF if i == n - 1 else c + 1)
        self.next_cluster += n
        return start

    def write_chain(self, start, data):
        per = self.spc * BPS
        n = (len(data) + per - 1) // per
        for i in range(n):
            off = (self.data_lba + (start - 2 + i) * self.spc) * BPS
            chunk = data[i * per:(i + 1) * per]
            self.img[off:off + len(chunk)] = chunk

    def write_final(self, path):
        bs = bytearray(BPS)
        bs[0:3] = b'\xeb\x58\x90'
        bs[3:11] = b'MTOO4050'
        struct.pack_into('<H', bs, 11, BPS)
        bs[13] = self.spc
        struct.pack_into('<H', bs, 14, self.rsv)
        bs[16] = self.nf
        struct.pack_into('<H', bs, 17, 0)
        struct.pack_into('<H', bs, 19, 0)
        bs[21] = 0xF8
        struct.pack_into('<H', bs, 22, 0)
        struct.pack_into('<H', bs, 24, 63)
        struct.pack_into('<H', bs, 26, 255)
        struct.pack_into('<I', bs, 28, 0)
        struct.pack_into('<I', bs, 32, self.total_sectors)
        struct.pack_into('<I', bs, 36, self.fatsz)
        struct.pack_into('<H', bs, 40, 0)
        struct.pack_into('<H', bs, 42, 0)
        struct.pack_into('<I', bs, 44, 2)
        struct.pack_into('<H', bs, 48, 1)
        struct.pack_into('<H', bs, 50, 6)
        bs[64] = 0x80
        bs[66] = 0x29
        struct.pack_into('<I', bs, 67, self.volid)
        bs[71:82] = self.label.encode('ascii')[:11].ljust(11, b' ')
        bs[82:90] = b'FAT32   '
        bs[510:512] = b'\x55\xaa'
        fsi = bytearray(BPS)
        struct.pack_into('<I', fsi, 0, 0x41615252)
        struct.pack_into('<I', fsi, 484, 0x61417272)
        struct.pack_into('<I', fsi, 488, max(0, self.clusters - (self.next_cluster - 3)))
        struct.pack_into('<I', fsi, 492, self.next_cluster)
        struct.pack_into('<I', fsi, 508, 0xAA550000)
        self.img[0:BPS] = bs
        self.img[BPS:BPS * 2] = fsi
        self.img[6 * BPS:7 * BPS] = bs
        self.img[7 * BPS:8 * BPS] = fsi
        for i in range(self.nf):
            off = (self.rsv + i * self.fatsz) * BPS
            self.img[off:off + len(self.fat)] = self.fat
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(self.img)


def build_fat(stage, outpath, label, size_mib):
    fs = Fat32(size_mib, label)
    per_dir = fs.spc * BPS

    def alloc_file(data):
        n = (len(data) + per_dir - 1) // per_dir
        if n == 0:
            return 0
        c = fs.alloc(n)
        fs.write_chain(c, data)
        return c

    def build_dir(path, self_cluster_placeholder=None):
        used = set()
        entries = bytearray()
        items = sorted(path.iterdir(), key=lambda p: (0 if p.is_dir() else 1, p.name))
        # reserve first cluster before filling so dot entries can carry real cluster
        # do two-pass: estimate entries count to allocate clusters, but need child clusters first.
        # Build child entries first into bytearray; then allocate own clusters; patch dot cluster later.
        body = bytearray()
        for p in items:
            short11, need_long = short_alias(p.name, used)
            if p.is_dir():
                sc = build_dir(p)
                if need_long:
                    body += b''.join(lfn_entries(p.name, short11))
                body += dir_slot(short11, 0x10, sc, 0)
            else:
                data = p.read_bytes()
                sc = alloc_file(data)
                # always add LFN for files (preserve exact name/case, supports long ext)
                body += b''.join(lfn_entries(p.name, short11))
                body += dir_slot(short11, 0x20, sc, len(data))
        # dot entries placeholder
        dot_placeholder = b'\0' * 64
        total = len(dot_placeholder) + len(body)
        nclusters = (total + per_dir - 1) // per_dir
        own = fs.alloc(nclusters)
        dot = dir_slot(b'.', 0x10, own, 0) + dir_slot(b'..', 0x10, 0, 0)
        content = dot + body
        # pad to cluster boundary
        content += bytes(nclusters * per_dir - len(content))
        fs.write_chain(own, content)
        return own

    # root entries
    root = bytearray()
    root += dir_slot(b'CAIHONGESP', 0x08, 0, 0)
    used = set()
    efi_short, _ = short_alias('EFI', used)
    efi_cluster = build_dir(Path(stage) / 'EFI')
    root += dir_slot(efi_short, 0x10, efi_cluster, 0)
    root += bytes(per_dir - len(root))
    fs.write_chain(2, bytes(root))
    fs.write_final(outpath)
    print('FAT32 wrote', outpath, fs.size_bytes, 'clusters', fs.clusters, 'used until', fs.next_cluster - 1)
