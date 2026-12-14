# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

"""仅安装黑盒交付包时，核验五个新增固定 cell 的冷启动可用性。"""

import json
import os
from pathlib import Path
import traceback

import pya


def _probe():
    assert pya.Technology.has_technology("JNU_MWP_SOI_PDK")
    assert pya.Library.library_by_name("EBeam") is None
    assert pya.Library.library_by_name("JNULib_Pcell") is None
    from JNU_MWP_tools.core.pdk_identity import PDK_VERSION
    black = pya.Library.library_by_name("JNULib_BlackBox_1550")
    assert black is not None and PDK_VERSION in black.description
    assert black.layout().cell("PR_TM0_TE0") is None
    assert not list(black.layout().pcell_names())
    names = {
        "1550_crossing4", "1310_350nm_TE_temminator", "1550_500nm_TE_terminator",
        "1310_Ybranch", "1550_Ybranch", "1550_PR_TM0-to-TE0", "1550_PR_50/50_TE0-to-TM0_TE-input",
    }
    for old_name in ("ebeam_crossing4", "ebeam_terminator_te1310",
                     "ebeam_terminator_te1550", "ebeam_y_1310", "ebeam_y_1550"):
        assert black.layout().cell(old_name) is None
    assert len(black.layout().top_cells()) == 26
    assert len(pya.Library.library_by_name("JNULib_BlackBox_1310").layout().top_cells()) == 11
    assert black.layout().cell("Waveguide_Bump") is None
    for name in names:
        band, short = name.split("_", 1)
        layout = pya.Layout()
        cell = layout.create_cell(short, "JNULib_BlackBox_" + band)
        assert cell and not cell.is_pcell_variant()
        assert not cell.bbox(layout.layer(1, 0)).empty()
    Path(os.environ["JNU_BLACKBOX_COLD_REPORT"]).write_text(
        json.dumps({"count": 36, "new_devices": sorted(names), "ebeam_installed": False},
                   indent=2), encoding="utf-8")
    print("JNU_BLACKBOX_COLD_START_OK")


def _finish():
    try:
        _probe()
    except Exception:
        traceback.print_exc()
        pya.Application.instance().exit(1)
    else:
        pya.Application.instance().exit(0)


pya.Application.instance().main_window().create_layout("JNU_MWP_SOI_PDK", 1)
_timer = pya.QTimer()
_timer.setSingleShot(True)
_timer.timeout(_finish)
_timer.start(200)
