# caihong (OPD2404) iPadOS 18.6.2 (22G100) 启动链 —— 复现与协作开发手册

- 版本：v2.2（2027-01-01，公开仓库版 v2.2）
- 设备代号：`caihong` / OnePlus Pad Pro / OPD2404 / SM8650 / 8 GB RAM + 256 GB，目标系统 iPadOS 18.6.2 (22G100)，原理上基于 UniXNU（iPad16,5 / J720AP 体系）。
- 相关文档：`README.md`（仓库总览、15 个厂商二进制/自备输入、构建总流程）、`docs/ADT-DTB.md`（ADT 与 live DTB 提取/构建/脱敏）、`docs/PERF-BASELINE-2027-01-01.md`（性能基线与优化方向）。
- **本仓库不含 Apple 版权二进制或厂商固件**；文中 `FW` 指你的构建工作目录（环境变量 `CAIHONG_FW`），`REPO` 指打过本仓库补丁的上游 UniXNU 源码（`CAIHONG_REPO`）。所有镜像由你自备输入按 §6 生成。

---

## 1. 设备事实与红线

| 项 | 值 |
| --- | --- |
| 设备 | OnePlus Pad Pro / OPD2404 / `caihong` / SM8650，8 GB RAM + 256 GB |
| 当前 Android 底包 | 移植版 ColorOS 17（底包 ColorOS 15 1301），bootloader unlocked，slot a |
| fastboot | 36.0.0，`fastboot boot` 正常；`fastboot devices` 会显示本机 `<DEVICE>` 序列号 |
| 关键分区尺寸 | `boot_a` 0xC000000，`vendor_boot_a` 0xC000000，`init_boot_a` 0x800000，`dtbo_a` 0x1800000，`unixnu` 100 GiB（存 22G100 userdata） |
| 启动菜单 | 4 项，默认第 1 项 `iPadOS 18.6.2 (22G100)`（`xnu`）；**不要选 `2 Install and boot` / Erase Data**（会擦 userdata） |

**红线（务必遵守）**

1. 实验/日常启动一律 `fastboot boot <img>`；**禁止 `fastboot flash` / `erase` 除 `unixnu` 以外的任何分区**（尤其 boot / vendor_boot / init_boot / abl / xbl / vbmeta），禁止刷底包、禁止 9008。
2. **仅当设备 `unixnu` 分区还没有 22G100 userdata 时**，才允许在明确知悉风险后执行一次 `fastboot flash unixnu "$CAIHONG_SIMG"    # 你按 §6/README §4.1 生成的 userdata 镜像；仅 unixnu 分区`（sparse 镜像，逻辑 100 GiB）；其它情况只 `fastboot boot`。
3. panic / 黑屏 / 900E（EDL）恢复：**长按电源 10–15 秒**强制重启（必要时拔 USB 再长按，或电源+音量下 10 秒）；未写其它分区不会变砖。
4. `fastboot boot` 后设备不会自动回到 fastboot：需要人工长按重启回 fastboot，再进行下一次 `fastboot boot`。
5. 不要动 `boot` / `vendor_boot` / `init_boot` / `abl` 等分区内容；本方案的 boot 镜像完全自包含（kernel + FV + payload ramdisk + DTB）。

---

## 2. 仓库文件与构建产物

**仓库内（全部文本/脚本，详见 README §1）：**

```
caihong-22g100-boot/                    # 本仓库（上游 UniXNU-caihong d383e17 的下游）
├── README.md                           # 仓库总览、15 个自备二进制、构建总流程、许可证
├── LICENSE / NOTICE.md                 # MITNC-1.1（原创部分）+ 上游 BSD-2-Clause-Patent 归属
├── docs/REPRO-caihong-22G100.md        # 本手册
├── docs/ADT-DTB.md                     # ADT 与 live DTB 提取/构建/脱敏
├── docs/PERF-BASELINE-2027-01-01.md    # 性能基线与优化方向
├── tools/{ufswake.c,ufswake.efi,fv_inject.py,build_vroot_full.py,pack_vroot_full.py,pack_resetdata.py,make_boot.py,fatbuild.py}
└── patches/caihong-22g100-text.patch   # 相对上游 d383e17 的纯文本改动（11 个文本文件）
```

**你自备的输入（不随仓库分发，见 README §2/§3）**：IPSW、15 个 `firmware/` 二进制、`author-kernel.bin`、`author-ramdisk-fat.img`、`live-recovery-fdt.dtb`、生成的 `userdata-root-*.simg` 等。

**构建产物（在 `FW` 中生成，供核对）：**

| 产物 | 字节 | SHA-256 / 备注 |
| --- | ---: | --- |
| `ufswake.efi` | 3,584 | `8396a55f3b61e134`（仓库 `tools/` 已含） |
| `ufswake-kernel.bin` | 1,046,142 | `f3bf19aee278858a`（只取决于 `author-kernel.bin` + `ufswake.efi`） |
| `kernel.macho.vroot.full` | 96,322,688 | `ba5c9066cdca4721`（只取决于你的 userdata seed，与身份字段无关） |
| `payload-vrootfat.img` / `ufswake-ramdisk.bin` | 234,881,024 / ~135,124,xxx | 取决于你的 `author-ramdisk-fat.img`（含 ADT/身份字段），大小/hash 会因设备而异 |
| `payload-resetdata.img` / `ufswake-ramdisk-reset.bin` | 同上 | reset 变体（args 多 `data-reset=1`） |
| `boot-ufswake-vroot-v2.img` / `boot-resetdata-v2.img` | ~137,310,208 | 取决于你的输入；boot 头部为 `header_version=2` |

