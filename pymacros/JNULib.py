# $autorun
# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

# JNULib KLayout 器件库加载器。
# 从指定 GDS 目录加载固定版图单元（fixed_gds 器件），
# 并注册供用户直接放置的参数化 PCell。工具内部使用的波导 PCell
# 由 Path to Waveguide 在当前版图中按需注册，不进入公开器件列表。

import os        # 路径和文件操作
import sys       # 模块搜索路径管理

import pya       # KLayout Python API


# KLayout 启动宏时不一定把当前文件夹加入 sys.path，
# 因此手动加入路径，保证可以导入同目录下的 PCell 文件。
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from JNU_MWP_tools.core.fixed_gds import fixed_gds_directory
from JNU_MWP_tools.core.component_libraries import PCELL_LIBRARY, register_fixed, remove_libraries
from JNU_MWP_tools.core.pdk_identity import PDK_VERSION, TECHNOLOGY_NAME

GDS_DIR = fixed_gds_directory(SCRIPT_DIR)

from JNU_MWP_pcells.fixed_markers import register_fixed_markers
from JNU_MWP_pcells import (
    Bend90deg,
    MicroringDoubleBus,
    PaperclipSpiral,
    PaperclipSpiralWithCompositeWaveguide,
    SBendWaveguide,
    StraightWaveguide,
    ThermoOpticPhaseShifter,
    ArchimedeanSpiral,
    Taper,
    WaveguideBump,
)
from JNU_MWP_tools.core.ebeam_library_bridge import register_ebeam_libraries_for_jnu
from JNU_MWP_tools.core.ui_language import localize_pcell_declaration
from JNU_MWP_tools.core import taper_defaults


class ParametricLibrary(pya.Library):
    """公开 PCell 和固定工艺标记，无需授权白盒。"""

    def __init__(self):
        self.description = f"{PDK_VERSION}, Pcell components [Technology {TECHNOLOGY_NAME}]"
        ly = self.layout()
        register_fixed_markers(ly)
        for name, factory in (
            ("Bend_90deg", Bend90deg),
            ("Microring_DoubleBus", MicroringDoubleBus),
            ("Archimedean_Spiral", ArchimedeanSpiral),
            ("Paperclip_Spiral", PaperclipSpiral),
            ("Paperclip_Spiral_with_Composite_Waveguide", PaperclipSpiralWithCompositeWaveguide),
            ("Taper", lambda: Taper(use_last_parameters=True)),
            ("S_Bend", SBendWaveguide),
            ("Straight_Waveguide", StraightWaveguide),
            ("Thermo_Optic_Phase_Shifter", ThermoOpticPhaseShifter),
            ("Waveguide_Bump", WaveguideBump),
        ):
            ly.register_pcell(name, localize_pcell_declaration(factory()))


remove_libraries(("JNULib", "JNULib_v1.1", "JNULib_v1.0"))
ParametricLibrary().register(PCELL_LIBRARY)
register_fixed(GDS_DIR if os.path.isdir(GDS_DIR) else None, blackbox=False)
taper_defaults.install()

# EBeam PDK 已加载时，为 JNU Technology 注册同名器件库视图。该视图只改变
# Library 面板按 Technology 的筛选结果，不会修改 EBeam 的原库、PCell 或图层定义。
try:
    register_ebeam_libraries_for_jnu()
except Exception as error:
    print("%s: EBeam library bridge skipped: %s" % (PCELL_LIBRARY, error))
