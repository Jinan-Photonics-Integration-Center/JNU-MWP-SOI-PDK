# -*- coding: utf-8 -*-
# 时间: 2026-12
"""用公开 95/5 黑盒验证静态 GDS 标签样式兼容性和端口保护。"""
from pathlib import Path
import sys

import pya

macros = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(macros))
from JNU_MWP_tools.actions.replace_blackboxes import _matches_static


def main():
    library = pya.Layout()
    library.read(str(macros / "JNU_MWP_blackbox_gds/1550_95-5_splitter.gds"))
    reference = library.top_cell()
    layout = pya.Layout()
    layout.dbu = library.dbu
    device = layout.create_cell(reference.name)
    device.copy_tree(reference)
    for shape in device.shapes(layout.layer(1, 10)).each(pya.Shapes.STexts):
        text = shape.text
        text.halign = pya.Text.HAlignLeft
        text.valign = pya.Text.VAlignTop
        shape.text = text
    labels = device.shapes(layout.layer(10, 0))
    for shape in labels.each(pya.Shapes.STexts):
        shape.text_size = 0
    assert _matches_static(device, reference, layout.dbu)

    label = next(s for s in labels.each(pya.Shapes.STexts) if s.text.string == "95%")
    original = label.text
    for changed in (pya.Text("5%", original.trans),
                    pya.Text("95%", pya.Trans(1, 0) * original.trans)):
        label.text = changed
        assert not _matches_static(device, reference, layout.dbu)
    label.text = original
    pin = next(device.shapes(layout.layer(1, 10)).each(pya.Shapes.SPaths))
    pin.path = pin.path.transformed(pya.Trans(1, 0))
    assert not _matches_static(device, reference, layout.dbu)


if __name__ == "__main__":
    main()
