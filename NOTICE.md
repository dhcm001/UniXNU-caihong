# NOTICE / Third-Party Licenses

本仓库是一个 **downstream（下游）构建工程**，基于以下上游工作。仓库内新增的原创文件（`tools/*`、`ufswake.c`、`docs/*` 与 `README.md` 中新写的内容等）采用 **MITNC-1.1**（见 `LICENSE`）；**上游 UniXNU 及其派生/补丁部分仍遵循其原有许可证**，不因本仓库的 `LICENSE` 而改变。

## 上游项目

- **UniXNU / UniXNU-caihong（OPD2404 iPadOS 18.6.2 22G100 移植）**
  - 仓库：`https://github.com/Sponge10124/UniXNU-caihong`（基线 commit `d383e17`，分支 `main` / `ipados-18.6.2`）
  - 许可证：**BSD-2-Clause-Patent**（`Copyright (c) 2026, UniXNU contributors`，全文见上游仓库 `LICENSE`）
  - 更上游：`https://github.com/UniXNU/UniXNU`
  - 说明：`patches/caihong-22g100-text.patch` 中的改动是针对上述上游源码的补丁（派生作品），应用后仍受 BSD-2-Clause-Patent 约束，须保留原版权与许可证声明。
- **NativeMetal / NativeAdrenoMetal（Adreno 740/750 Metal 驱动）**
  - 位于上游仓库 `metal/NativeMetal-fuxi/`；其依赖的 Mesa（freedreno/NIR/IR3 编译器库）为 **MIT** 许可证，Rust 依赖按其各自许可证（MIT/Apache-2.0 等）。本仓库**不包含**其源码或编译产物。
- **TianoCompress / EDK2 工具链**
  - EDK2 及其工具为 **BSD-2-Clause-Patent**；本仓库不附带 `TianoCompress.exe`，请按 README 从 EDK2 或上游仓库获取。
- **Apple IPSW / iPadOS 18.6.2 (22G100)**
  - 属 Apple 版权素材，**不在本仓库内分发**。使用者须自行从 Apple 合法获取，并仅用于个人设备研究。

## 本仓库不包含的内容

本仓库**不包含**任何 Apple 版权/签名素材（IPSW、userdata 镜像、编译后的 `kernel.macho`、`boot.img`、`kernel.macho.vroot`、`trustcache`、`scratch-data.img`、Apple 固件），也不包含 Qualcomm/OnePlus/Novatek 等厂商固件与设备树二进制。README 仅说明如何从**你自己的设备/合法来源**准备这些输入并在本地构建。

## 许可证适用

- 你新增/原创的部分：**MITNC-1.1**（`LICENSE`，source-available，非 OSI 开源；对 Excluded Party 不授权）。
- 上游派生部分（上游仓库文件及 `patches/` 补丁）：**BSD-2-Clause-Patent**（保留上游版权与许可声明）。
- 第三方组件（Mesa 等）：按其各自许可证。
