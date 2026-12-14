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

> 在刚才生成的 GDS 上，用 jnu_soi 预览硅层，按宽度汇总波导长度，再运行原生 DRC。返回预览图、分项长度、各类标记数量和完整报告路径。如有标记，放大第一个标记附近的 Si 和 PinRec。

移除注册可运行 `codex mcp remove jnu_soi`，已生成的文件将保留。

## 工具

| 工具 | 输入与结果 |
| --- | --- |
| `list_components` | 按注册库名 `library` 和器件名片段 `query` 筛选。留空时列出所有可用分类及短名。 |
| `get_component_info` | 传入 `library`、`name` 和可选 `parameters`。返回可编辑参数、默认值、选项、局部端口和包含标注层的外包框。 |
| `build_layout` | 传入文件基名 `output_name` 和按顺序执行的 `operations`。可指定 `top` 和 `dbu`，默认值为 `TOP` 和 0.001 µm。返回 GDS 路径及放置器件在顶层的端口。 |
| `preview_layout` | 用 KLayout 渲染指定单元、区域和图层。返回 PNG、实际视野和图层颜色。 |
| `measure_waveguide_length` | 按层级汇总已识别的波导中心线，返回总长、分宽度统计、实例明细和未计入的叶子单元示例。 |
| `run_drc` | 运行 PDK 已保存的原生规则，返回各类标记数量、位置和完整的 KLayout `.lyrdb` 报告。 |

默认提供 `JNULib_Pcell`、`JNULib_BlackBox_1310` 和 `JNULib_BlackBox_1550`。黑盒只用于占位。已安装授权白盒库的用户可在注册命令末尾加上 `--whiteboxes`，允许使用 `JNULib_1310` 和 `JNULib_1550`。启用后 GDS 可含私有器件几何。客户端可将工具返回的元数据发给模型，分享文件前请核对授权范围。

## 绘图约定

- 坐标为 `[x, y]`，长度单位为 µm。`place` 使用唯一 `id`、库名 `library`、器件短名 `name` 和位置 `at`。可指定 `parameters`、`mirror` 和逆时针角度 `rotation`（0、90、180、270）。关键尺寸建议显式填写。
- `connect` 的 `start` 和 `end` 使用 `[实例 ID, 端口名]`，`via` 只含中间曼哈顿拐点。端口必须等宽，首尾段须沿端口向外。`waveguide` 直接指定完整 `points` 和 `width`。
- 支持 Circular、Bezier 和 Euler。前两者使用 `radius`，Euler 使用 `euler_rmax` 和 `euler_rmin`。弯曲空间不足会拒绝绘制。`build_layout` 不自动避障或插入 Taper。出图后单独调用 `run_drc` 检查。
- `output_name` 使用 1 至 100 个英文字母、数字、下划线或连字符，不含路径、版本号和扩展名。服务在指定目录依次保存 `名称_v1.gds`、`名称_v2.gds` 等文件。每次创建独立版图并重读检查顶层。

## 分析已保存的版图

三个分析工具都接受 `gds` 和可选的 `cell`。可直接传入 `build_layout` 返回的路径，或使用相对 `--output-dir` 的文件名。默认检查唯一顶层及其子层级。有多个顶层时指定单元名。指定子单元后，坐标以该单元为基准。

默认只允许读取输出目录及其子目录内的 GDS。若要分析现有项目，可在服务注册命令末尾追加 `--input-dir "D:\Project\Layouts"`，并用绝对路径指定文件。可重复指定多个目录。服务不会写回输入 GDS。图片和报告按版本保存在输出目录。

### 预览

例如调用 `preview_layout`，传入 `{"gds":"SOI_MCP_DEMO_v1.gds","layers":["1/0","1/10"],"box_um":[-2,-2,2,2],"width":800,"height":600}`。

默认显示物理层和黑盒，隐藏 PinRec、DevRec、恢复路径和文字层。`box_um` 按左、下、右、上填写，单位为 µm。工具按图片宽高比扩展视野，默认输出 1400 × 800 像素。`inline` 默认为 `true`，图像会随结果返回客户端。对含私有几何的文件，使用 `inline:false` 仅在本地保存 PNG，客户端仍能看到路径、图层和范围等信息。

### 波导长度

`measure_waveguide_length` 汇总所选单元下所有可识别实例的几何中心线长度，包含不同分支、重复放置、阵列和放大倍数。不能把总和直接当作单条光路的长度或光程。支持普通波导、复合宽度波导、独立直波导、S 弯、Bump、90° 弯、普通回形针和阿基米德螺旋。

独立 Taper 和未识别器件不计入总长，复合波导中的渐变段单列为 `excluded_composite_taper_um`。若包含复合宽度螺旋、关键长度标注缺失或没有可识别波导，工具会报错。不会从展平的硅层多边形推断长度。`max_details` 默认返回前 50 条明细，设为 0 可只取汇总。

### 原生 DRC

`run_drc` 直接执行安装目录中的 `drc/JNU_MWP_DRC.lydrc`。每次使用当前保存的规则。只有报告成功加载且标记数为零时，`passed` 才是 `true`。包括警告在内的所有标记都进入 `marker_count` 和 `by_rule`。默认返回前 20 个标记及其 `bbox_um`，可通过 `max_markers` 调整。明细上限不影响报告或总数。

在 KLayout 的 Marker Browser 中可打开 `report` 指向的完整报告。复查局部时，按标记外包框向四周留出余量，并将结果传给 `preview_layout` 的 `box_um`。零标记仅表示该单元通过当前启用的规则，无法验证黑盒内部几何。

## 开发回归

系统 Python 另需 `klayout` 包以独立重读文件。测试使用临时输出目录。

```powershell
& $python -m pip install klayout
& $python -X utf8 .\pymacros\JNU_MWP_tools\tests\verify_soi_mcp.py --klayout $klayout
```
