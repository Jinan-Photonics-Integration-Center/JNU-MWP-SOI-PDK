# -*- coding: utf-8 -*-
# 时间: 2026-12
"""在公开器件库注册无光端口的固定工艺标记。坐标单位为 µm，原点为外框中心。"""

import pya


def _label(cell, description, x, y, height):
    """两行原生 Text 放在 Si 上方空白区，避免改变标记外框。"""
    layout = cell.layout()
    labels = cell.shapes(layout.layer(10, 0))
    for line, offset in ((cell.name, height), (description, -height)):
        text = pya.DText(line, x, y + offset)
        text.halign = pya.Text.HAlignCenter
        text.valign = pya.Text.VAlignCenter
        text.size = height
        labels.insert(text.to_itype(layout.dbu))


def register_fixed_markers(layout):
    si = layout.layer(1, 0)
    marker = layout.create_cell("Edge_coupler_maker")
    _label(marker, "Edge coupler alignment", -22, 65, 1.8)
    edge = marker.shapes(si)
    edge.insert(pya.DBox(-3, -75, 3, 75).to_itype(layout.dbu))
    bracket = [(12, -55), (12, -51), (36, -51), (36, 51),
               (12, 51), (12, 55), (40, 55), (40, -55)]
    for side in (-1, 1):
        edge.insert(pya.DPolygon([pya.DPoint(side * x, y) for x, y in bracket]).to_itype(layout.dbu))
        for x, h in ((10, 25), (15, 15), (20, 25), (25, 15), (30, 25)):
            edge.insert(pya.DBox(side * x - 1, -h, side * x + 1, h).to_itype(layout.dbu))

    # 原版横臂中心高于外框中心 2.131 µm。保留此偏移以及单一多边形。
    low, high = -27.869, 32.131
    cross = [(-50, -150), (-50, low), (-300, low), (-300, high),
             (-50, high), (-50, 150), (50, 150), (50, high),
             (300, high), (300, low), (50, low), (50, -150)]
    dicing = layout.create_cell("Dicing_maker")
    _label(dicing, "Dice along the long edge", -175, 94, 10)
    dicing.shapes(si).insert(pya.DPolygon([pya.DPoint(x, y) for x, y in cross]).to_itype(layout.dbu))
