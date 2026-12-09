# -*- coding: utf-8 -*-
# 时间: 2026-12
"""Black-box device labels shared by the exporter and legacy library cells."""
import pya

TEXT_LAYER = pya.LayerInfo(10, 0)


def insert_device_label(cell, body):
    layout = cell.layout()
    label = cell.name + " (black box)"
    if not _insert_basic_text(cell, body, layout.dbu, label):
        _insert_fallback_text(cell, layout.layer(TEXT_LAYER), body, layout.dbu, label)


def _basic_text_mag(target_box, dbu, label_text):
    """按黑盒区域估算 Basic TEXT 放大倍数，并给文字边界留出余量。"""

    width_um = max(0.001, abs(target_box.width()) * dbu)
    height_um = max(0.001, abs(target_box.height()) * dbu)
    char_count = max(1, len(label_text))
    by_height = height_um * 0.45 / 0.7
    by_width = width_um / (char_count * 0.75)
    return max(0.02, min(by_height, by_width))


def _insert_basic_text(cell, target_box, dbu, label_text):
    """优先插入 Basic 库 TEXT PCell，使黑盒文字显示为 Basic layout object。"""

    layout = cell.layout()
    try:
        text_cell = layout.create_cell(
            "TEXT",
            "Basic",
            {
                "text": label_text,
                "layer": TEXT_LAYER,
                "mag": _basic_text_mag(target_box, dbu, label_text),
            },
        )
    except Exception:
        text_cell = None
    if text_cell is None:
        return False

    bbox = text_cell.bbox()
    if bbox.empty():
        return False

    cx = (target_box.left + target_box.right) // 2
    cy = (target_box.bottom + target_box.top) // 2
    text_cx = (bbox.left + bbox.right) // 2
    text_cy = (bbox.bottom + bbox.top) // 2
    cell.insert(
        pya.CellInstArray(
            text_cell.cell_index(),
            pya.Trans(pya.Trans.R0, cx - text_cx, cy - text_cy),
        )
    )
    return True


def _insert_fallback_text(cell, text_index, target_box, dbu, label_text):
    """Basic 库不可用时退回 primitive Text，保证黑盒包仍可生成。"""

    cx = (target_box.left + target_box.right) // 2
    cy = (target_box.bottom + target_box.top) // 2
    text = pya.Text(label_text, pya.Trans(pya.Trans.R0, cx, cy))
    shape = cell.shapes(text_index).insert(text)
    shape.text_halign = 1
    shape.text_valign = 1
    shape.text_dsize = _basic_text_mag(target_box, dbu, label_text) * 0.7
