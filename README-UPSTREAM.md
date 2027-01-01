# UniXNU caihong (OPD2404 / OnePlus Pad Pro)

[中文](README.zh-CN.md)

Device board repository for **OnePlus Pad Pro (`OPD2404` / `caihong`, Qualcomm SM8650 / Adreno 750 / WCN7850)** running native **`arm64e` iPadOS 18.6.2 (`22G100`, `iPad16,5` / `J720AP`)** on top of [UniXNU](https://github.com/UniXNU/UniXNU) and modeled after [UniXNU-sheng](https://github.com/UniXNU/UniXNU-sheng).

> **Clean Open-Source Repository**: No personal serial numbers, ECID/UDID, real Wi-Fi/Bluetooth MACs, personal device dumps, Apple IPSWs, or Qualcomm/OnePlus proprietary firmware binaries are included. See [docs/PRIVACY_AND_BUILD_AUDIT.md](docs/PRIVACY_AND_BUILD_AUDIT.md).

## Hardware & Feature Status (iPadOS 18.6.2 / `22G100`)

| Feature | Status | Details |
| :--- | :--- | :--- |
| CPU | ✅ Working | SM8650 8-core `arm64e` (native 16 KiB), Edge scheduler, DVFS, thermal caps (94 °C) |
| GPU | ✅ Working | Adreno 750 (`NativeMetal` + prebuilt open-source MIT `arm64e` Mesa), DCVS, GMEM clear |
| Internal Display | ✅ Working | 3000×2120 120 Hz, `display-rotation=270`, DPU 10.0 scanout, 250 Hz KTZ8866 backlight smoothstep |
| Video Decode | ✅ Working | `QcomIris` (SM8650 VPU33) + VideoToolbox |
| Storage | ✅ Working | Native UFS 4.0 root, persistent 64 GiB APFS Data (`data-persist=2`) |
| Touch & Input | ✅ Working | Novatek NT36532 SPI touch, buttons, Pogo keyboard cover |
| Auto-Rotation & Sensors | ✅ Working | ADSP QMI/SEE `icm4x607` 6-axis IMU, Report 5 + `0xff15/2` timestamp, J522 CoreMotion `hw_type=199`, portrait blur fix |
| USB-C | ✅ Working | DWC3 Device (`usbmuxd` / `idevicesyslog`) + xHCI Host |
| Wi-Fi & AirDrop | ✅ Working | WCN7850 (`Ath12kWifi`), software AWDL + HW datapath |
| Bluetooth | ✅ Working | WCN7850 UART H4 (`QcaBluetooth` iOS 18 port) |
| Audio & Microphone | ✅ Working | 6-speaker + dual-mic WCD939x SoundWire TX, `ShengAudio.driver` HAL (AID 2022, independent capture clock, `kMicSource` + `scci` 4B fix) |
| Wallpaper / PosterBoard | ✅ Working | VFS >255B cache path compaction, Class D xattr emulation, 1-worker Jetsam guard, persistent MSL cache, landscape preview pairing |
| AppSync (Sideload) | ✅ Working | `UniXNUAppSync` 22G100 (`Signing.m` + `ldid` Seatbelt fixes) |
| Battery & Telemetry | ✅ Working | Dual-gauge battery reporting, charging power telemetry |
| Camera | ⛔ Not Wired | Stock camera driver is compile-checked only, not connected to `cameracaptured` |

---

## 1. Host Prerequisites (macOS)

Recommended host: **Apple Silicon Mac** with Xcode + iOS Platform SDK installed.

```bash
xcode-select --install
sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
brew install llvm mtools dtc android-platform-tools libimobiledevice

curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
rustup toolchain install nightly
rustup component add rust-src --toolchain nightly

./env-check.sh
```

---

## 2. Device-Side & Proprietary Input Preparation

Prepare the following files from **your own** OPD2404 tablet (ColorOS 14.1) and official Apple servers:

1. **Official Apple IPSW**: Download `iPad_Pro_M4_18.6.2_22G100_Restore.ipsw` and place it at:
   ```text
   ipsw/iPad_Pro_M4_18.6.2_22G100_Restore.ipsw
   ```
2. **Prebuilt UEFI + Proprietary Device Firmware**: Place under `firmware/` matching [firmware/README.md](firmware/README.md) and [proprietary-files.txt](proprietary-files.txt) (prebuilt `SILICIUM_UEFI.fd` + `caihong.dtb` are also available in GitHub Releases):
   - `firmware/uefi/{SILICIUM_UEFI.fd,caihong.dtb}`
   - `firmware/pad-info/{live.dtb,vpu33_4v.mbn}`
   - `firmware/adreno/{gen70900_aqe.fw,gen70900_sqe.fw,gen70900_zap.mbn,gmu_gen70900.bin}`
   - `firmware/novatek/caihong_nt36532_csot.bin`
   - `firmware/bluetooth/{hmtbtfw20.tlv,hmtnv20.bin}`
   - `firmware/wcn7850/{amss.bin,m3.bin,regdb.bin,bdwlan.elf}`
3. **Optional Per-Device Identity (Environment Variables)**:
   ```bash
   export UNIXNU_UNIQUE_CHIP_ID="00000001"   # 8- or 16-hex seed for IOPlatformUUID / AKS identity
   export OPD_SERIAL_NUMBER="OPD240400001"   # Optional custom serial
   # Optional explicit 12-hex MACs; if unset, deterministic locally-administered MACs are derived from UNIXNU_UNIQUE_CHIP_ID
   # export OPD_WIFI_MAC="020000000001"
   # export OPD_BT_MAC="020000000002"
   ```
4. **Verify all prepared inputs before building**:
   ```bash
   python3 scripts/build-opd2404-22G100.py --stage check
   ```

---

## 3. Step-by-Step Build from a Clean Clone

> **Important build order**: Run `--stage ipsw` and `--stage awdl` **before** `--stage xnu-base`, because `build-opd2404-22G100-board.py` links `nw_mainline_awdl.a` and inspects `build/ipsw/22G100/kernelcache.decompressed`.

### Standalone Components (Work Immediately After `git clone`, No IPSW Required)

```bash
# 1. WCN7850 Wi-Fi + Software AWDL static library (nw_mainline_awdl.a)
python3 scripts/build-opd2404-22G100.py --stage awdl

# 2. Adreno 750 Metal driver (NativeAdrenoMetal.bundle, uses bundled MIT arm64e Mesa)
python3 scripts/build-opd2404-22G100.py --stage metal

# 3. CoreAudio HAL plug-in (ShengAudio.driver with all 22G100 mic/speaker patches)
python3 scripts/build-opd2404-22G100.py --stage hal
```

### Full System & Build 041 `boot.img` (After Placing IPSW + `firmware/`)

```bash
# 1. Extract & verify kernelcache.decompressed, DeviceTree.j720ap.raw, trustcaches & OS DMG
python3 scripts/build-opd2404-22G100.py --stage ipsw

# 2. Build userdata root image (first install only)
python3 scripts/build-opd2404-22G100.py --stage userdata

# 3. Configure & build XNU 11417 + OPD2404 22G100 board drivers + TianoCompress
#    (Internally runs `unixnu defconfig opd2404_ipados18_defconfig` then `unixnu build kernel`)
python3 scripts/build-opd2404-22G100.py --stage xnu-base

# 4. Build AppSync 22G100 sideload payload
python3 scripts/build-opd2404-22G100.py --stage appsync

# 5. Assemble build/release-22G100/ baseline (data seed, trustcache, gpuaddon, baseline boot.img)
python3 scripts/build-opd2404-22G100.py --stage baseline

# 6. Build latest Build 041 boot.img + run full host regression suite
#    Replace COUNTER,UTC with your tablet's measured PMIC counter and current UTC timestamp.
python3 scripts/build-opd2404-22G100.py --stage rebuild --build 041 --rtc-anchor COUNTER,UTC
```

Or run the entire pipeline (or preview all commands with `--dry-run`):

```bash
python3 scripts/build-opd2404-22G100.py --stage all --rtc-anchor 10000,1798400000 --dry-run
```

---

> **Hardware SKU Note**: The default `board/device/board.toml [userdata]` LBA range (`first_lba=3769068, last_lba=123786234`, ~457.83 GiB) and Release `caihong.dtb` (16 GiB RAM) are from a **512 GB / 16 GB** reference tablet. On 128 GB / 256 GB storage or dual-boot layouts, update `[userdata]` LBAs to match your device's GPT. On 8 GB / 12 GB RAM variants, `dram_size=0x80000000` / `owned_memory_size=0x130000000` remains compatible, but supply your own device's `caihong.dtb`.

## 4. Safe Booting & Flashing

```bash
# First install only (WARNING: erases target userdata / dual-boot partition!)
# fastboot flash userdata build/unixnu-out/caihong/ipados-18.6.2-22G100/opd2404_ipados18/userdata/userdata-root.simg
# fastboot reboot bootloader

# Recommended: temporary RAM boot (never overwrites your Android boot partition!)
fastboot boot build/rebuild-041-*/boot.img
```

> **Safety Note**: Always test new builds with `fastboot boot` first. Never pass `data-reset=1` unless you intentionally want to wipe the iPadOS Data volume.

## License

Licensed under [BSD-2-Clause-Patent](LICENSE), following upstream [UniXNU](https://github.com/UniXNU/UniXNU).