> 如果你想核对「参考版（脱敏输入）」的产物哈希，可参考仓库 README 的说明；**用自己设备的 ADT/DTB 构建时，含身份的中间产物与最终 boot.img 哈希会不同，这是正常的**。稳定的核对点：`ufswake.efi`、`ufswake-kernel.bin`、`kernel.macho.vroot.full`。

---

## 3. 环境、依赖与路径约定

| 项目 | 说明 |
| --- | --- |
| 主机 | Windows 10/11（Git Bash / PowerShell）；Linux/macOS 亦可，脚本为 Python 3 |
| Python | 3.10+（推荐 3.13）；依赖 `pyfatfs`（读写 FAT32），`TianoCompress.exe` 需在 PATH（Linux/macOS 可自行编译/替换对应版本） |
| 编译器（仅重编 `ufswake.efi` 时需要） | LLVM clang / lld-link（`--target=aarch64-windows-gnu`、`/subsystem:efi_application`） |
| `CAIHONG_FW` | 构建工作目录（放 `build-inputs/*`，输出也写在这里）。默认 = 脚本所在目录 |
| `CAIHONG_REPO` | UniXNU 源码仓库根目录（需要 `upstream/UniXNU/scripts/unixnu/{ramdisk,boot_template}.py` 与 `board/uefi/Resources/Scripts/mkbootimg.py`） |
| `CAIHONG_SIMG` | `userdata-root-22G100-unixnu100g.simg` 路径（仅 `build_vroot_full.py` 用） |
| iOS 调试工具（可选） | `pymobiledevice3`（11.84+）+ Apple Mobile Device Support（Windows）；用于 syslog/crash/诊断 |

把本包 `build-inputs/` 里的文件拷到任意工作目录（例如 `mkdir FW && cp build-inputs/* tools/* FW/`），然后设置环境变量即可。

---

## 4. 日常启动与首次设备准备

### 4.1 设备已在 fastboot 时（日常）

```bash
cd "$CAIHONG_FW"
fastboot devices                         # 应看到 <DEVICE> fastboot
fastboot boot boot-ufswake-vroot-v2.img
```
约 1–2 分钟进锁屏。数据会持久化：`/private/var` 改动页写入 unixnu 分区尾部的 Data 窗口（`SHNGDATA`，`data-persist=2 data-fua=1`），语言、Wi‑Fi、应用数据重启保留。**改/清 Data 不需要重算 vroot、无需重打 boot。**

### 4.2 全新设备首次准备（仅一次）

若设备 `unixnu` 分区尚未写入 22G100 userdata（表现为启动时 root step 3 失败、`SHNGROOT` 解析异常或根本没有可用 userdata）：

```bash
fastboot flash unixnu "$CAIHONG_SIMG"    # 你按 §6/README §4.1 生成的 userdata 镜像；仅 unixnu 分区
```
等待写入完成后，后续一律 `fastboot boot`。**绝不要 flash 其它分区。**

---

## 5. 数据卷写入故障的修复（`data-reset` 镜像）

**症状**（先连 USB，`pymobiledevice3 syslog live` 观察）：
- `cfprefsd: error writing file: [92: Illegal byte sequence]`、`analyticsd/transparencyd: (92) seekAndWrite(...) - Illegal byte sequence`、`duetexpertd: Could not write ... (errno=92)`；
- `containermanagerd: Disk sync knows about corrupt [...]` → `Attempting to repair corrupt container` → `DELETED ... (corrupt container)`、`Failed to create dir ... Code=22`；
- 连锁表现：应用启动即退出（`Launched process exited during launch` / `Bootstrapping failed`）、切换语言或设置卡死、SpringBoard 死掉只剩黑屏转圈、`lsd`/`calaccessd` 循环 `abort()`、Wi‑Fi 5G 扫不到/连不上。

**处理：一次性用 reset 镜像清空并重建 Data 窗口（OS/SystemOS 与 vroot 不动）**

```bash
cd "$CAIHONG_FW"
fastboot boot boot-resetdata-v2.img      # 带 data-reset=1：PersistOverlay 丢弃旧 overlay，Data 从 seed 重新开始
```
进系统完成初始设置（语言、Wi‑Fi 等）。之后重启全部换回主镜像：

```bash
fastboot boot boot-ufswake-vroot-v2.img
```

**已验证（2026-12-31）**：reset 后设置/Safari 正常、5G Wi‑Fi 可扫可连；切换语言（`AppleLanguages`/`AppleLocale` 写入、SpringBoard respring）无 `errno 92`；换回主镜像重启后语言/Wi‑Fi/应用正常、日志 0 条 `errno 92`/`corrupt container`。

> 复发风险：旧 Data 窗口损坏的具体触发条件尚未复现（怀疑与早期旧 boot 反复强制断电写窗口有关）；当前 `data-fua=1`（write-through）较抗掉电。若再出现上述症状，再 `fastboot boot boot-resetdata-v2.img` 一次即可。

---

## 6. 从零重建（5 步 + reset 镜像）

