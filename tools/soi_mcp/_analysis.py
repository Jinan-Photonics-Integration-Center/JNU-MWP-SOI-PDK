# -*- coding: utf-8 -*-
# 时间: 2026-12

"""在 KLayout 批处理进程中分析磁盘上的 GDS，不保存输入版图。"""

from collections import Counter
import math
import re

import pya

from JNU_MWP_tools.actions import drc
from JNU_MWP_tools.core import waveguide_length as lengths


def _box(rect):
    return [rect.left, rect.bottom, rect.right, rect.top]


def _preview(directory, layout, cell, box_um, layers, width, height):
    # 默认隐藏识别层及文字；可显式选择 PinRec、DevRec 和其他工艺层。
    colors = {"1/0": 0x56DCDC, "2/0": 0x83A2FF, "1/10": 0xFF5577,
              "68/0": 0x54728A, "998/0": 0x7568C5, "11/0": 0xFFC65B,
              "12/0": 0xFF834B, "13/0": 0xFFB8AD, "201/0": 0x92D573}
    view = pya.LayoutView()
    index = view.show_layout(layout, False)
    view.select_cell(cell.cell_index(), index)
    view.max_hier()
    view.add_missing_layers()
    view.set_config("background-color", "#0d1929")
    view.set_config("grid-visible", "false")
    view.set_config("text-visible", "true" if layers and "10/0" in layers else "false")
    view.commit_config()
    visible = {}
    bounds = pya.DBox()
    for node in view.each_layer():
        key = f"{node.source_layer}/{node.source_datatype}"
        enabled = key in layers if layers is not None else key not in {"1/10", "1/99", "68/0", "10/0"}
        layer_index = layout.find_layer(node.source_layer, node.source_datatype)
        rect = cell.dbbox_per_layer(layer_index) if layer_index is not None else pya.DBox()
        node.visible = enabled and not rect.empty()
        if not node.visible:
            continue
        color = colors.get(key, node.fill_color)
        node.fill_color = node.frame_color = color
        node.dither_pattern = 0
        visible[key] = f"#{color & 0xffffff:06x}"
        bounds += rect
    if layers is not None and set(layers) - visible.keys():
        raise ValueError(f"Layers missing or empty in {cell.name}: {sorted(set(layers) - visible.keys())}")
    if not visible:
        raise ValueError("No visible geometry. Specify layers such as ['1/0'].")
    if box_um is not None:
        x1, y1, x2, y2 = box_um
        if x1 >= x2 or y1 >= y2:
            raise ValueError("box_um requires left < right and bottom < top.")
        target = pya.DBox(*box_um)
        if not bounds.overlaps(target):
            raise ValueError("box_um is outside the visible layout bounds.")
    else:
        margin = max(bounds.width(), bounds.height(), layout.dbu) * 0.04
        target = bounds.enlarged(margin, margin)
    # 按输出宽高比补足视野，返回像素坐标对应的实际范围。
    pitch = max(target.width() / width, target.height() / height)
    center = target.center()
    target = pya.DBox(center.x - width * pitch / 2, center.y - height * pitch / 2,
                      center.x + width * pitch / 2, center.y + height * pitch / 2)
    path = directory / "preview.png"
    view.save_image_with_options(str(path), width, height, 1, 2, 0, target, False)
    return {"box_um": _box(target), "layer_colors": visible, "width": width, "height": height}


def _section(cell, kind):
    """读取实际长度标注。Bump 只标了增量，需要加上两端口中心间的距离。"""
    pattern = {
        "straight": r"Straight_Waveguide W=([\d.]+) L=([\d.]+)",
        "s_bend": r"S_Bend type=\S+ width=([\d.]+)um .* length=([\d.]+)um",
        "bump": r"dL = ([\d.]+) um",
    }[kind]
    layer = cell.layout().find_layer(10, 0)
    matches = []
    if layer is not None:
        for shape in cell.shapes(layer).each():
            if shape.is_text():
                match = re.fullmatch(pattern, shape.text.string)
                if match:
                    matches.append(tuple(map(float, match.groups())))
    if len(matches) != 1:
        raise ValueError(f"Missing or ambiguous length: {cell.name}")
    if kind == "bump":
        layer = cell.layout().find_layer(1, 10)
        pins = [s.path for s in cell.shapes(layer).each() if s.is_path()] if layer is not None else []
        if len(pins) != 2 or pins[0].width != pins[1].width:
            raise ValueError(f"Missing or inconsistent Bump ports: {cell.name}")
        dbu = cell.layout().dbu
        a, b = (p.bbox().center() for p in pins)
        width = pins[0].width * dbu
        length = math.hypot(a.x - b.x, a.y - b.y) * dbu + matches[0][0]
    else:
        width, length = matches[0]
    if min(width, length) <= 0:
        raise ValueError(f"Invalid dimensions: {cell.name}")
    return width, length


