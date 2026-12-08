# $autorun
# -*- coding: utf-8 -*-
# 时间: 2026-12
"""在 V1.13 用户升级后的首次启动中加载新版器件库、菜单并迁移旧联接。"""
from pathlib import Path
import sys

import pya


def _finish_old_installation():
    legacy = Path(__file__).resolve().parents[1]
    home = Path(pya.Application.instance().application_data_path())
    target = home / "salt/JNU_MWP_PDK"
    if target.resolve() != legacy:
        return
    repository = legacy.parents[1]
    macros = repository / "pymacros"
    if str(macros) not in sys.path:
        sys.path.insert(0, str(macros))
    from JNU_MWP_tools.actions.install_pdk import _link_directory

    # KLayout 本次已扫描旧目录，先加载正式入口，再让后续启动直接扫描包根。
    pya.Macro(str(macros / "__init__.py")).run()
    pya.Macro(str(macros / "JNU_MWP_PDK_Menu.lym")).run()
    _link_directory(repository, target)


_finish_old_installation()