前置：把本仓库 `tools/` 与自备输入放到一个构建目录 `FW`：
```bash
mkdir FW && cp /path/to/caihong-22g100-boot/tools/* FW/
# 按 README §2/§3 准备并放入以下输入（均已脱敏/或你自己的身份）：
#   FW/author-kernel.bin FW/author-ramdisk-fat.img FW/live-recovery-fdt.dtb
#   FW/userdata-root-22G100-unixnu100g.simg FW/ufswake.efi FW/ufswake.c
export CAIHONG_FW="$(pwd)/FW"
export CAIHONG_REPO=/path/to/UniXNU-caihong          # 打过 patches/caihong-22g100-text.patch 的上游仓库
export CAIHONG_SIMG="$CAIHONG_FW/userdata-root-22G100-unixnu100g.simg"
export PATH="$CAIHONG_FW:/path/to/TianoCompress:$PATH"   # 让 TianoCompress 可被调用
cd FW
```
`CAIHONG_REPO` 的准备：克隆公开仓库 `https://github.com/Sponge10124/UniXNU-caihong`，切到基线 `d383e17`（`main`/`ipados-18.6.2`），应用本仓库补丁：
```bash
git checkout -B caihong-22g100 d383e17
git apply /path/to/caihong-22g100-boot/patches/caihong-22g100-text.patch
```
补丁只含 **11 个文本文件**：新增 `.github/workflows/build-22g100.yml`（云端 CI 全流程）、`xnu-11417/opd2404-edge-pset-guard.patch`、`pack-opd2404-22G100.py` v4 header 修复、`board.toml` 等。⚠️ 上游构建所需的 15 个 `firmware/` 二进制**不在补丁内**，请按 README §3 从你自己的设备准备（否则上游 build 阶段会缺输入）。

### 第 1 步：编译 `ufswake.efi`（v10，仅当修改驱动源码时需要）

```bash
clang --target=aarch64-windows-gnu -ffreestanding -fno-stack-protector -fno-builtin -O2 \
  -c ufswake.c -o ufswake.obj
lld-link /machine:arm64 /subsystem:efi_application /nodefaultlib /entry:EfiMain \
  /dynamicbase /out:ufswake.efi ufswake.obj
```
预期：`ufswake.efi` 3,584 B / `8396a55f3b61e134`。

### 第 2 步：把 ufswake 注入 FD → `ufswake-kernel.bin`

```bash
python fv_inject.py
```
做的事：读 `author-kernel.bin` → `zlib.decompressobj(31)` → `shim=raw[:0xc0]`、`fd=raw[0xc0:]` → 在 FD 内部 DXE FV 末尾追加一个 FFS 文件（GUID `c41b0f6e-7d2a-4c5b-9f31-8a6e2d4c1b77`，type 0x09 APPLICATION，PE32 section = `ufswake.efi`）→ 内层 FV 扩 0x2000 页并修正头/校验 → LZMA 重压回外层 FFS → `gzip.compress(shim + newfd, level=9, mtime=0)` 且 byte[9]=255。
预期：`ufswake-kernel.bin` 1,046,142 B / `f3bf19aee278858a`。

### 第 3 步：生成 full-envelope vroot

```bash
python build_vroot_full.py
```
做的事：从 `author-ramdisk-fat.img` 读原 `kernel.macho.vroot`（1152 B，2×544 B 策略头）→ 解析 `userdata-root-22G100-unixnu100g.simg`（Android sparse，magic `0xed26ff3a`）第一块的 `SHNGROOT` manifest → 得到窗口 `OS`（off `0x100000`, size `0x1dfa00000`）与 `SystemOS`（off `0x1dfb00000`, size `0xff400000`）→ 流式按 4096 B 算 SHA-256 表 → 与策略头 `hdr[88:120]` 签名摘要比对（两窗口都应 `MATCH`）→ 追加到 544 B 头后组成 envelope → 打包 `VROOTB01`。
预期：`kernel.macho.vroot.full` 96,322,688 B / `ba5c9066cdca4721`，耗时约 2–3 分钟。

### 第 4 步：重打 224 MiB payload FAT → UNXNFAT1 ramdisk

```bash
python pack_vroot_full.py                 # → payload-vrootfat.img + ufswake-ramdisk.bin（主镜像用）
python pack_resetdata.py                  # → payload-resetdata.img + ufswake-ramdisk-reset.bin（reset 镜像用）
```
做的事：解包 `author-ramdisk-fat.img` 到 `vroot-stage/` → 放 `ufswake.efi` 与 `kernel.macho.vroot.full` 到 `EFI/UniXNU/Payloads/`（后者覆盖 `kernel.macho.vroot`）→ 修改 `EFI/UniXNU/unixnu.toml`（见 §7）→ `fatbuild.build_fat(stage, out, "CAIHONGESP", 224)` → pyfatfs 逐文件 sha256 校验 → `unixnu.ramdisk.encode`（TianoCompress 分块压缩）。
`pack_resetdata.py` 与主脚本唯一差异：boot args 最前多 `data-reset=1`。

### 第 5 步：打 boot.img（header_version=2）

```bash
python make_boot.py                       # → boot-ufswake-vroot-v2.img
python make_boot.py --reset               # → boot-resetdata-v2.img
```
等价于：
```bash
python $CAIHONG_REPO/board/uefi/Resources/Scripts/mkbootimg.py \
  --kernel ufswake-kernel.bin --ramdisk ufswake-ramdisk.bin --dtb live-recovery-fdt.dtb \
  -o boot-ufswake-vroot-v2.img \
  --base 0 --kernel_offset 0x8000 --ramdisk_offset 0x1000000 --tags_offset 0x1e00000 \
  --pagesize 4096 --header_version 2 --os_version 16.0.0 --os_patch_level 2026-07
```
预期：两份 boot.img 均 137,310,208 B，SHA-256 见 §2.1。

### 6.1 ADT 与 live DTB 的提取 / 构建 / 脱敏（重要）

