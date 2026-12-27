# -*- coding: utf-8 -*-
# 时间: 2026-12
"""在当前版图中按库身份或静态黑盒几何匹配固定器件。"""
import re

import pya

from JNU_MWP_tools.core.blackbox_label import insert_device_label
from JNU_MWP_tools.core.component_libraries import BLACK, WHITE, OPTICAL_SWITCHES, fixed_targets, source_name
from JNU_MWP_tools.core.public_ebeam_cells import RENAMED_FIXED_CELLS

TITLE = "黑盒替换为白盒 / Replace Blackboxes with Whiteboxes"


def _static_target(cell, blackboxes, dbu):
    """静态副本丢失库身份后，通过几何和端口匹配确定唯一源器件。"""
    name = re.sub(r"\$\d+$", "", cell.name)
    targets = fixed_targets(name) or [(band, name) for band in blackboxes]
    matches = {}
    for band, short in targets:
        if band not in blackboxes:
            continue
        ref = blackboxes[band].layout().cell(short)
        if ref is None or not ref.is_top():
            continue
        legacy = name if name in RENAMED_FIXED_CELLS else None
        if _matches_static(cell, ref, dbu, legacy, source_name(band, short)):
            matches.setdefault(source_name(band, short), (band, short))
    if len(matches) > 1:
        raise ValueError("无法唯一确定波段 / Ambiguous blackbox: " + cell.name)
    return next(iter(matches.values()), None)


def _isolated(cell, dbu):
    """在目标网格上比较器件，忽略版图中与该器件无关的层。"""
    layout = pya.Layout()
    layout.dbu = dbu
    root = layout.create_cell("DEVICE")
    root.copy_tree(cell)
    for layer in layout.layer_indices():
        info = layout.get_info(layer)
        if root.bbox_per_layer(layer).empty():
            layout.delete_layer(layer)
        elif (info.layer, info.datatype) in ((1, 10), (10, 0)):
            # GDS 往返可能重写标签字号和对齐方式。仅在比较副本中归一化，
            # 保留文字内容、锚点、旋转镜像，以及同层的端口 Path 和字形多边形。
            for cell in layout.each_cell():
                for shape in list(cell.shapes(layer).each(pya.Shapes.STexts)):
                    text = shape.text
                    text.size = 0
                    text.halign = pya.Text.NoHAlign
                    text.valign = pya.Text.NoVAlign
                    shape.text = text
    return layout


def _matches_static(cell, reference, dbu, legacy_name=None, device_name=None):
    a = _isolated(cell, dbu)
    b = _isolated(reference, dbu)
    # 旧光开关只用深槽确定外框。仅在旧副本完全没有 201/0 时忽略参考副本的深槽。
    if device_name in OPTICAL_SWITCHES and a.find_layer(201, 0) is None:
        layer = b.find_layer(201, 0)
        if layer is not None:
            b.delete_layer(layer)
    if legacy_name:
        # 只在比较副本中恢复旧 PR 的中心字形，库中只注册正式器件。
        root = b.top_cell()
        root.prune_subcells(-1)
        labels = root.shapes(b.layer(10, 0))
        for shape in list(labels.each(pya.Shapes.STexts)):
            if shape.text.string.endswith(" (black box)"):
                shape.delete()
        root.name = legacy_name
        insert_device_label(root, root.bbox_per_layer(b.layer(998, 0)))
        root.name = "DEVICE"
    diff = pya.LayoutDiff
    flags = diff.SmartCellMapping | diff.NoLayerNames | diff.BoxesAsPolygons | diff.NoTextDetails
    return diff().compare(a.top_cell(), b.top_cell(), flags)


def replace_in_view(view):
    if view is None or not view.active_cellview().is_valid() or not view.is_editable():
        raise ValueError("请先打开可编辑的版图。 / Open a layout in edit mode.")
    return replace_in_layout(view.active_cellview().layout(), view)


def replace_in_layout(layout, view=None):
    """Batch callers discard the unsaved layout on failure; GUI callers use undo."""
    blackboxes = {band: lib for band, name in BLACK.items()
                  if (lib := pya.Library.library_by_name(name)) is not None}
    if not blackboxes:
        raise ValueError("黑盒库尚未加载，请重启 KLayout。 / Restart KLayout to load the library.")
    whites = {band: pya.Library.library_by_name(name) for band, name in WHITE.items()}
    if not any(getattr(lib, "loaded_whiteboxes", ()) for lib in whites.values() if lib):
        raise ValueError("请先安装授权白盒器件库，再重载 PDK。 / Install the authorized whitebox library and reload the PDK.")
    by_id = {lib.id(): band for band, lib in blackboxes.items()}
    marker = layout.find_layer(998, 0)
    plan = []
    missing = set()
    for cell in layout.each_cell():
        instances = []
        if cell.is_library_cell() and cell.library().id() in by_id:
            band = by_id[cell.library().id()]
            ref = blackboxes[band].layout().cell(cell.library_cell_index())
            if not ref.is_top():
                continue
            short = ref.name
            instances = [parent.child_inst() for parent in cell.each_parent_inst()
                         if not layout.cell(parent.parent_cell_index()).is_proxy()]
            if not instances:
                continue
        elif not cell.is_proxy() and marker is not None and not cell.shapes(marker).is_empty():
            target = _static_target(cell, blackboxes, layout.dbu)
            if target is None:
                continue
            band, short = target
        else:
            continue
        white = whites[band]
        source = white.layout().cell(short) if white else None
        name = source_name(band, short)
        if source is None or short not in white.loaded_whiteboxes:
            missing.add(name)
            continue
        if (not instances and cell.is_locked()) or any(i.parent_cell.is_locked() for i in instances):
            raise ValueError("器件或父单元已锁定 / Locked cell: " + name)
        plan.append((cell, instances, white, source))
    if missing:
        raise ValueError("缺少以下器件的授权白盒，已取消替换 / Missing whiteboxes:\n" + "\n".join(sorted(missing)))
    if not plan:
        return 0
    if view is not None:
        view.transaction(TITLE)
    changed = False
    try:
        for cell, instances, library, source in plan:
            target = layout.add_lib_cell(library, source.cell_index())
            changed = True
            if instances:
                for inst in instances:
                    inst.cell_index = target
            else:
                # 静态 GDS 保留原单元名及全部父级引用，包括直接打开的顶层器件。
                cell.prune_subcells(-1)
                cell.clear()
                cell.insert(pya.CellInstArray(target, pya.Trans()))
        for cell, instances, _, _ in plan:
            if instances and cell.is_top():
                layout.prune_cell(cell.cell_index(), -1)
    except Exception:
        if view is None:
            raise
        view.commit()
        if changed:
            pya.Application.instance().main_window().cm_undo()
        raise
    if view is not None:
        view.commit()
    return len(plan)


def replace_blackboxes():
    try:
        count = replace_in_view(pya.Application.instance().main_window().current_view())
    except (RuntimeError, ValueError) as error:
        pya.MessageBox.warning(TITLE, str(error), pya.MessageBox.Ok)
        return
    message = ("已替换 %d 个黑盒单元定义。 / Replaced %d blackbox cell definitions." % (count, count)
               if count else "当前版图未找到匹配的黑盒器件。 / No matching blackboxes in this layout.")
    pya.MessageBox.info(TITLE, message, pya.MessageBox.Ok)
