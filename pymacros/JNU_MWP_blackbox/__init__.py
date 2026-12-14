# $autorun
# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

# JNULib_BlackBox 黑盒器件库初始化脚本。
# 直接加载已验收的黑盒 GDS，保留 BlackBox 主体、Si 端口直段及 PinRec。

import os
import sys

import pya


# KLayout 启动宏时不一定包含当前目录，这里显式加入黑盒目录和 pymacros 目录。
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PYMACROS_DIR = os.path.dirname(SCRIPT_DIR)
for directory in (SCRIPT_DIR, PYMACROS_DIR):
    if directory not in sys.path:
        sys.path.insert(0, directory)

from JNU_MWP_tools.core.component_libraries import register_fixed, remove_libraries

BLACKBOX_GDS_DIR = os.path.join(PYMACROS_DIR, "JNU_MWP_blackbox_gds")


def _directory_has_gds(directory):
    """判断目录中是否存在 GDS 文件。"""
    if not os.path.isdir(directory):
        return False
    return any(filename.lower().endswith(".gds") for filename in os.listdir(directory))


def _active_gds_dir():
    """只加载预生成黑盒，避免运行时从白盒误导出内部结构。"""
    return BLACKBOX_GDS_DIR if _directory_has_gds(BLACKBOX_GDS_DIR) else None


remove_libraries(("JNULib_BlackBox", "JNULib_BlackBox_v1.1", "JNULib_BlackBox_v1.0"))
register_fixed(_active_gds_dir(), blackbox=True)
