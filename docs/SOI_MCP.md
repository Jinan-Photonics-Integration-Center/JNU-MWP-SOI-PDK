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
| `inspect_layout` | 查看直接实例、变换后的端口、局部路径和图层计数。 |
| `edit_layout` | 指定 `gds`、`output_name`、`operations` 和可选的 `cell`，对副本执行绘图与处理操作。 |
| `compare_waveguide_lengths` | 根据 `group_a` 和 `group_b` 的实例编号比较两组长度和弯曲数。 |
| `preview_layout` | 用 KLayout 渲染指定单元、区域和图层。返回 PNG、实际视野和图层颜色。 |
| `measure_waveguide_length` | 按层级汇总已识别的波导中心线，返回总长、分宽度统计、实例明细和未计入的叶子单元示例。 |
| `run_drc` | 运行 PDK 已保存的原生规则，返回各类标记数量、位置和完整的 KLayout `.lyrdb` 报告。 |

默认提供 `JNULib_Pcell`、`JNULib_BlackBox_1310` 和 `JNULib_BlackBox_1550`。黑盒只用于占位。已安装授权白盒库的用户可在注册命令末尾加上 `--whiteboxes`，允许使用 `JNULib_1310` 和 `JNULib_1550`。启用后 GDS 可含私有器件几何。客户端可将工具返回的元数据发给模型，分享文件前请核对授权范围。

## 绘图约定

- 坐标为 `[x, y]`，长度单位为 µm。`place` 使用唯一 `id`、库名 `library`、器件短名 `name` 和位置 `at`。可指定 `parameters`、`mirror` 和逆时针角度 `rotation`（0、90、180、270）。关键尺寸建议显式填写。
- `connect` 的 `start` 和 `end` 使用 `[实例 ID, 端口名]`，`via` 只含中间曼哈顿拐点。端口必须等宽，首尾段须沿端口向外。`waveguide` 直接指定完整 `points` 和 `width`。
- 支持 Circular、Bezier 和 Euler。前两者使用 `radius`，Euler 使用 `euler_rmax` 和 `euler_rmin`。弯曲空间不足会拒绝绘制。`build_layout` 不自动避障或插入 Taper。出图后单独调用 `run_drc` 检查。
- `output_name` 使用 1 至 100 个英文字母、数字、下划线或连字符，不含路径、版本号和扩展名。服务在指定目录依次保存 `名称_v1.gds`、`名称_v2.gds` 等文件。每次创建独立版图并重读检查顶层。

## 复用版图与菜单操作

`build_layout` 新建，`edit_layout` 读取已有 GDS，二者使用同一份 `operations`。均只发布带递增版本号的副本。操作按数组顺序执行，任何一步失败都不会发布半成品。安装、语言设置、重载和规则编辑仍在 KLayout 中完成。

1. 编辑前用 `inspect_layout` 查看目标单元。直接实例为 `i0`、`i1` 等，直接 Path 为 `p0`、`p1` 等。编号仅对同一文件版本和单元有效。保存后重新查询。使用 `offset` 和 `limit` 分页，`pin_layer` 可指定识别层。
2. 选择实例时核对名称、端口及坐标。编辑子单元定义会改变其全部引用。多顶层时显式指定 `cell`。跨版图导入同样受允许目录限制。
3. 输出后按层预览、检查端口和金属网络，再运行 `run_drc`。默认不修改已连线器件的邻接波导，不自动避障。几何 DRC 不能代替逐路光电连通性检查。

