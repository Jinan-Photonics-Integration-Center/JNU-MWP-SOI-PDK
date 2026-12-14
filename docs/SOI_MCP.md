# JNU SOI 本地 MCP

Codex 通过标准输入输出调用本机服务。每次请求启动独立的 KLayout 批处理进程，不读取当前窗口中的未保存版图。普通 KLayout 用户无需安装 MCP。

## 在 Windows 上接入 Codex

在 PDK 仓库根目录打开 PowerShell。以下示例使用 Python 3.12、MCP SDK 1.27.2 和已安装的 Codex CLI。请将 `$klayout` 改为实际的 KLayout 程序路径，并选择有写入权限的输出目录。

```powershell
$python = (Get-Command python).Source
$klayout = 'D:\KLayout\klayout_app.exe'
$server = (Resolve-Path .\tools\soi_mcp\server.py).Path
$dest = Join-Path $HOME 'KLayout\outputs\JNU_SOI_MCP'
& $python -m pip install "mcp==1.27.2"
codex mcp add jnu_soi -- $python -X utf8 $server --klayout $klayout --output-dir $dest
codex mcp get jnu_soi
```

在新的 Codex 会话中试用以下指令。

> 使用 jnu_soi 查询两个波段的黑盒 PBS，按端口名列出坐标、朝向和宽度。只查询，不生成文件。

> 用 jnu_soi 生成 SOI_MCP_DEMO。放置两段长 30 µm、宽 0.5 µm 的直波导，起点分别为 (0, 0) 和 (150, 60)。从第一段 opt2 到第二段 opt1，经 (80, 0) 和 (80, 60) 走线，使用半径 20 µm 的 Bezier 弯曲。返回 GDS 路径。

移除注册可运行 `codex mcp remove jnu_soi`，已生成的文件将保留。

## 工具

| 工具 | 输入与结果 |
| --- | --- |
| `list_components` | 按注册库名 `library` 和器件名片段 `query` 筛选。留空时列出所有可用分类及短名。 |
| `get_component_info` | 传入 `library`、`name` 和可选 `parameters`。返回可编辑参数、默认值、选项、局部端口和包含标注层的外包框。 |
| `build_layout` | 传入文件基名 `output_name` 和按顺序执行的 `operations`。可指定 `top` 和 `dbu`，默认值为 `TOP` 和 0.001 µm。返回 GDS 路径及放置器件在顶层的端口。 |

默认提供 `JNULib_Pcell`、`JNULib_BlackBox_1310` 和 `JNULib_BlackBox_1550`。黑盒只用于占位。已安装授权白盒库的用户可在注册命令末尾加上 `--whiteboxes`，允许使用 `JNULib_1310` 和 `JNULib_1550`。启用后 GDS 可含私有器件几何。客户端可将工具返回的元数据发给模型，分享文件前请核对授权范围。

## 绘图约定

- 坐标为 `[x, y]`，长度单位为 µm。`place` 使用唯一 `id`、库名 `library`、器件短名 `name` 和位置 `at`。可指定 `parameters`、`mirror` 和逆时针角度 `rotation`（0、90、180、270）。关键尺寸建议显式填写。
- `connect` 的 `start` 和 `end` 使用 `[实例 ID, 端口名]`，`via` 只含中间曼哈顿拐点。端口必须等宽，首尾段须沿端口向外。`waveguide` 直接指定完整 `points` 和 `width`。
- 支持 Circular、Bezier 和 Euler。前两者使用 `radius`，Euler 使用 `euler_rmax` 和 `euler_rmin`。弯曲空间不足会拒绝绘制。服务不执行自动避障、自动插入 Taper 或 DRC。
- `output_name` 使用 1 至 100 个英文字母、数字、下划线或连字符，不含路径、版本号和扩展名。服务在指定目录依次保存 `名称_v1.gds`、`名称_v2.gds` 等文件。每次创建独立版图并重读检查顶层。

## 开发回归

系统 Python 另需 `klayout` 包以独立重读文件。测试使用临时输出目录。

```powershell
& $python -m pip install klayout
& $python -X utf8 .\pymacros\JNU_MWP_tools\tests\verify_soi_mcp.py --klayout $klayout
```
