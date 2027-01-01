# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""Variant of pack_vroot_full.py that adds data-reset=1 to the boot args.
Produces payload-resetdata.img + ufswake-ramdisk-reset.bin. Boot it once to
discard a damaged Data overlay (SHNGDATA) and start the Data window over.

Environment:
  CAIHONG_FW    directory with author-ramdisk-fat.img, ufswake.efi,
                kernel.macho.vroot.full (default: script dir)
  CAIHONG_REPO  UniXNU repo root (needs upstream/UniXNU/scripts/unixnu)
  PATH must contain TianoCompress (ramdisk.encode).
"""
import hashlib
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = Path(os.environ.get("CAIHONG_FW", HERE))
REPO = Path(os.environ.get("CAIHONG_REPO", r"C:/sponge-caihong-clean"))
STAGE = FW / "vroot-stage"
SRC_FAT = FW / "author-ramdisk-fat.img"
OUT_FAT = FW / "payload-resetdata.img"
OUT_RD = FW / "ufswake-ramdisk-reset.bin"
FAT_MIB = 224
DRIVER_TOML = '[[driver]]\npath = "fv:c41b0f6e-7d2a-4c5b-9f31-8a6e2d4c1b77"\nconnect = false\n'

sys.path.insert(0, str(HERE))
import fatbuild  # noqa: E402
from pyfatfs.PyFatFS import PyFatFS  # noqa: E402
sys.path.insert(0, str(REPO / "upstream" / "UniXNU" / "scripts"))
from unixnu import ramdisk  # noqa: E402


def extract(fs, path, outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    for name in fs.listdir(path):
        p = path.rstrip("/") + "/" + name
        if fs.isdir(p):
            extract(fs, p, outdir / name)
        else:
            (outdir / name).write_bytes(fs.readbytes(p))


def main():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    fs = PyFatFS(str(SRC_FAT), read_only=True)
    extract(fs, "/", STAGE)
    fs.close()

    shutil.copyfile(FW / "ufswake.efi", STAGE / "EFI/UniXNU/Payloads/ufswake.efi")
    shutil.copyfile(FW / "kernel.macho.vroot.full", STAGE / "EFI/UniXNU/Payloads/kernel.macho.vroot")

    toml_path = STAGE / "EFI/UniXNU/unixnu.toml"
    toml = toml_path.read_text(encoding="ascii")
    toml = toml.replace("timeout = 3\n", "timeout = 5\n", 1)
    toml = toml.replace('args = "debug=0x14e', 'args = "native-ufs-diagnostics=1 debug=0x14e', 1)
    toml = toml.replace('args = "native-ufs-diagnostics=1 debug=0x14e', 'args = "data-reset=1 native-ufs-diagnostics=1 debug=0x14e', 1)
    if DRIVER_TOML.strip() not in toml:
        marker = "[[entry]]"
        toml = toml.replace(marker, DRIVER_TOML + marker, 1)
    toml_path.write_text(toml, encoding="ascii", newline="\n")

    fatbuild.build_fat(STAGE, OUT_FAT, "CAIHONGESP", FAT_MIB)

    fs = PyFatFS(str(OUT_FAT), read_only=True)
    total = 0
    for f in sorted(STAGE.rglob("*")):
        if f.is_file():
            rel = "/" + f.relative_to(STAGE).as_posix()
            got = fs.readbytes(rel)
            exp = f.read_bytes()
            assert hashlib.sha256(got).hexdigest() == hashlib.sha256(exp).hexdigest(), rel
            total += len(exp)
    fs.close()
    print("verified", total, "bytes; stage files across", FAT_MIB, "MiB volume")

    ramdisk.encode(OUT_FAT, OUT_RD)
    print("ramdisk", OUT_RD.name, OUT_RD.stat().st_size, hashlib.sha256(OUT_RD.read_bytes()).hexdigest()[:16])


if __name__ == "__main__":
    main()