**为什么必须用自己设备的数据**：opd2404 有 8 GB 与 16 GB 两种内存版本，作者仓库自带的 `caihong.dtb` 是 16 GB 参考机的树；`live-recovery-fdt.dtb` 必须是**本机 8 GB 实时树**（1,130,021 B）。ADT（`kernel.macho.adt`）里的 `serial-number`、`mlb-serial-number`、`unique-chip-id`、Wi‑Fi/蓝牙 MAC、`syscfg-v2-data` 是设备身份字段——本包已把它们换成等长占位值，开发者应使用自己的值（或脱敏占位）。

#### A. 提取 live DTB（OrangeFox recovery 下，最可靠）

正常 Android 系统里 `/proc/device-tree`、`/sys/firmware/fdt` 受 SELinux 限制读不到；**启动 OrangeFox R12.0 recovery**（带 root adb shell）后：

```bash
# Git Bash 下 MSYS 会把 /sys/... 当成本地路径转换，必须关掉
MSYS_NO_PATHCONV=1 adb pull /sys/firmware/fdt live-recovery-fdt.dtb
# 或者：adb exec-out cat /sys/firmware/fdt > live-recovery-fdt.dtb

# 核对：FDT magic 0xd00dfeed，大小约 1,130,021 B
python -c "import struct; d=open('live-recovery-fdt.dtb','rb').read(); print(hex(struct.unpack('>I',d[:4])[0]), len(d))"
# 可选：反编译查看 chosen/bootargs、memory 节点（确认 8 GB 布局）
dtc -I dtb -O dts -o live-fdt.dts live-recovery-fdt.dtb
```
本机 recovery 下实测：FDT 1,130,021 B，`chosen/linux,initrd-start` 约 `0xB36CF000`，`oplusboot.serialno=<fastboot 序列号>`、`memory`/`ddr-regions` 为 8 GB 布局。把该文件作为 `build-inputs/live-recovery-fdt.dtb`（`make_boot.py --dtb` 追加到 boot.img）。注意：ABL 运行时自己会生成传给 UEFI/UEFI 的实时 x0 DTB，但 boot.img 的 `--dtb` 仍必须是一棵合法、与机器内存匹配的树（16 GB 参考树 / 150 KB 的 `dtb17.bin` 都不行）。
**脱敏示例**（DTB 里 `chosen` 的 bootargs/bootconfig 字符串属于 ABL 动态生成的敏感字段，等长替换即可）：
```python
d = bytearray(open('live-recovery-fdt.dtb','rb').read())
old, new = b'<your_fastboot_serial>', b'PUB00000'      # 必须等长
assert len(old) == len(new)
d[d.find(old):d.find(old)+len(old)] = new
open('live-recovery-fdt.dtb','wb').write(d)
```

#### B. 提取 / 查看 / 构建 `kernel.macho.adt`

**提取（从载荷 FAT）**：ADT 在 payload FAT 的 `/EFI/UniXNU/Payloads/kernel.macho.adt`（原始 458,820 B）。用 `pyfatfs` 读取：
```python
from pyfatfs.PyFatFS import PyFatFS
fs = PyFatFS('author-ramdisk-fat.img', read_only=True)
adt = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')   # 458,820 B
open('kernel.macho.adt', 'wb').write(adt)
```
**查看/校验格式**：仓库自带 `board/device/scripts/adt.py`：`python board/device/scripts/adt.py dump kernel.macho.adt [--hex]`（也支持 IM4P 包装的 DeviceTree：`adt.py unwrap FILE OUT`）。ADT 布局：`node = {u32 nprops, u32 nchildren, props..., children...}`（小端）；属性项 = 32 字节对齐的 NUL 结尾属性名 + `u32` 数据长度 + 数据（4 字节对齐填充）。属性示例（root 下）：`serial-number`、`mlb-serial-number`、`model-number`、`region-info`、`regulatory-model-number`；`/chosen` 下：`unique-chip-id`、`mac-address-wifi0`、`mac-address-bluetooth0`、`syscfg-v2-data`、`cai-sensor-registry`、`opd2404-bt-rampatch/nvm`；`product` 下：`udid-version` 等通用字段。

**构建（从源码重建 ADT）**：ADT 由作者构建脚本生成/修补，不是简单打包：
- 入口：`board/device/scripts/pack-opd2404-22G100.py`（以及 `scripts/build-opd2404-22G100.py` 的更上游步骤）；
- 结构/默认值来自 `board/device/board.toml` 的 `[payload.adt]`、`[adt.root/chosen/product/defaults]` 配置，以及硬件 DTS（`dtc -I dts -O dtb` → `prebuilt-hardware.dtb`，无 `dtc` 时使用预编 `prebuilt-hardware.dtb`）；
- 设备身份来自环境变量：`OPD_SERIAL_NUMBER`（默认 `OPD240400001`）、`OPD_WIFI_MAC` / `OPD_BT_MAC`（缺省由 `UNIXNU_UNIQUE_CHIP_ID` 派生 `opd2404-wifi-xx` / `opd2404-bt-xx` 本地管理 MAC）、`UNIXNU_UNIQUE_CHIP_ID`（64-bit）与 `--chip-id`（32-bit）（`make-sheng-adt.py` / `make-caihong-adt.py` / `prepare-sheng-gpu-lab.py` 也提供 `--unique-chip-id=` / `--chip-id=` 参数）；
- 脚本据此写入 `serial-number`、`mlb-serial-number`、`model-number`（`MH5P4`）、`region-info`（`CH/A`）、`regulatory-model-number`（`A3461`）、`syscfg-v2-data`（`SrNm`/`Mod#`/`Regn`/`RMd#`/`MLB#`/`WMac`/`BMac`/`DClr`/`LCM#`/`CGSp`/`NSrN`/`Vibe`，供 MobileGestalt/lockdownd/诊断读取）、`mac-address-*`、`unique-chip-id`、`cai-sensor-registry`（`sensor-registry.bin`）、蓝牙 rampatch/nvm 等；最终写到 `EFI/UniXNU/Payloads/kernel.macho.adt`。
- 改 ADT 的两种方式：① 用作者脚本带自己的 env 重新生成（推荐用于真机）；② 在 `pack_vroot_full.py` 的 `vroot-stage/EFI/UniXNU/Payloads/` 中直接覆盖 `kernel.macho.adt` 后再 `fatbuild.build_fat(...)`（本包的做法；也可以用 PyFatFS/FAT 原位等长替换）。

