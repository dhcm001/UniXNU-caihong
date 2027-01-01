# caihong (OPD2404) iPadOS 18.6.2 (22G100) —— UniXNU 下游构建工程

[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red.svg)](LICENSE)

> OnePlus Pad Pro / OPD2404（代号 `caihong`，SM8650，8 GB/256 GB 版本）运行 **iPadOS 18.6.2 (22G100)** 的下游（downstream）启动链构建工程：在原作 [Sponge10124/UniXNU-caihong](https://github.com/Sponge10124/UniXNU-caihong)（基线 `d383e17`）之上，补充 UFS 唤醒驱动、full-envelope vroot、数据卷重置与可复现构建脚本。
>
> **本仓库不是 Apple 软件分发渠道**：仓库内**不含**任何 Apple 版权/签名的二进制（IPSW、userdata 镜像、`kernel.macho`、`boot.img`、vroot、trustcache、Data seed 等），也不含厂商固件/设备树。所有 Apple/厂商输入由使用者**使用自己的合法来源与本机设备**生成；详见 [§2](#2-你需要自备的输入不随仓库分发) 与 [§3](#3-15-个厂商二进制输入的构建提取方式必读)。

---

## 0. 兼容性（重要）

- ✅ **ABL 熔断一次（ABL fuse 已烧写一次）的 OPD2404 设备：可以正常启动。**
- ✅ **非熔断（ABL 未熔断）的 OPD2404 设备：同样可以正常启动。**

> 说明：本构建链通过 `fastboot boot` 临时启动，不写入 `boot`/`vendor_boot`/`init_boot`/`abl` 等分区；**同一份镜像不区分 ABL 熔断状态，熔断一次与非熔断设备均可启动**。请仅在你自己的设备上操作，风险自负。

已知限制（上游 bring-up 状态）：相机未接入（`cameracaptured` 未接）；性能仍有较大优化空间，详见 [`docs/PERF-BASELINE-2027-01-01.md`](docs/PERF-BASELINE-2027-01-01.md)。

---

## 1. 仓库包含 / 不包含

**包含（全部为文本/自研脚本，除 `tools/ufswake.efi` 为自研源码编译产物外无二进制）：**

| 路径 | 说明 |
| --- | --- |
| `tools/ufswake.c` / `tools/ufswake.efi` | UFS 唤醒 EFI 驱动 v10（只发一条 `UIC DME_HIBERNATE_EXIT (0x18)`）；`.efi` 为自研源码编译产物（3,584 B） |
| `tools/fv_inject.py` | 把 `ufswake.efi` 注入作者 FD 的 DXE 固件卷，生成 `ufswake-kernel.bin` |
| `tools/build_vroot_full.py` | 从 `userdata-root-*.simg` 计算 full-envelope vroot（`kernel.macho.vroot.full`） |
| `tools/pack_vroot_full.py` | 重打 224 MiB payload FAT → `UNXNFAT1` ramdisk（主镜像） |
| `tools/pack_resetdata.py` | 同上，但 boot args 增加 `data-reset=1`（一次性 Data 重置） |
| `tools/make_boot.py` | 用 `mkbootimg.py` 打 v2 `boot.img`（主镜像 / `--reset`） |
| `tools/fatbuild.py` | 纯 Python FAT32 构建器（224 MiB payload 卷） |
| `patches/caihong-22g100-text.patch` | 相对上游 `d383e17` 的**纯文本**改动（CI workflow、v4 header 修复、xnu pset-guard、board.toml 等 11 个文本文件；不含任何厂商二进制） |
| `docs/REPRO-caihong-22G100.md` | 复现手册（启动链原理、踩坑、数据卷修复、ADT/DTB、性能等） |
| `docs/ADT-DTB.md` | ADT（`kernel.macho.adt`）与 live DTB 的提取/构建/脱敏方法 |
| `docs/PERF-BASELINE-2027-01-01.md` | 首轮性能基线与优化方向（120 Hz 合成掉帧、submit 路径、WaitFence 超时、日志噪音等） |
| `LICENSE` | **MITNC-1.1**（原创部分） |
| `NOTICE.md` | 上游 BSD-2-Clause-Patent 等第三方归属 |

**不包含（须自备 / 由你的构建生成）：**

- Apple 版权内容：`iPad_Pro_M4_18.6.2_22G100_Restore.ipsw`、userdata 镜像（`userdata-root-22G100-unixnu100g.simg`）、编译后的 `kernel.macho`、`kernel.macho.adt`、`kernel.macho.vroot*`、`trustcache`、`gpuaddon.bin`、`scratch-data.img`、`boot*.img`、CI 产物 zip 等；
- 厂商/第三方二进制：见 [§3](#3-15-个厂商二进制输入的构建提取方式必读) 的 15 个文件（Adreno/蓝牙/Novatek/WCN7850/VPU/DTB/UEFI FD）以及 176 MiB/224 MiB payload FAT、`author-kernel.bin` 等；
- 原始运行日志（syslog/crash/perf log）与设备个人标识。

---

## 2. 你需要自备的输入（不随仓库分发）

| 输入 | 获取方式 | 放置位置 |
| --- | --- | --- |
| Apple IPSW `iPad_Pro_M4_18.6.2_22G100_Restore.ipsw` | 从 Apple 官方服务器自行下载（合法个人用途） | `ipsw/iPad_Pro_M4_18.6.2_22G100_Restore.ipsw`（上游仓库根目录内） |
| 15 个厂商二进制输入 | 从**你自己的** OPD2404（ColorOS 14.1 底包）提取，或按 §3 生成 | 上游仓库内 `firmware/...`（见 §3 表） |
| 8 GB 版本设备的 live DTB（`live-recovery-fdt.dtb`） | 在**你自己的** OPD2404 上从 `/sys/firmware/fdt` 提取（或 OrangeFox recovery 下 `MSYS_NO_PATHCONV=1 adb pull /sys/firmware/fdt live-recovery-fdt.dtb`），见 `docs/ADT-DTB.md` | 你的构建工作目录 `CAIHONG_FW/live-recovery-fdt.dtb` |
| 上游 payload 输入（`author-kernel.bin`、`author-ramdisk-fat.img`） | 从原作者 release 的 `boot.img` / `payload.img` 提取，或用上游构建流水线自行生成的 `payload.img` 作为 176 MiB FAT 输入 | `CAIHONG_FW/` |
| 设备身份（可选） | 环境变量 `UNIXNU_UNIQUE_CHIP_ID`、`OPD_SERIAL_NUMBER`、`OPD_WIFI_MAC`、`OPD_BT_MAC`（见 §3 / `docs/ADT-DTB.md`）；不设置时上游脚本使用安全默认/派生占位值 | 构建环境变量 |
| 工具 | Python 3.10+（`pyfatfs`）、`TianoCompress`（EDK2，加入 `PATH`）、上游构建所需 macOS 工具（见上游 README） | — |

---

## 3. 15 个厂商二进制输入的构建/提取方式（必读）

这 15 个文件**不能由本仓库构建出源码**，它们来自你自己的 OPD2404 平板（ColorOS 14.1 底包的 `/vendor` 等分区）或上游作者提供的预编译 UEFI。上游仓库 `proprietary-files.txt`、`firmware/*/manifest.json` 与 `firmware/README.md` 已固定其路径、SHA-256；请把它们放到上游仓库根目录下的 `firmware/` 对应路径，然后运行 `python3 scripts/check-device-prep.py --strict-hash` 校验。

### 3.1 总表（文件 / 来源与生成方式 / 在构建中的用途 / 参考 SHA-256）

| # | 目标路径（上游仓库内） | 来源 / 构建或提取方式 | 在构建中的用途 | SHA-256 |
| ---: | --- | --- | --- | --- |
| 1 | `firmware/uefi/SILICIUM_UEFI.fd` | **作者预编译 UEFI FD**（上游 GitHub Releases `uefi-v426`，或由 OPD2404 Mu-Silicium UEFI 工程源码自编的 EDK2 FD，3,145,728 B）；**不是** Apple 文件 | `pack-opd2404-22G100.py` 里打入 `author-kernel.bin`（0xc0 shim + 3 MiB FD）；本工程的 `fv_inject.py` 在该 FD 内注入 `ufswake.efi` | `188d7004eec889ad8903884c5f6ba3f42852c287f66e6d01d97c6f8ece273387` |
| 2 | `firmware/uefi/caihong.dtb` | 从**你自己的** OPD2404 提取的 stock/UEFI 设备树（见 §3.2；1,130,081 B 左右） | `build-opd2404-22G100-board.py` 由它生成 `PadWifiProfile.inc`（Wi-Fi 供电/rail 表）；也用作 boot DTB 来源之一 | `1bc30046ac8a8ba5dcc2e9254356deb5b6c5acd5b9f5b8deff1abd366c348017` |
| 3 | `firmware/pad-info/live.dtb` | 在你自己的 OPD2404 运行时（或 OrangeFox recovery）提取 `/sys/firmware/fdt`（1,130,021 B 左右）；见 `docs/ADT-DTB.md` | `build-opd2404-22G100-board.py` 由它生成 `PadDpuPanelData.h`（DPU 面板时序）；8 GB 机器的 live DTB 也可直接作为 `make_boot.py --dtb` 输入 | `9dbcab815a374576de229fd956f3cfc8a380698e7c205d05a4ce4069abf0c8db` |
| 4 | `firmware/pad-info/vpu33_4v.mbn` | 从设备 `/vendor/firmware/vpu33_4v.mbn`（或 `/vendor/firmware/qcom/sm8650/caihong/vpu33_4v.mbn`）提取 | `scripts/build-opd2404-22G100.py` 复制到 `firmware/qcom/sm8650/caihong/vpu33_4v.mbn`，供 Iris VPU33 视频解码固件加载 | `bfedc3257f5e4ebbfd656f3baa0c8b170415e735fdfc540cdd191889aa924e4e` |
| 5 | `firmware/adreno/gen70900_aqe.fw` | 从 ColorOS `/vendor/firmware/` 提取（Adreno 750 AQE 固件） | `build-adreno750-kits.py` 编入 Adreno750 内核驱动（`_native_adreno_aqe_firmware_image`） | `25237c161d727b8ea92b4beb837a31651b44ea78bfc34d95672af8f346a45825` |
| 6 | `firmware/adreno/gen70900_sqe.fw` | 同上（Adreno 750 SQE 固件） | `build-adreno750-kits.py`（`_native_adreno_sqe_firmware_image`） | `a739a1ef14e4418c5a1f1e1da444deb71aeeb4a31370ab41a4dddf378ab5683d` |
| 7 | `firmware/adreno/gen70900_zap.mbn` | 同上（Adreno 750 ZAP 签名固件） | `build-adreno750-kits.py`（`_native_adreno_zap_image`） | `ceb7b63a674f738c1c3c90b03930f386d5f632185c89d2dbc9c6a78a345608ce` |
| 8 | `firmware/adreno/gmu_gen70900.bin` | 同上（Adreno 750 GMU 固件） | `build-adreno750-kits.py`（`_native_adreno_firmware_image`） | `9685f62c42543befcaee68d25355e16bf55cdb0d573bddcc9f6633f59eec3f72` |
| 9 | `firmware/novatek/caihong_nt36532_csot.bin` | 从 ColorOS `/vendor/firmware/` 提取（Novatek NT36532 CSOT 触摸屏 MCU 固件，249,856 B） | `build-opd2404-22G100-board.py` 编入触摸屏驱动/面板固件加载 | `d5fb133ca77ca43c4fea6e3a074174979f141e0f1466f3184373cc5784dcc1c5` |
| 10 | `firmware/bluetooth/hmtbtfw20.tlv` | 从 ColorOS `/vendor/bt_firmware/image/` 提取（WCN7850 蓝牙 rampatch TLV） | `pack-opd2404-22G100.py` 写入 ADT `/chosen/opd2404-bt-rampatch`（`build-opd2404-22G100-board.py` 也嵌入） | `cc59097d89e5024549c21c1f887b37b678599d92d8ecd841fe1a902e4a3a9542` |
| 11 | `firmware/bluetooth/hmtnv20.bin` | 同上（WCN7850 蓝牙 NVM 配置） | 写入 ADT `/chosen/opd2404-bt-nvm` | `5f96f5d9aeeab63a3e4209961ae017b66d555e22e1eedb510c9727f587bb26f2` |
| 12 | `firmware/wcn7850/amss.bin` | 从 ColorOS `/vendor/firmware_mnt/image/kiwi/`（或 `/odm/firmware/`）提取（WCN7850 Wi-Fi 固件） | `build-wifi-userspace.py` 编入 Wi-Fi 驱动/用户态固件根（`amss.bin`） | `09e0cf01d291d83881a059ebc52b548837050f0be572a361bf5ac7cf93a78cc8` |
| 13 | `firmware/wcn7850/bdwlan.elf` | 同上（WCN7850 板级数据/BDF，88,860 B） | Wi-Fi 用户态/板级数据（`nw_factory_fw{"bdwlan.elf",88860}`） | `234d4007e2f8d77fc102c4ddbfb779bd1e980704848e6af033a174bff3f0f9bc` |
| 14 | `firmware/wcn7850/m3.bin` | 同上（WCN7850 M3 固件） | Wi-Fi 固件根（`m3.bin`） | `7ceba57bbcba2db76bf50e1d26432c4370221f27b6842bf98cba936d8336d3c6` |
| 15 | `firmware/wcn7850/regdb.bin` | 同上（WCN7850 法规数据库，24,278 B） | Wi-Fi 法规域数据（`nw_factory_fw{"regdb.bin",24278}`） | `b16bf3cd845604f74054c929ad75bd6e204f08396991097716f1145498315362` |

> 说明：上表 15 项 = `uefi` 2 + `pad-info` 2 + `adreno` 4 + `novatek` 1 + `bluetooth` 2 + `wcn7850` 4；数值摘自上游 `proprietary-files.txt` / `firmware/*/manifest.json`，仅作为你确认提取正确的校验值，仓库不提供这些二进制本体。

### 3.2 从自己的设备提取（示例，需 root / recovery 或解包官方 OTA 的对应分区镜像）

> ColorOS 的 `vendor`/`odm`/`vendor_boot` 等分区可直接从设备（root adb shell / OrangeFox recovery 挂载 vendor、odm、vendor_boot、dtbo）`cat` 出来，或从你下载的官方固件包中解包 `vendor.img` / `odm.img` 后 loop 挂载提取。**只提取到你自己的机器，不要把厂商固件提交到公开仓库。**

```bash
# 以 root adb（或 recovery 下 adb shell，需先 mount /vendor /odm 等）为例，设设备端路径前缀
V=/vendor

# 4) VPU33
adb exec-out "su -c 'cat $V/firmware/vpu33_4v.mbn'" > firmware/pad-info/vpu33_4v.mbn
# 5-8) Adreno 750 固件
for f in gen70900_aqe.fw gen70900_sqe.fw gen70900_zap.mbn gmu_gen70900.bin; do
  adb exec-out "su -c 'cat $V/firmware/$f'" > firmware/adreno/$f
done
# 9) Novatek 触摸固件
adb exec-out "su -c 'cat $V/firmware/caihong_nt36532_csot.bin'" > firmware/novatek/caihong_nt36532_csot.bin
# 10-11) 蓝牙 rampatch / NVM
adb exec-out "su -c 'cat $V/bt_firmware/image/hmtbtfw20.tlv'" > firmware/bluetooth/hmtbtfw20.tlv
adb exec-out "su -c 'cat $V/bt_firmware/image/hmtnv20.bin'"   > firmware/bluetooth/hmtnv20.bin
# 12-15) WCN7850 Wi-Fi 固件（路径可能是 /vendor/firmware_mnt/image/kiwi/ 或 /odm/firmware/）
for f in amss.bin bdwlan.elf m3.bin regdb.bin; do
  adb exec-out "su -c 'cat $V/firmware_mnt/image/kiwi/$f'" > firmware/wcn7850/$f
done

# 2/3) 设备树：从运行中的设备 / recovery 读取 /sys/firmware/fdt（OrangeFox：MSYS_NO_PATHCONV=1 adb pull）
MSYS_NO_PATHCONV=1 adb pull /sys/firmware/fdt firmware/pad-info/live.dtb
cp firmware/pad-info/live.dtb firmware/uefi/caihong.dtb   # 或从 stock boot/dtb 分区/OTA 解出 caihong.dtb

# 1) SILICIUM_UEFI.fd：无需提取，使用上游作者 GitHub Releases 的 uefi-v426 预编译 FD（或自编 Mu-Silicium UEFI）
#    放到 firmware/uefi/SILICIUM_UEFI.fd

# 校验全部 15 项（大小与 SHA-256 对照 manifest / proprietary-files.txt）
python3 scripts/check-device-prep.py --strict-hash
```

若你的设备 ColorOS 版本/文件 hash 与上游 manifest 不同（`WARN` 而非 `FAIL`），一般仍可工作，但请以 `--strict-hash` 结果为准自行判断；若某些文件路径不同，可在解包后的分区镜像里按文件名搜索（`find vendor -name 'gen70900_*'` 等）。

### 3.3 这些输入如何进入后续构建（流程关系）

```
IPSW + firmware/{adreno,bluetooth,novatek,wcn7850,pad-info,uefi}
        │  scripts/build-opd2404-22G100.py --stage ipsw / awdl / xnu-base / appsync / baseline
        ▼
build/release-22G100/{kernel.macho, gpuaddon.bin, payload.img, trustcache.bundle, ...}
+ 我们的补丁与脚本：
  author-kernel.bin(来自上游 release boot.img) ── fv_inject.py(注入 ufswake.efi) ──► ufswake-kernel.bin
  userdata-root-22G100-unixnu100g.simg ──────── build_vroot_full.py ─────────────► kernel.macho.vroot.full
  payload FAT(176 MiB) + vroot.full + ufswake.efi ─ pack_vroot_full.py / pack_resetdata.py ─► payload-*.img + ramdisk
  ufswake-kernel.bin + ramdisk + live DTB ──── make_boot.py ────────────────────► boot-ufswake-vroot-v2.img / boot-resetdata-v2.img
```

---

## 4. 完整构建流程（从零到可启动镜像）

### 4.0 准备上游源码并打补丁

```bash
git clone https://github.com/Sponge10124/UniXNU-caihong.git
cd UniXNU-caihong
git checkout -B caihong-22g100 d383e17
git apply /path/to/caihong-22g100-boot/patches/caihong-22g100-text.patch
```
> 补丁只含 11 个**文本**文件的改动（CI workflow、`pack-opd2404-22G100.py` v4 header 修复、`opd2404-edge-pset-guard.patch`、`board.toml`、`metal` 小修等）。原 fork 的 15 个厂商二进制不在补丁/仓库内，按 §3 自备放到 `firmware/`。

### 4.1 构建 userdata 镜像（首次安装一次）

```bash
# 需要 ipsw/iPad_Pro_M4_18.6.2_22G100_Restore.ipsw
python3 scripts/build-opd2404-22G100.py --stage ipsw
python3 scripts/build-opd2404-22G100.py --stage userdata
# 产出：build/unixnu-out/caihong/ipados-18.6.2-22G100/opd2404_ipados18/userdata/userdata-root.simg
# 或 build/release-22G100/userdata-root-22G100-unixnu100g.simg（按上游脚本说明复制/重命名）
```
首次写入设备（**只写 unixnu 分区**，其它分区禁止 flash）：
```bash
fastboot flash unixnu userdata-root-22G100-unixnu100g.simg
```
（如果设备 `unixnu` 分区已有 22G100 userdata 则跳过；后续实验全部 `fastboot boot`。）

### 4.2 构建内核与 baseline（本地或云端 CI）

**本地**（macOS，按上游 README 安装依赖后）：
```bash
python3 scripts/build-opd2404-22G100.py --stage awdl      # 必须先于 xnu-base
python3 scripts/build-opd2404-22G100.py --stage metal
python3 scripts/build-opd2404-22G100.py --stage hal
python3 scripts/build-opd2404-22G100.py --stage ipsw
python3 scripts/build-opd2404-22G100.py --stage xnu-base   # XNU 11417 + 板级驱动（需 IPSW + firmware）
python3 scripts/build-opd2404-22G100.py --stage appsync
python3 scripts/build-opd2404-22G100.py --stage baseline   # release-22G100/{kernel.macho,gpuaddon.bin,payload.img,...}
```
**云端 CI**（`.github/workflows/build-22g100.yml`，patches 内已含；`workflow_dispatch`，`stage=full`，`macos-26-intel`）：
- 在你自己的 fork（**私有**或确认不公开）中放入 §3 的 15 个 `firmware/` 输入 + 提交补丁后，在 Actions 里 `Run workflow`；
- 产物 artifact 即 `release-22G100/*`（`kernel.macho`、`gpuaddon.bin`、`payload.img`、`trustcache.bundle`、`data-22G100.dbr` 等）与 `metal-arm64e-ios18.6/...`、`hal-22G100/...`。
- ⚠️ 公开仓库不含厂商固件/IPSW，直接 dispatch 会因缺输入失败——请在你自己的构建仓库里放好输入，或本地构建。

### 4.3 构建我们的 boot 镜像（5 步）

把 `tools/` 拷到一个构建目录 `FW/`（即 `CAIHONG_FW`），准备输入：

| 输入（放 `FW/`） | 来源 |
| --- | --- |
| `ufswake.efi`、`ufswake.c` | 本仓库 `tools/`（或按 §5 重新编译） |
| `author-kernel.bin` | 上游 release `boot.img` 的 kernel 段（0xc0 shim + 3 MiB FD，gzip）；2,180,247 B / `b401a7f0b2bfa274…` |
| `author-ramdisk-fat.img` | 上游 release 的 payload FAT（176 MiB；从 `payload.img` 或 `boot.img` 的 UNXNFAT1 ramdisk 解码） |
| `live-recovery-fdt.dtb` | 你自己 8 GB 设备的 `/sys/firmware/fdt`（见 §3.2 / `docs/ADT-DTB.md`） |
| `userdata-root-22G100-unixnu100g.simg` | §4.1 生成（`build_vroot_full.py` 需要） |
| `kernel.macho.vroot.full` | 由 `build_vroot_full.py` 生成（或使用你自己计算的结果） |

环境变量：
```bash
export CAIHONG_FW=/path/to/FW          # 存放上述输入/输出
export CAIHONG_REPO=/path/to/UniXNU-caihong   # 打过补丁的上游仓库（提供 mkbootimg.py、unixnu.ramdisk/boot_template）
export CAIHONG_SIMG=/path/to/userdata-root-22G100-unixnu100g.simg
export PATH="$PATH:/path/to/TianoCompress-dir"   # EDK2 TianoCompress（可执行名 TianoCompress 或 TianoCompress.exe）
```
步骤：
```bash
cd /path/to/repo/tools    # 或复制到 $CAIHONG_FW
python fv_inject.py              # ① author-kernel.bin + ufswake.efi → ufswake-kernel.bin
python build_vroot_full.py       # ② 从 userdata simg 生成 kernel.macho.vroot.full（两窗口 MATCH）
python pack_vroot_full.py        # ③ payload-vrootfat.img + ufswake-ramdisk.bin
python pack_resetdata.py         # ③' payload-resetdata.img + ufswake-ramdisk-reset.bin（data-reset=1）
python make_boot.py              # ④ boot-ufswake-vroot-v2.img（主镜像）
python make_boot.py --reset      # ④' boot-resetdata-v2.img（一次性 Data 重置）
```
> `unixnu.toml` 改动（`timeout=5`、`[[driver]] path="fv:c41b0f6e-7d2a-4c5b-9f31-8a6e2d4c1b77" connect=false`、`native-ufs-diagnostics=1`、reset 版加 `data-reset=1`）由 `pack_*.py` 自动完成；ADT 的生成见 `docs/ADT-DTB.md`（默认会沿用你 `author-ramdisk-fat.img` 中已生成的 ADT，可用环境变量重新生成或替换）。

### 4.4 启动 & 数据卷恢复

```bash
fastboot boot boot-ufswake-vroot-v2.img      # 约 1–2 分钟：菜单(5s)→白苹果→锁屏；数据持久化在 unixnu 尾部 SHNGDATA
fastboot boot boot-resetdata-v2.img          # 仅当出现 errno 92 / corrupt container 等 Data 损坏症状时用一次
```
详见 `docs/REPRO-caihong-22G100.md` §4–§6（数据卷故障、原理、踩坑、症状速查）。

---

## 5. 重新编译 `ufswake.efi`（可选）

```bash
clang --target=aarch64-windows-gnu -ffreestanding -fno-stack-protector -fno-builtin -O2 \
  -c tools/ufswake.c -o ufswake.obj
lld-link /machine:arm64 /subsystem:efi_application /nodefaultlib /entry:EfiMain \
  /dynamicbase /out:ufswake.efi ufswake.obj
# 产物 3,584 B，SHA-256 8396a55f3b61e134…
```

---

## 6. 关键改动原理（简述）

1. **UFS 唤醒**：EDK2 `Defer3rdPartyImageLoad` 会拦截 FAT 上的第三方驱动 → 把 `ufswake.efi` 注入 DXE 固件卷（FFS APPLICATION，注意 FFS 头/校验/长度修正），由 `unixnu.toml` 的 `fv:<GUID>` 在 XNU 前执行；驱动只发一条 `UIC DME_HIBERNATE_EXIT (0x18)`（先 `SetMemoryAttributes(0x1d84000, 0x3000, UC)`），不碰 HCE 复位/自检/NOP，从而通过 `root step 1 (NOP OUT)`。
2. **root 窗口校验**：设备 userdata 是 manifest v1（无 `.vroot` 对象），而策略是 header-only → 把 `kernel.macho.vroot` 换成 full-envelope（544 B 签名头 + 每 4 KiB 一块的 SHA-256 表，96.3 MB；payload FAT 扩到 224 MiB），`vr_open` 用签名摘要校验表 → 通过 `root step 3`。
3. **Data 持久化**：`SHNGDATA` 窗口（`data-persist=2 data-fua=1`）；`data-reset=1` 丢弃旧 overlay 重建 Data；改/清 Data 不需要重算 vroot 或重打 boot。
4. **性能现状**：Native Metal 直驱（非 Vulkan 转译）；见 `docs/PERF-BASELINE-2027-01-01.md`。

更多踩坑与排查：`docs/REPRO-caihong-22G100.md` §8–§9；ADT/DTB：`docs/ADT-DTB.md`。

---

## 7. 许可证

- **我们原创的部分**（`tools/*`、`ufswake.c`、新增文档、`README.md` 与新写的文件）采用 **MITNC-1.1**（*MIT + No Capture License*，即 “MIT + NO CLAUDE License / MITNC” 的现行版本 1.1；**source-available，非 OSI 开源**；对 Excluded Party 不授权，TDM 权利保留）。全文见 [`LICENSE`](LICENSE)。
- **上游派生部分**（`patches/` 中的补丁需作用于上游仓库，`docs/` 中引用的上游脚本/接口等）保持上游 **BSD-2-Clause-Patent**，须保留其版权与许可声明（见 [`NOTICE.md`](NOTICE.md)）。
- 第三方组件（Mesa MIT、EDK2 BSD-2-Patent 等）按其各自许可证。
- 本仓库不包含 Apple、Qualcomm、OnePlus、Novatek 等公司的专有代码/固件/二进制；使用者须自行合法获取。

> 许可证官方文本与说明：<https://github.com/the-shop/mitnc>（MITNC-1.1）。`MITNC-1.1` 与 GPL/AGPL 等 copyleft 不兼容；如你将本项目并入其他衍生工程，请遵守其条款。

---

## 8. 致谢与参考

- [UniXNU](https://github.com/UniXNU/UniXNU) 及 [Sponge10124/UniXNU-caihong](https://github.com/Sponge10124/UniXNU-caihong)（上游移植与全部板级/内核/GPU 工作）
- NativeMetal / NativeAdrenoMetal、Mesa freedreno、EDK2 等开源项目

*本仓库仅用于个人设备研究与社区协作，不提供任何绕过授权的工具或受版权保护的内容；使用风险自负。*
