# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""Put ufswake.efi into the author's DXE firmware volume as a new FV file.

EDK2's Defer3rdPartyImageLoad (SecurityStubDxe) defers any image loaded from
outside an FV before EndOfDxe: that is why a FAT [[driver]] never starts
("[Security] 3rd party image[0] can be loaded after EndOfDxe"). A file inside
the firmware volume is "from FV" -> ALWAYS_EXECUTE, so UniXNU's [[driver]]
entry with path "fv:<GUID>" can LoadImage/StartImage it.

Environment:
  CAIHONG_FW    directory with ufswake.efi + author-kernel.bin (default: script dir)
  CAIHONG_REPO  UniXNU repo root (needs upstream/UniXNU/scripts/unixnu)
"""
import os, sys, zlib, gzip, lzma, struct, uuid, hashlib
from pathlib import Path

FW = Path(os.environ.get("CAIHONG_FW", Path(__file__).resolve().parent))
REPO = Path(os.environ.get("CAIHONG_REPO", r"C:/sponge-caihong-clean"))
sys.path.insert(0, str(REPO / "upstream" / "UniXNU" / "scripts"))
from unixnu import boot_template as B  # noqa: E402

GUID = 'c41b0f6e-7d2a-4c5b-9f31-8a6e2d4c1b77'
GROW = 0x2000

def make_ffs(guid_str, pe):
    guid = uuid.UUID(guid_str).bytes_le
    sec = bytearray(b'\0\0\0\x10' + pe)
    B.put24(sec, 0, len(sec))
    item = bytearray(24)
    item[0:16] = guid
    item[17] = 0xAA   # FFS_FIXED_CHECKSUM (no data checksum, FFS_ATTRIB_CHECKSUM clear)
    item[18] = 0x09   # EFI_FV_FILETYPE_APPLICATION
    item[19] = 0x00   # attributes
    item[23] = 0xF8   # EFI_FILE_DATA_VALID (erase-polarity encoded)
    item.extend(sec)
    while len(item) % 4:
        item.append(0)
    B.put24(item, 20, len(item))
    B.file_checksum(item)
    assert (sum(item[:24]) - item[23] - item[17]) & 0xFF == 0
    assert item[17] == 0xAA and (~item[23] & 0xFF) & 0x80 == 0
    return bytes(item)

def add_module(fd, guid_str, pe):
    file_at, outer, section_at, section, expanded = B.compressed_volume(fd)
    header, length, files = B.fv_files(expanded, 8)
    assert all(g != guid_str for _, g, _ in files), 'guid already present'
    assert section_at == 24
    new_length = length + GROW
    assert new_length % 4096 == 0
    our = make_ffs(guid_str, pe)
    rebuilt = bytearray(expanded[:8 + header])
    for at, g, f in files:
        rebuilt.extend(b'\xff' * (B.align(len(rebuilt), 8) - len(rebuilt)))
        assert len(rebuilt) == at
        rebuilt.extend(f)
    rebuilt.extend(b'\xff' * (B.align(len(rebuilt), 8) - len(rebuilt)))
    rebuilt.extend(our)
    fv_end = 8 + new_length
    assert len(rebuilt) <= fv_end, (len(rebuilt), fv_end)
    rebuilt.extend(b'\xff' * (fv_end - len(rebuilt)))
    struct.pack_into('<Q', rebuilt, 40, new_length)
    struct.pack_into('<I', rebuilt, 64, new_length // 4096)
    B.put24(rebuilt, 4, new_length + 4)
    struct.pack_into('<H', rebuilt, 58, 0)
    struct.pack_into('<H', rebuilt, 58, (-sum(struct.unpack_from(f'<{header // 2}H', rebuilt, 8))) & 65535)
    _, _, files2 = B.fv_files(rebuilt, 8)
    assert len(files2) == len(files) + 1
    for (g1, f1), (g2, f2) in zip([(g, f) for _, g, f in files], [(g, f) for _, g, f in files2]):
        assert g1 == g2 and f1 == f2
    assert files2[-1][1] == guid_str
    packed = bytearray(lzma.compress(bytes(rebuilt), format=lzma.FORMAT_ALONE,
                                     filters=[{'id': lzma.FILTER_LZMA1, 'dict_size': 1 << 24, 'lc': 3, 'lp': 0, 'pb': 2}]))
    packed[5:13] = len(rebuilt).to_bytes(8, 'little')
    updated = bytearray(section[:24]) + packed
    B.put24(updated, 0, len(updated))
    newfile = bytearray(outer[:24]) + updated
    B.put24(newfile, 20, len(newfile))
    B.file_checksum(newfile)
    assert file_at + len(newfile) <= len(fd), 'does not fit in root FV'
    result = bytes(fd[:file_at] + bytes(newfile) + b'\xff' * (len(fd) - file_at - len(newfile)))
    assert B.loader_pe(result, guid_str) == pe
    ex2 = B.compressed_volume(result)[4]
    assert ex2 == bytes(rebuilt)
    print('added module', guid_str, 'ffs size', len(our), 'fv', hex(length), '->', hex(new_length),
          'outer', len(outer), '->', len(newfile))
    return result

def main():
    pe = open(FW / 'ufswake.efi', 'rb').read()
    raw = zlib.decompressobj(31).decompress(open(FW / 'author-kernel.bin', 'rb').read())
    shim, fd = raw[:0xc0], raw[0xc0:]
    newfd = add_module(fd, GUID, pe)
    stream = gzip.compress(shim + newfd, compresslevel=9, mtime=0)
    stream = stream[:9] + bytes([255]) + stream[10:]
    open(FW / 'ufswake-kernel.bin', 'wb').write(stream)
    print('kernel', len(stream), hashlib.sha256(stream).hexdigest()[:16], 'fd', len(newfd))

if __name__ == '__main__':
    main()