def _measure(layout, cell, max_details, selected=None):
    totals = Counter()
    ignored = Counter()
    details = []
    count = rows = known_bends = unknown_bends = 0
    excluded = 0.0

    def visit(parent, inst, scale, copies):
        nonlocal count, rows, excluded, known_bends, unknown_bends
        child = inst.cell
        copies *= inst.na * inst.nb if inst.is_regular_array() else 1
        local_scale = abs(inst.cplx_trans.mag)
        name = re.sub(r"^(?:<defunct>)?(?:JNULib(?:_Pcell)?\.)?(?:Pcell_)?", "", child.basic_name())
        section = {"Straight_Waveguide": "straight", "S_Bend": "s_bend",
                   "Waveguide_Bump": "bump"}.get(re.split(r"[($]", name)[0])
        kind = section or lengths._spiral_kind(child) or lengths._waveguide_kind(child)
        if section:
            scale *= local_scale
            w, length = _section(child, section)
            parts, bends = {w: length}, 0 if section == "straight" else None
        elif kind:
            # 菜单算法已计入当前实例缩放。这里只再乘祖先缩放，阵列总数按完整层级统计。
            obj = pya.ObjectInstPath()
            obj.top, obj.cv_index = parent.cell_index(), 0
            obj.append_path(pya.InstElement(inst, -1, -1) if inst.is_regular_array() else pya.InstElement(inst))
            try:
                item = lengths.describe_selected_length_objects([obj], 0)[0]
            except lengths.WaveguideLengthError as error:
                raise ValueError(f"{child.name}: {error.reason}") from error
            parts, bends = item["length_by_width_um"], item["bend_count"]
            excluded += item["excluded_taper_length_um"] * scale * copies
        else:
            if child.child_instances() == 0:
                ignored[child.name] += copies
            for sub in child.each_inst():
                visit(child, sub, scale * local_scale, copies)
            return
        for w, value in parts.items():
            totals[round(w * scale, 12) if w is not None else None] += value * scale * copies
        if bends is None:
            unknown_bends += copies
        else:
            known_bends += bends * copies
        count += copies
        rows += 1
        if len(details) < max_details:
            length = math.fsum(parts.values()) * scale
            details.append({"cell": child.name, "kind": kind, "copies": copies,
                            "length_um": round(length, 9), "total_length_um": round(length * copies, 9),
                            "bends_per_copy": bends})

    if selected is not None:
        for inst in selected:
            before = count
            visit(cell, inst, 1.0, 1)
            if count == before:
                raise ValueError(f"No recognized waveguides in selected instance: {inst.cell.name}")
    else:
        root = layout.create_cell(layout.unique_cell_name("__measure__"))
        visit(root, root.insert(pya.CellInstArray(cell.cell_index(), pya.Trans())), 1.0, 1)
    if not count:
        raise ValueError("No recognized JNU waveguide length data. Flattened polygons are not measured.")
    return {"total_length_um": round(math.fsum(totals.values()), 9), "copies": count,
            "known_bends": known_bends, "copies_without_bend_count": unknown_bends,
            "by_width": [{"width_um": w, "length_um": round(value, 9)} for w, value in totals.items()],
            "excluded_composite_taper_um": round(excluded, 9), "details": details,
            "details_truncated": rows > len(details), "excluded_leaf_count": sum(ignored.values()),
            "excluded_leaf_examples": dict(ignored.most_common(20))}


def _marker_box(item):
    for value in item.each_value():
        for kind in ("edge_pair", "polygon", "box", "edge", "path"):
            if getattr(value, "is_" + kind)():
                shape = getattr(value, kind)()
                return _box(shape if kind == "box" else shape.bbox())
    return None


def _run_drc(directory, gds, cell, max_markers):
    report = directory / "report.lyrdb"
    # 输入文件、单元名与报告名进入原生 DSL 的字符串字面量，禁止插值和换行。
    for value in (gds, cell.name, str(report)):
        if re.search(r"#[{@$]|[\r\n\x00]", value):
            raise ValueError("Unsupported DRC path or cell name.")
    if "\\" in cell.name:
        raise ValueError("Backslashes in DRC cell names are unsupported.")
    code = drc.build_drc_text(drc.load_persisted_drc_code(), gds, cell.name, report)
    macro = directory / "check.lydrc"
    macro.write_text(drc.build_drc_macro_xml(code), encoding="utf-8")
    if pya.Macro(str(macro)).run() != 0 or not report.is_file():
        raise RuntimeError("Native JNU DRC failed to create a report.")
    db = pya.ReportDatabase()
    db.load(str(report))
    categories = list(db.each_category())
    if db.top_cell_name != cell.name or not categories:
        raise RuntimeError("DRC report has no rule categories or a mismatched top cell.")
    samples = []
    counts = {}
    for category in categories:
        if not category.num_items():
            continue
        counts[category.name()] = category.num_items()
        if len(samples) >= max_markers:
            continue
        for item in db.each_item_per_category(category.rdb_id()):
            samples.append({"rule": category.name(), "description": category.description,
                            "cell": db.cell_by_id(item.cell_id()).name(), "bbox_um": _marker_box(item)})
            if len(samples) >= max_markers:
                break
    return {"rules": str(drc.drc_macro_path()), "drc_run": True, "passed": db.num_items() == 0,
            "marker_count": db.num_items(), "by_rule": counts, "markers": samples,
            "markers_truncated": db.num_items() > len(samples)}


def analyze(directory, tool, gds, cell, **kwargs):
    layout = pya.Layout()
    layout.read(gds)
    tops = list(layout.top_cells())
    if not cell and len(tops) != 1:
        raise ValueError(f"Specify cell. Top cells: {[c.name for c in tops[:30]]}")
    target = layout.cell(cell) if cell else tops[0]
    if target is None or target.is_empty():
        raise ValueError(f"Missing or empty cell: {cell}")
    # LayoutView 接管版图所有权，视图销毁前先复制返回值所需的元数据。
    info = {"gds": gds, "cell": target.name, "dbu": layout.dbu}
    if tool == "preview_layout":
        result = _preview(directory, layout, target, **kwargs)
    elif tool == "measure_waveguide_length":
        result = _measure(layout, target, **kwargs)
    else:
        result = _run_drc(directory, gds, target, **kwargs)
    return dict(result, **info)
