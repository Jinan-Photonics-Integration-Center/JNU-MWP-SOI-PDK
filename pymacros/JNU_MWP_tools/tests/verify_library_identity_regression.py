# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

"""验证 JNU 器件库的注册身份不随发行版本变化。"""

from pathlib import Path
import sys

import pya


PYMACROS_DIR = Path(__file__).resolve().parents[2]
if str(PYMACROS_DIR) not in sys.path:
    sys.path.insert(0, str(PYMACROS_DIR))

import JNULib  # noqa: E402,F401
import JNULib_BlackBox  # noqa: E402,F401


from tempfile import TemporaryDirectory

from JNU_MWP_tools.core.component_libraries import BLACK, WHITE, DUAL_NAME, PCELL_LIBRARY
from JNU_MWP_tools.core.pdk_identity import PDK_VERSION, TECHNOLOGY_NAME


def main():
    names = [pya.Library.library_by_id(i).name() for i in pya.Library.library_ids()]
    expected = {PCELL_LIBRARY, *BLACK.values()}
    if set(names).intersection(WHITE.values()):
        expected.update(WHITE.values())
    assert sorted(n for n in names if n.startswith("JNULib")) == sorted(expected)
    ly = pya.Layout()
    top = ly.create_cell("TEST")
    placed = {}
    for name in sorted(expected):
        lib = pya.Library.library_by_name(name)
        assert PDK_VERSION in lib.description and TECHNOLOGY_NAME in lib.description
        pcells = set(lib.layout().pcell_names())
        if name == PCELL_LIBRARY:
            devices = sorted(pcells)
            assert len(devices) == 10 and "Taper" in devices
            markers = {c.name for c in lib.layout().top_cells() if not c.is_pcell_variant()}
            assert markers == {"Edge_coupler_maker", "Dicing_maker"}
            devices.extend(sorted(markers))
        else:
            devices = [c.name for c in lib.layout().top_cells()]
            assert len(devices) == (26 if name.endswith("_1550") else 11)
            assert DUAL_NAME in devices and "PBS" in devices
        for short in devices:
            assert not short.startswith(("Pcell_", "1310_", "1550_"))
            cell = ly.create_cell(short, name, {}) if short in pcells else ly.create_cell(short, name)
            assert cell and not cell.bbox().empty(), (name, short)
            if name == PCELL_LIBRARY and short not in pcells:
                assert not cell.is_pcell_variant()
                assert cell.bbox() == cell.bbox(ly.layer(1, 0))
                assert cell.bbox(ly.layer(1, 10)).empty()
                labels = [s.text.string for s in cell.shapes(ly.layer(10, 0)).each() if s.is_text()]
                assert len(labels) == 2 and short in labels
            y = len(placed) * 300000
            top.insert(pya.CellInstArray(cell.cell_index(), pya.Trans(0, y)))
            placed[y] = (name, short)
    with TemporaryDirectory() as folder:
        path = str(Path(folder) / "groups.gds")
        ly.write(path)
        reopened = pya.Layout()
        reopened.read(path)
        actual = {i.trans.disp.y: (i.cell.library().name(), i.cell.basic_name())
                  for i in reopened.cell("TEST").each_inst()}
        assert actual == placed
    print("PASS", len(expected), "libraries,", len(placed), "placements")


if __name__ == "__main__":
    main()
