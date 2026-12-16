<p align="right">
  <a href="README.md"><img src="docs/assets/readme/lang-zh-active.svg" alt="简体中文（当前）" height="30"></a>
  <a href="README.en.md"><img src="docs/assets/readme/lang-en.svg" alt="English" height="30"></a>
</p>

<p align="center"><img src="docs/assets/readme/jinan-university-logo.png" alt="暨南大学校徽与校名" width="340"></p>

# JNU-MWP-SOI-PDK

**当前版本 V1.17**

暨南大学光子集成研究中心的 KLayout 硅光 PDK，提供 `JNU_MWP_SOI_PDK` Technology、参数化器件、分波段的固定器件库、波导工具和 DRC。顶部功能菜单显示 `JNU_MWP_SOI_PDK V1.17`。公开仓库可独立使用 10 类 PCell、2 个固定标记与 36 个固定黑盒；36 份固定白盒 GDS 由独立器件库授权安装。

**[技术手册 V1.10（2026-11-16）](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK/releases/tag/handbook-v1.10-20261116)** · **[更新说明与日期](CHANGELOG.md)**

## 器件库与旧版图

在 Library 中查看 **JNULib** 后面的波段和类型。1550nm 有 26 个器件，1310nm 有 11 个。带 **black-box** 的是公开黑盒，授权安装后还会显示两个白盒分类。双波段边缘耦合器在两组中共享同一份 GDS。选择 **JNULib** 中的 **Pcell components** 可放置 10 类参数化器件和两个固定标记 `Edge_coupler_maker`、`Dicing_maker`。

器件名已去掉波段和 Pcell 前缀。例如两个波段都有 `PBS`，1310nm 有四个光端口，1550nm 有三个。请按波段选择。

**升级前请备份版图。** 旧库引用可能出现 Defunct 或丢失。建议用 AI Agent 在副本中迁移器件，逐项检查端口、连接及版图完整性。启动公告可勾选“本次更新不再提示”。

<a id="克隆仓库安装windows"></a><a id="git-clone-installation-windows"></a>
## 安装与更新

### Windows：拖入 KLayout 安装

首次安装需要 KLayout 和 [Git](https://git-scm.com/downloads)。

1. **[下载安装宏 Install_JNU_PDK.lym](https://github.com/Jerry-behappy/JNU-MWP-SOI-PDK/releases/download/installer-macro/Install_JNU_PDK.lym)**。
2. 将 `.lym` 拖入平时使用的 KLayout，在 **Macro Development** 中选择 **Install JNU PDK**，点击绿色 **Run**，再点击“安装”。
3. 完成后重启 KLayout，选择 `JNU_MWP_SOI_PDK` Technology，并确认顶部菜单及两个器件库已出现。

安装宏从正在运行的 KLayout 读取用户配置目录，克隆默认分支并建立目录联接，不要求 KLayout 与源码在同一盘。也可使用下方 AI 提示词安装。

如果直接克隆到 KLayout 用户目录的 `salt/JNU-MWP-SOI-PDK`，重启即可加载。旧安装若在更新后找不到技术或菜单，请在克隆根目录运行 `.\Install_Cloned_PDK.ps1 -KLayoutHome "你的 KLayout 用户目录"`，修复原目录联接后重启。

### 用 AI 代理安装或更新

把下面的文字复制给**能够访问本机文件并执行命令**的 AI 代理。让它先检查现有安装，保留其他 PDK、私有 GDS 和本地改动。

**安装提示词**

> 请在我平时使用的 KLayout 中安装 https://github.com/Jerry-behappy/JNU-MWP-SOI-PDK 。确认实际使用的 KLayout 用户目录，通过 Git 克隆和目录联接安装；保留现有 PDK、私有 GDS 和本地修改。完成后重启并检查技术、器件库和功能菜单。

**更新提示词**

> 请更新我当前 KLayout 安装的 JNU-MWP-SOI-PDK。找到实际使用的 Git 克隆，仅对当前分支做安全的快进更新；保留本地修改和私有 GDS。更新后检查器件库与菜单，并说明是否需要重启。

<a id="更新与白盒-gds"></a><a id="updates-and-whitebox-gds"></a>
### 更新、语言与白盒

- `main` 安装版每次启动会后台检查 GitHub 更新；发现新版可点击弹窗中的“立即更新”，也可使用 **JNU_MWP_SOI_PDK V1.17 → Check for PDK Updates**。开发分支不自动提示更新；完成更新后重启 KLayout。
- 获授权后使用 **JNU_MWP_SOI_PDK V1.17 → Install / Update Whitebox Library**，从独立 [JNU-MWP-SOI-Library](https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-Library) 安装 36 份固定白盒；公开 PDK 仓库不包含白盒 GDS。

## 功能与使用说明

可选安装[本地 MCP 服务](docs/SOI_MCP.md)，让 Codex 查询器件、按端口连线、生成和预览 GDS、计算波导长度并运行 KLayout 原生 DRC。

**点击下方任意功能框，进入[详细使用说明](docs/USER_GUIDE.md#中文使用说明)的对应章节。** 以下菜单路径以默认 English 界面为例；切换为简体中文后，菜单名称会随之翻译。

<table>
  <tr><th colspan="2">JNU-MWP-SOI-PDK · 功能框图</th></tr>
  <tr>
    <td width="50%"><a href="docs/USER_GUIDE.md#zh-devices"><img src="docs/assets/features/devices-zh.svg" width="520" alt="器件库与参数化设计"></a></td>
    <td width="50%"><a href="docs/USER_GUIDE.md#zh-waveguides"><img src="docs/assets/features/waveguides-zh.svg" width="520" alt="波导设计"></a></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/USER_GUIDE.md#zh-connections"><img src="docs/assets/features/connections-zh.svg" width="520" alt="器件连接与对齐"></a></td>
    <td width="50%"><a href="docs/USER_GUIDE.md#zh-layout-tools"><img src="docs/assets/features/layout-zh.svg" width="520" alt="版图辅助"></a></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/USER_GUIDE.md#zh-drc"><img src="docs/assets/features/drc-zh.svg" width="520" alt="设计规则检查"></a></td>
    <td width="50%"><a href="docs/USER_GUIDE.md#zh-installation"><img src="docs/assets/features/setup-zh.svg" width="520" alt="安装与维护"></a></td>
  </tr>
</table>

[问题反馈](https://github.com/Jerry-behappy/JNU-MWP-SOI-PDK/issues) · [许可证](LICENSE.md)

本项目参考自 [SiEPIC PDK](https://github.com/SiEPIC/SiEPIC_EBeam_PDK) 与 [SiEPIC-Tools](https://github.com/SiEPIC/SiEPIC-Tools)。
