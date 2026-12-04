# -*- coding: utf-8 -*-
# 时间: 2026-12

"""验证热移相器的默认值、自定义几何、光端口和 GDS 重读。"""

from pathlib import Path
import sys
import tempfile

import pya

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import JNULib


def check(cell, layout, heater_l, heater_w, contact_l, contact_w, wg_w):
    end = heater_l + 2 * contact_l
    contacts = list(cell.shapes(layout.layer(12, 0)).each())
    assert len(contacts) == 2 and all(shape.is_path() for shape in contacts)
    left, right = sorted((s.path for s in contacts), key=lambda path: path.bbox().left)
    assert [(p.x, p.y) for p in left.each_point()] == [(contact_l, 0), (0, 0)]
    assert [(p.x, p.y) for p in right.each_point()] == [(end - contact_l, 0), (end, 0)]
    expected = pya.Region(pya.Box(contact_l, -(heater_w // 2),
                                  end - contact_l, heater_w - heater_w // 2))
    for path in (left, right):
        assert (path.width, path.bgn_ext, path.end_ext, path.round) == (contact_w, 0, 0, False)
        expected.insert(path.polygon())
    m1 = pya.Region(cell.begin_shapes_rec(layout.layer(11, 0)))
    assert m1.merged().count() == 1 and (m1 ^ expected).is_empty()
    wg = pya.Box(0, -(wg_w // 2), end, wg_w - wg_w // 2)
    assert (pya.Region(cell.begin_shapes_rec(layout.layer(1, 0))) ^ pya.Region(wg)).is_empty()
    pins = list(cell.shapes(layout.layer(1, 10)).each())
    assert {s.text.string: s.text.x for s in pins if s.is_text()} == {"opt1": 0, "opt2": end}
    assert [s.path.width for s in pins if s.is_path()] == [wg_w, wg_w]
    assert cell.bbox(layout.layer(68, 0)).contains(m1.bbox().p1)
    assert cell.bbox(layout.layer(68, 0)).contains(m1.bbox().p2)


def main():
    name = "Pcell_Thermo_Optic_Phase_Shifter"
    for params, sizes in [
        ({}, (100000, 3000, 15000, 10000, 500)),
        (dict(heater_length=75, heater_width=2.4, contact_length=18,
              contact_width=12.001, wg_width=0.8), (75000, 2400, 18000, 12001, 800)),
    ]:
        layout = pya.Layout()
        layout.dbu = 0.001
        top = layout.create_cell("TOP")
        child = layout.create_cell(name, "JNULib", params)
        top.insert(pya.CellInstArray(child.cell_index(), pya.Trans()))
        check(child, layout, *sizes)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "phase.gds"
            layout.write(str(path))
            reopened = pya.Layout()
            reopened.read(str(path))
            check(next(reopened.top_cell().each_inst()).cell, reopened, *sizes)
    print("PASS: thermal phase shifter geometry, contacts and GDS reload", flush=True)


if __name__ == "__main__":
    main()