| 操作名 | 参数及使用场景 |
| --- | --- |
| `transform` | 指定 `instance`。先按 X 轴镜像，再绕 `pivot` 逆时针旋转，最后按 `offset` 平移。支点默认为实例原点。指定新 `copy_id` 时保留原实例。 |
| `array` | 指定单个 `instance`、`columns`、`rows`、父坐标系的 `column_step` 与 `row_step`。端口名形如 `opt1[0,2]`，列、行从零起。超过 1000 个元素的阵列只提供尺寸信息。 |
| `set_pitch` | 依次对齐独立实例的原点或同名 `pin`，如 127 µm 光栅阵列。指定 `axis`、有符号 `pitch`，可选首个坐标 `first`。另一轴保持不变。 |
| `place_cell` / `import_cell` | 按 `cell`、`id`、`at` 放置本地单元或从另一个 `gds` 复制层级。DBU 须一致。重名时读取结果中的实际单元名，重复放置用 `place_cell`。 |
| `replace_instance` | 给出 `instance`、`library`、`name` 和 `parameters`。仅替换单个非阵列实例，要求替换前后的光口名称、位置、朝向及宽度相同。 |
| `box` / `polygon` / `path` | 指定 `layer` 和 `points`，矩形填两个对角点。Path 还要指定 `width`，可指定 `path_id` 供后续转换。 |
| `path_to_waveguide` / `waveguide_to_path` | 转换指定 `path_id`，可传 `layer`、`width`、`snap_to_pins`、`pin_layer` 和新的 `points`。反向转换用 `instance` 和新 `path_id`，默认输出至 1/99。两步可在一次编辑中完成局部重布线。 |
| `connect_cells` / `snap` | 给出 `first` 和 `second`，可指定 `first_pin` 和 `second_pin`。自动选择相向等宽光口，共线生成直波导，错位生成 S 弯。吸附用 `moving` 列表和 `fixed`，只平移，保持组内位置。 |
| `route_bundle` | `channels` 中逐路填写 `start`、`end`，可加 `via`。在 Si 层不填拐点时用菜单的直连或 S 弯参数。指定拐点后使用所选弯曲类型。不能重复使用端口。 |
| `pad_array` / `metal_route` | 焊盘以 `first` 为首个中心，按 `axis`、`count`、`pitch` 排列，`size`、`opening` 分别为 M2 与居中开窗的宽高。正交金属路径用 `points`、`width` 和 `layer`（11/0 或 12/0）。只检查基本尺寸和同一排焊盘的净距。 |
| `text` / `numerical_text_array` | 原生文字指定 `text`、`at`、`layer`、`size`。编号阵列用 `values`、`at`、`spacing`、`direction` 与 `magnification`，原点为阵列左下角。 |
| `make_pins` / `cell_block` | 通过 `sides` 选择 L、R、T、B 边生成端口。覆盖框用 `scope` 选择 current 或 children，`margin` 指定 202/0 外扩量。 |
| `replace_blackboxes` | 对整个副本使用菜单相同的波段与几何匹配。仅在已安装授权白盒并显式启用 `--whiteboxes` 时可用。检查 `remaining_blackbox_cells`。 |
| `layer_exclude` | 必须放在最后。只导出指定单元展平后的图形。用 `keep` 列出图层，如 `["1/0","99/*","202/0"]`。可选 `paths_to_polygons` 将 Si 路径转多边形，`merge` 合并同层重叠图形。 |

### 光栅耦合器间距与多路连接

以下为 `build_layout` 请求示例。板上已有器件时先查询实例编号，再通过 `edit_layout` 调整。对已有连线，须单独恢复和重绘相关路径。

```json
{
  "output_name": "fiber_pitch",
  "operations": [
    {"op":"place","id":"g0","library":"JNULib_BlackBox_1550","name":"TE_grating_coupler_70nm-etch"},
    {"op":"transform","instance":"g0","copy_id":"g1","offset":[0,100]},
    {"op":"set_pitch","instances":["g0","g1"],"axis":"y","first":0,"pitch":127,"pin":"opt1"}
  ]
}
```

延时线可用 `waveguide` 或 `path_to_waveguide` 的 `composite` 参数，例如 `{"bend_width":0.5,"taper_length":20,"transition_length":2}`。外层 `width` 是直段宽度，`start_width_role`、`end_width_role` 可选 straight 或 bend。空间不足时返回线段序号、可用长度和所需长度，不会静默降低半径。

可用 `compare_waveguide_lengths` 比较两组直接实例，如 `{"gds":"delay_v1.gds","group_a":["i0","i1"],"group_b":["i2"]}`。只传目标支路，阵列按全部副本计数。结果包含分宽度小计、已知弯曲数与缺少弯曲信息的副本数。几何长度差换算为时间延迟还需相应模式的群折射率。

## 分析已保存的版图

版图分析工具都接受 `gds` 和可选的 `cell`。可直接传入 `build_layout` 返回的路径，或使用相对 `--output-dir` 的文件名。默认检查唯一顶层及其子层级。有多个顶层时指定单元名。指定子单元后，坐标以该单元为基准。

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
