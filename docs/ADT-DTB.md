# ADT（kernel.macho.adt）与 live DTB 的提取 / 构建 / 脱敏

**为什么必须用自己设备的数据**：opd2404 有 8 GB 与 16 GB 两种内存版本，作者仓库自带的 `caihong.dtb` 是 16 GB 参考机的树；`live-recovery-fdt.dtb` 必须是**本机 8 GB 实时树**（1,130,021 B）。ADT（`kernel.macho.adt`）里的 `serial-number`、`mlb-serial-number`、`unique-chip-id`、Wi‑Fi/蓝牙 MAC、`syscfg-v2-data` 是设备身份字段——本包已把它们换成等长占位值，开发者应使用自己的值（或脱敏占位）。

## A. 提取 live DTB（OrangeFox recovery 下，最可靠）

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

## B. 提取 / 查看 / 构建 `kernel.macho.adt`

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
> 说明：通用机型字段（`MH5P4` / `A3461` / `CH/A` / `iPad16,5` 等）保留未改；`images/` 中的两份公开镜像由这些脱敏输入按 §6 重建（大小与私有版一致，仅 ADT/DTB 内容不同），未再单独做真机冒烟——若你的设备首次启动异常，先按本节用自己的 ADT / DTB 走一遍 §6 重建。

---