**本包脱敏做了哪些替换**（均等长，不改结构/大小；真实标识值不在此列出，用占位符表示。做法是：读原始 ADT/DTB 字节串，把下列真实字节替换为等长占位值；`<...>` 代表你本地测得的长度相同的原始值）：
```python
# 示意：old = 你设备 ADT/DTB 中的真实字节，new = 等长占位（不要把真实值提交到公开仓库/文档）
REPL_STR = {
    b"<serial-10B>":          b"PUB0000000",        # serial-number（root + syscfg 内 SrNm），10 字节
    b"<mlb-serial-16B>":      b"PUB0000000000000",  # mlb-serial-number（root/chosen + syscfg MLB#），16 字节
    b"<fastboot-serial-8B>":  b"PUB00000",          # live DTB oplusboot.serialno，8 字节
}
REPL_BIN = {
    bytes.fromhex("<wifi_mac_hex_6B>"): bytes.fromhex("020000000053"),    # mac-address-wifi0（含 syscfg WMac），6 字节
    bytes.fromhex("<bt_mac_hex_6B>"):   bytes.fromhex("020000000052"),    # mac-address-bluetooth0 / local-mac-address
    bytes.fromhex("<chip_id_hex_8B>"):  bytes.fromhex("0200000000000001"),  # unique-chip-id，8 字节
}
# 对 ADT 字节串和 DTB 字节串各自全局替换（长度相等、只换内容）；根节点/属性长度不变
```
> 说明：通用机型字段（`MH5P4` / `A3461` / `CH/A` / `iPad16,5` 等）属于机型配置，可保留；建议协作者直接用作者脚本按自己的设备/身份生成 ADT，或用自己的真实值。若首次启动异常，先按本节用自己的 ADT / DTB 走一遍 §6 重建。

---

## 7. `unixnu.toml` 关键改动

```toml
timeout = 5

[[driver]]
path = "fv:c41b0f6e-7d2a-4c5b-9f31-8a6e2d4c1b77"
connect = false

[[entry]]
...
args = "data-reset=1 native-ufs-diagnostics=1 debug=0x14e kt_fixed_zones=120 ..."   # 仅 reset 镜像带 data-reset=1
```
- `timeout`：3 → 5（留时间看菜单/确认）。
- `[[driver]]` 放在 `[[entry]]` 之前；`connect = false` 防止驱动返回后 UniXNU 自动 ConnectAll 再动 UFS。
- `native-ufs-diagnostics=1`：root 失败时 panic 屏多打印 `UFS ROOT FAILURE: ...` 诊断（定位 step 3 靠它）。
- `data-persist=2 data-fua=1`：来自 payload 原有 args（Data 持久化窗口，write-through）。

---

## 8. 原理与踩坑清单

### 8.1 启动链

```
fastboot boot (header_version=2，自带 ramdisk + dtb)
  └─ ABL 把 boot.img 的 ramdisk 交给 UEFI
       └─ BootShim → SILICIUM_UEFI.fd (FD)
            └─ DXE: 原 UniXNU 0.1.0 应用 → 读 FS0:\EFI\UniXNU\unixnu.toml
                 ├─ [[driver]] path="fv:c41b0f6e-..." → LoadImage(fv GUID)+StartImage(ufswake.efi)
                 │     └─ ufswake: CPU Arch 协议把 0x1d84000 设 UC → 发 UIC 0x18 DME_HIBERNATE_EXIT
                 ├─ 菜单 5 s → 自动第 1 项
                 └─ DarwinBoot → XNU
                      └─ NativeUfs: 自配 SMMU bypass → NOP OUT 成功（step 1）
                           └─ SourceStorage step 2: 解析 SHNGROOT manifest (v1)
                                └─ step 3: configureVerification 读 kernel.macho.vroot
                                     └─ full-envelope → vr_open 校验表摘要 == 签名摘要 → 发布 root 窗口
                      └─ root 挂载 → launchd → 白苹果 → 锁屏
```

### 8.2 为什么驱动必须放进 FV

EDK2 `Defer3rdPartyImageLoad`（`MdeModulePkg/SecurityStubDxe`）：EndOfDxe 之前，非 FV 来源的第三方镜像只登记不执行。串口特征：`[Security] 3rd party image[0] can be loaded after EndOfDxe: ...\ufswake.efi`。表现为 `LoadImage` 成功但 `EfiMain` 从未执行。FV 内文件属于 `IMAGE_FROM_FV → ALWAYS_EXECUTE`；UniXNU 对 `fv:` 前缀单独处理（写 `fv:<GUID>`，**不要写 `\fv:`**）。

### 8.3 为什么是 `DME_HIBERNATE_EXIT (0x18)`

