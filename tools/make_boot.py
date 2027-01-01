# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""Pack a boot.img (header_version=2) from ufswake-kernel.bin + ramdisk + live DTB.

Usage:
  python make_boot.py                 # boot-ufswake-vroot-v2.img
  python make_boot.py --reset         # boot-resetdata-v2.img
  python make_boot.py --out custom.img --ramdisk my-ramdisk.bin --dtb my.dtb --kernel my-kernel.bin

Environment:
  CAIHONG_FW    directory holding kernel/ramdisk/dtb (default: script dir)
  CAIHONG_REPO  UniXNU repo root (for board/uefi/Resources/Scripts/mkbootimg.py)
"""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = Path(os.environ.get("CAIHONG_FW", HERE))
REPO = Path(os.environ.get("CAIHONG_REPO", r"C:/sponge-caihong-clean"))
MKBOOTIMG = REPO / "board" / "uefi" / "Resources" / "Scripts" / "mkbootimg.py"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", default="ufswake-kernel.bin")
    ap.add_argument("--ramdisk", default=None)
    ap.add_argument("--dtb", default="live-recovery-fdt.dtb")
    ap.add_argument("--out", default=None)
    ap.add_argument("--reset", action="store_true")
    a = ap.parse_args()
    ramdisk = a.ramdisk or ("ufswake-ramdisk-reset.bin" if a.reset else "ufswake-ramdisk.bin")
    out = a.out or ("boot-resetdata-v2.img" if a.reset else "boot-ufswake-vroot-v2.img")
    cmd = [sys.executable, str(MKBOOTIMG),
           "--kernel", str(FW / a.kernel), "--ramdisk", str(FW / ramdisk),
           "--dtb", str(FW / a.dtb), "-o", str(FW / out),
           "--base", "0", "--kernel_offset", "0x8000", "--ramdisk_offset", "0x1000000",
           "--tags_offset", "0x1e00000", "--pagesize", "4096", "--header_version", "2",
           "--os_version", "16.0.0", "--os_patch_level", "2026-07"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:]); print(r.stderr[-2000:]); raise SystemExit(1)
    p = FW / out
    print("%s: %d bytes  sha256=%s" % (out, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()))


if __name__ == "__main__":
    main()
