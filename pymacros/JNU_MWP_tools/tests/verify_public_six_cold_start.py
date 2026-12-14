# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

"""在隔离 KLayout GUI 冷启动后核验授权白盒与语言标签。"""

import json
import os
from pathlib import Path
import traceback

import pya


def _probe():
    assert pya.Technology.has_technology("JNU_MWP_SOI_PDK")
    assert pya.Library.library_by_name("EBeam") is None, "隔离环境意外加载 EBeam"
    white = pya.Library.library_by_name("JNULib_Pcell")
    from JNU_MWP_tools.core.pdk_identity import PDK_VERSION
    black = pya.Library.library_by_name("JNULib_BlackBox_1550")
    assert white and black, "公开器件库未自动加载"
    assert PDK_VERSION in white.description and PDK_VERSION in black.description

    fixed_names = (
        "1550_crossing4", "1310_350nm_TE_temminator", "1550_500nm_TE_terminator",
        "1310_Ybranch", "1550_Ybranch", "1550_PR_TM0-to-TE0", "1550_PR_50/50_TE0-to-TM0_TE-input",
    )
    for old_name in ("ebeam_crossing4", "ebeam_terminator_te1310",
                     "ebeam_terminator_te1550", "ebeam_y_1310", "ebeam_y_1550"):
        assert white.layout().cell(old_name) is None and black.layout().cell(old_name) is None
    assert len(black.layout().top_cells()) == 26
    assert len(pya.Library.library_by_name("JNULib_BlackBox_1310").layout().top_cells()) == 11
    assert black.layout().cell("PR_TM0_TE0") is None
    assert not list(black.layout().pcell_names())
    assert black.layout().cell("Waveguide_Bump") is None
    authorized = os.environ.get("JNU_EXPECT_WHITEBOX") == "1"
    for name in fixed_names:
        band, short = name.split("_", 1)
        fixed = pya.Library.library_by_name("JNULib_" + band)
        assert bool(fixed and fixed.layout().cell(short)) == authorized, name
        target = pya.Layout()
        cell = target.create_cell(short, "JNULib_BlackBox_" + band)
        assert cell and not cell.bbox(target.layer(1, 0)).empty(), name
        if authorized:
            source = target.create_cell(short, "JNULib_" + band)
        else:
            source = None
        if source is not None:
            assert not source.bbox(target.layer(1, 0)).empty(), name

    assert "Waveguide_Bump" in set(white.layout().pcell_names())
    target = pya.Layout()
    bump = target.create_cell("Waveguide_Bump", "JNULib_Pcell", {"delta_length": 0.2})
    assert bump.is_pcell_variant()
    assert not bump.bbox(target.layer(1, 0)).empty()

    declaration = white.layout().pcell_declaration("Waveguide_Bump")
    labels = {parameter.name: parameter.description for parameter in declaration.get_parameters()}
    chinese = os.environ.get("JNU_SIX_EXPECT_ZH") == "1"
    assert labels["delta_length"] == ("增量长度" if chinese else "Incremental length")
    assert labels["radius"] == ("有效弯曲半径" if chinese else "Effective bend radius")
    assert labels["max_theta"] == ("最大弯曲角度" if chinese else "Maximum angle")
    result = {"whitebox": list(fixed_names) + ["Waveguide_Bump"] if authorized
              else ["Waveguide_Bump"],
              "blackbox_count": 36,
              "language": "zh_CN" if chinese else "en", "ebeam_installed": False}
    Path(os.environ["JNU_SIX_REPORT"]).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("JNU_SIX_COLD_START_OK")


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