UFS HC MMIO `0x1d84000`（IS@0x20、IE@0x24、HCS@0x30、HCE@0x34、UTRLBA@0x50、UTRLDBR@0x58、UTRLRSR@0x60、UIC_CMD@0x90、UIC_ATTR@0x94、UIC_RESP@0x98、UIC_VAL@0x9c）在 ABL/UEFI 交接后处于 hibernate 边界：PHY/时钟/SMMU/UniPro 正常，但 UTP 不取描述符（doorbell=1, IS=0，NOP OUT 超时 `e00002d6`）。发一条 UIC `0x18 DME_HIBERNATE_EXIT` 后 NOP OUT 门铃立刻被消费并收到 `RSP=0x20000001`（v9 取证：HCS=0x10F IS=0x400 HB=0x0）。驱动只做这一件事，随后 SMMU bypass、NOP OUT、读分区都由内核 `NativeUfs` 完成。

### 8.4 为什么需要 full-envelope vroot

设备里的 userdata 是 **manifest v1**（`SHNGROOT`，仅 OS/SystemOS 两窗口，无 objects）。作者 payload 的 `kernel.macho.vroot` 是 **header-only**（1152 B），校验时需要 userdata 里的 `<window>.vroot` 对象——不存在，step 3 失败（`stage=policy table object / result=0x2bc`）。full envelope = 544 B 签名头 + `blocks×32` 的 SHA-256 表（每 4096 B 一块）；`vr_open` 校验表的 SHA-256 == 签名摘要（两窗口实测 `MATCH`）。约束：DarwinBoot sidecar ≤128 MiB（96.3 MB 可行）；payload FAT 从 176 MiB 扩到 224 MiB 以容纳替换后文件。

### 8.5 踩坑清单（按类别）

**A. boot.img / ABL / payload**
1. ABL 只认 `header_version=2` 的 boot.img 自带 ramdisk；v0/v4 不会用 boot.img 的 ramdisk（会拼 vendor_boot_a + init_boot_a）。统一 v2 + 参数：`--base 0 --kernel_offset 0x8000 --ramdisk_offset 0x1000000 --tags_offset 0x1e00000 --pagesize 4096 --os_version 16.0.0 --os_patch_level 2026-07`。
2. DTB 必须是**本机 8 GB 真实树** `live-recovery-fdt.dtb`（1,130,021 B）；不能用 16 GB 作者的 DTB，也不能用 `dtb17.bin`（~150 KB 小 DTB 会被 ABL 忽略）。
3. EDK2 FAT 驱动拒绝簇数 < 65,525 的 FAT32；48 MiB 测试卷能挂载但菜单仍 built-in。必须 ≥176 MiB（本方案 224 MiB）。
4. UNXNFAT1 重编码需要 `TianoCompress` 在 PATH。
5. 菜单默认第 1 项即目标系统；别选 `2 Install and boot` / Erase Data。
6. `[[driver]]` 必须 `path = "fv:<GUID>"`、`connect = false`；FAT 普通路径会被 Defer3rdPartyImageLoad 拦截。

**B. FV 注入**
7. 症状：驱动能 Open/Load 但 `EfiMain` 不执行 + `[Security] 3rd party image...` → 注入 FV。
8. 新 FFS 文件头（24 B）必须：`byte[17]=0xAA`（FFS_FIXED_CHECKSUM）、`byte[18]=0x09`（APPLICATION）、`byte[19]=0x00`、`byte[23]=0xF8`（EFI_FILE_DATA_VALID，erase-polarity），且 `sum(hdr[:24]) - State - FileChecksum ≡ 0 mod 256`。写错任何一项 → DxeCore 判整个 FV 损坏 → `ASSERT [DxeCore] DxeMain.c(581)` + 全部 `Arch Protocol not present!!`。`fv_inject.py` 内嵌校验。
9. FV 扩容：长度 0x784000 → 0x786000（+0x2000）：`+40` u64 新长度、`+64` u32 块数、`+4` 3 字节 blockmap 总长、`+58` 重算 u16 头校验（先清零再写），尾部 0xFF 填满。
10. LZMA 重压：`lzma.compress(format=FORMAT_ALONE, filters=[{id:FILTER_LZMA1, dict_size:1<<24, lc:3, lp:0, pb:2}])`，`packed[5:13]` 改解压后长度；外层 FFS 头（`outer[:24]`）重算 `FileLength(20:24)` 与 checksum；root FD 尾部 0xFF；验证原模块逐字节未变、`loader_pe(result, GUID)==ufswake.efi`、`compressed_volume(result)[4]==rebuilt`。
11. FV 内 PE 用 `EFI_APPLICATION` 子系统即可（我们的应用无 `.reloc` 也能 Load/Start；若做 DXE driver 被固件 dispatcher 加载则必须带 `.reloc`）。

**C. ufswake / UFS**
12. 访问 `0x1d84000` 前必须 `LocateProtocol(EFI_CPU_ARCH_PROTOCOL, GUID {0x26baccb1,0x6f42,0x11d4,{0xbc,0xe7,0x00,0x80,0xc7,0x3c,0x88,0x81}})` 并 `SetMemoryAttributes(base, 0x3000, EFI_MEMORY_UC=1)`，否则页表未映射 → Translation fault 静默挂掉。
13. HIBEXIT 序列：`wr(IE, 0xffffffff)` → `wr(ATTR, 0)` → `wr(RESP, 0)` → `wr(VAL, 0)` → `wr(CMD, 0x18)` → 轮询 `IS(0x20)` bits `(1<<10)|(1<<8)|(1<<6)|(1<<5)`（带上限）→ `code = RESP(0x98) & 0xff` → `wr(IE, 0xffffffff)`。实测 `HCS=0x10F IS=0x400 code=0x0`。
14. 绝对不要做：HCE 复位（0x34 写 0 再写 1，会拆掉 UniPro 链路，曾直接 900E）；`DME_LINK_STARTUP (0x16)`（返回错误码 1）；在 EFI 阶段发 NOP OUT 自测/写 SMMU（未配 bypass 会卡死/900E）；改 `0x3000` 之外 HC 页、乱清中断。v10 只发 HIBEXIT 就 `return 0`。
15. 调试取证：`EfiMain` 死循环会被看门狗几秒后拉进 900E，屏幕停留短；要提前录像；`Stall()` 在固件里基本不等待，需忙等用 ARM 通用计时器 CNTPCT/CNTFRQ。
16. 控制台可用 `ST->ConOut->OutputString`（Reset@0、OutputString@8，别把 Revision 当第一字段）；GOP 画字：`GOP_MODE_INFORMATION.PixelsPerScanLine` 在偏移 0x20，帧缓冲 `0xd5100000`，3000×2120，stride 3000。
17. 900E 恢复：长按电源 10–15 秒（或拔 USB 再长按 / 电源+音量下 10 秒）。

**D. vroot / root step 3**
18. 症状：`SourceStorage: UFS start failed (root step 3: root window preparation failed)`；`native-ufs-diagnostics=1` 后屏幕：`UFS ROOT FAILURE ... / stage=policy table object / result=0x2bc / WINDOWS found=2 prepared=0 published=0`。
19. 根因：manifest v1 缺 `.vroot` 对象而策略为 header-only。解法：full-envelope（不改 userdata、不重刷）。
20. 格式：`VROOTB01` + `<QQQ>`(version=1,count,total) + count×`<QQ>`(entry off,size) + envelopes；envelope = 原 544 B header+signature + table（每 4 KiB 一块 32 B SHA-256，`size%4096==0`）；`sha256(table)==header[88:120]`（脚本断言）。
21. 窗口：`OS` off `0x100000` size `0x1dfa00000`，`SystemOS` off `0x1dfb00000` size `0xff400000`；摘要前缀分别为 `362226e8e9ad7ff3…`、`846861d25c1e02bd…`。
22. sparse 解析：magic `0xed26ff3a`，header `<IHHHHIIII>`；chunk：`0xCAC1` raw、`0xCAC2` fill(4B)、`0xCAC3` zero、`0xCAC4` skip；必须流式读（12 GB，别整文件载入；避免 `memoryview` `+=` 到 bytearray 的 O(n²) 写法）。
23. 生效判断：白苹果出现即 step 3 已过；随后 launchd → 锁屏。

---

## 9. 症状 → 原因 → 处理速查

| 症状 | 可能原因 | 处理 |
| --- | --- | --- |
| 菜单仍是 4 项 built-in、无 `config:` 行 | payload FAT 没挂上（簇数 <65525 / UNXNFAT1 不对 / DTB 不对） | 用 224 MiB 卷；重跑 `pack_vroot_full.py`；确认 `live-recovery-fdt.dtb` |
| 有 `[Security] 3rd party image ... EndOfDxe`，驱动未执行 | 驱动在 FAT 上被 Defer3rdPartyImageLoad 拦 | 注入 FV；`fv:<GUID>` |
| `ASSERT [DxeCore] DxeMain.c(581)` / `Arch Protocol not present!!` | FV 被改坏（FFS 头/校验/长度错） | 用 `fv_inject.py`（含断言）重新生成 |
| 冻结几秒后黑屏 900E | 调试驱动做了危险 UFS 操作或无 SMMU NOP/死循环 | 换 v10（只发 HIBEXIT）；长按电源恢复 |
| panic：`root step 1: NOP OUT` | HIBEXIT 未发/驱动没执行 | 确认 FV 注入 + `[[driver]]` |
| panic：`root window preparation failed` | header-only vroot 缺对象 | 用 full-envelope + 224 MiB payload |
| 应用打不开 / 切语言卡死 / 黑屏转圈 / 5G Wi‑Fi 异常，日志 `errno 92` / `corrupt container` | Data 窗口 `SHNGDATA` 数据损坏 | `fastboot boot boot-resetdata-v2.img` 一次（§5），之后换回主镜像 |
| 能进系统但 USB 看不到设备 | USB syslog 需要 Apple Mobile Device Support；设备锁屏/枚举延时 | 等待 20–40 s 后 `pymobiledevice3 usbmux list`；检查 Windows 设备管理器 |

---

## 10. 性能现状与优化入口（协作重点）

首轮性能基线（2027-01-01，60 s 空载 + 4 min 交互 `设置滚动→Safari→回主屏→锁屏解锁`，详细数据与指标定义见 `docs/PERF-BASELINE-2027-01-01.md`，数值汇总见 `docs/report_0038_author.json`）：

- **现象**：HangTracer 4 min 内 7 次（SpringBoard 0.27–0.86 s、Safari 0.40/0.73 s）；120 Hz 合成掉帧明显：`cai-ui` 累计 jobs=8564 / late=1190（13.9%）/ slow=1282（15.0%）；`nm-opd-shape`（w=3000）首尾增量 late 14.7%、slow 2.6%（单批 128 帧最多 115 late）；`nm-slow-cb` 最大 32.1 ms（backboardd / MercuryPoster 全屏）。
- **不是 GPU 算力不够**：`cai-dvfs` 显示 GPU 已顶满本表最高档 834 MHz（`PadA750DcvsSource.h`）仍丢帧；平均全屏命令缓冲 ≈4.9 ms（预算 8.33 ms，占 59%），说明**效率余量薄**。
- **优化候选（按优先级）**：
  1. **合成器/GPU 路径效率**：减少全屏 pass 与拷贝（damage 裁剪 `nm-opd-tiles trimmed 仅 73/6071`、`nm-opd-blur27 fallback=3273`、overlay/direct scanout、UBWC/压缩）；交互期 DDR 带宽峰值 93–100%、`cai-bw` 实测 27–28 GB/s。
  2. **同步/提交路径**：`submit`（内核进场→GPU 开始）平均 1.09 ms/帧（帧预算 13%）；`caihong-perf irq≈sub`（18784 vs 18788）缺少中断合并；`WaitFence` 超时 337 次（`0xe00002d6`）；`BoMap` 失败 28.2%（多为已映射）；`setGPURole ... nil IOGPU device ref` ×113。
  3. **内核/系统构建效率**：当前内核是 DEVELOPMENT 配置（日志进程名 `kernel.development`）——可试 RELEASE；关闭/降级诊断输出（`cai-*` 每 15 s 一批 IOLog、`nm-opd-shape` 每 128 帧 os_log 等）。
  4. **后台噪音**：交互 4 min 内 BackgroundShortcutRunner 179,270 行（几乎全 DEBUG，00:35 一分钟 84k）、SpringBoard 80,731、dasd 55,818（12,923 ERROR，多为 RTC 校时跳变引发）、wifid 38,306（bluetoothd/sharingd/rapportd 高频查当前网络）；全量 DEBUG 日志空载 102 MB/min、交互 194 MB/4 min。
  5. **存储 I/O**：`data-fua=1` write-through 的代价评估（对照 `data-fua=0`，PersistOverlay.h 已实现 write-back+5 s flush，只需改 boot args 重打）；后台索引/安装类场景可对照。
- 完整背景与指标定义：`docs/PERF-BASELINE-2027-01-01.md`；抓日志方法：`pymobiledevice3 syslog live -o <file>`（设备进系统且 USB 在线后），再用仓库 `board/device/scripts/report-opd2404-22G100.py <log>` 汇总。

---

## 11. 源码、自编内核与 CI

- 上游作者仓库：`https://github.com/Sponge10124/UniXNU-caihong`（分支 `main` / `ipados-18.6.2` 基线 commit `d383e17`，许可证 BSD-2-Clause-Patent）。
- 本仓库相对 `d383e17` 的改动：`patches/caihong-22g100-text.patch`（11 个**文本**文件：`.github/workflows/build-22g100.yml`、xnu pset-guard 补丁、`pack-opd2404-22G100.py` v4 header 修复、`board.toml`、`metal` 小修等；不含厂商二进制）。应用：`git apply patches/caihong-22g100-text.patch`。
- 云端自编内核（GitHub Actions `build-22g100.yml`，`macos-26-intel`，`workflow_dispatch` `stage=full`）产出：
  - `release-22G100/kernel.macho`（xnu-11417.140.69 + 板级补丁，DEVELOPMENT 配置）、`boot.img`、`payload.img`、`payload.json`、`kernel.json`、`root.header`、`data-22G100.dbr`、`gpuaddon.bin`、`trustcache.bundle`；
  - `metal-arm64e-ios18.6/out/NativeAdrenoMetal.bundle`、`hal-22G100/ShengAudio.driver`、`unixnu-out/.../root-policies.bin`、`sensor-registry.bin` 等。
  - ⚠️ 公开仓库不含 15 个厂商 `firmware/` 输入与 IPSW；要跑 CI，请在你自己的构建 fork/仓库放好输入（勿提交到公开仓库），或本地执行 `scripts/build-opd2404-22G100.py`。
- 把自编内核装进可启动 boot：用你构建的 `kernel.macho` 替换 payload 里的 `EFI/UniXNU/Payloads/kernel.macho`（即更新 `author-ramdisk-fat.img` 中该文件，再按 §6 走第 4/5 步），保留 full-envelope `kernel.macho.vroot`、`[[driver]]`、FV 注入与 8 GB DTB。具体打包关系参考上游 `board/device/scripts/`。
- 自编内核验证尚未上机；性能优化建议从内核效率项（DEVELOPMENT→RELEASE、降诊断日志）与合成器效率项（见 `docs/PERF-BASELINE-2027-01-01.md`）切入。

---

## 12. 复现 Checklist

```
[ ] 1. 按 README §3 从自己的 OPD2404 提取 15 个 firmware 输入并跑 python3 scripts/check-device-prep.py --strict-hash
[ ] 2. 自备合法获取的 iPad_Pro_M4_18.6.2_22G100_Restore.ipsw，按 README §4.0–§4.1 打补丁并构建 userdata（首次 fastboot flash unixnu）
[ ] 3. 按 README §4.2 本地或你自己的 CI 构建 kernel/gpuaddon/payload（release-22G100/*）
[ ] 4. 按 README §4.3 / 本手册 §6 五步构建 boot-ufswake-vroot-v2.img（及 boot-resetdata-v2.img）
[ ] 5. fastboot boot boot-ufswake-vroot-v2.img → 菜单(5s 自动第 1 项) → 白苹果 → 锁屏（熔断一次/非熔断设备均可）
[ ] 6. 首次正常使用：设置/Safari/Wi-Fi（含 5G）/切语言/重启后数据保留
[ ] 7. 若出现 errno 92 / corrupt container 症状：boot-resetdata-v2.img 一次后再换回主镜像（§5）
[ ] 8. 性能数据：连 USB 抓 syslog，跑上游 report-opd2404-22G100.py，对照 PERF-BASELINE 指标做 A/B
```
