# -*- coding: utf-8 -*-
# 时间: 2026-12
"""SOI 器件的源名称、波段和 KLayout 库身份。"""

from pathlib import Path

import pya

from JNU_MWP_tools.core.pdk_identity import PDK_VERSION, TECHNOLOGY_NAME
from JNU_MWP_tools.core.public_ebeam_cells import FIXED_CELL_ALIASES, RENAMED_FIXED_CELLS

PCELL_LIBRARY = "JNULib_Pcell"
WHITE = {"1550": "JNULib_1550", "1310": "JNULib_1310"}
BLACK = {"1550": "JNULib_BlackBox_1550", "1310": "JNULib_BlackBox_1310"}
DUAL_SOURCE = "1550_1310_3.2um-MFD_TE_edge_coupler"
DUAL_NAME = "3.2um-MFD_TE_edge_coupler_dual_band"


def fixed_targets(source):
    """从带波长的源 cell 名得到各波段注册项，双波段用同一份源几何。"""
    source = FIXED_CELL_ALIASES.get(source, source)
    if source == DUAL_SOURCE:
        return [(band, DUAL_NAME) for band in WHITE]
    band, _, name = source.partition("_")
    if band in WHITE and name:
        return [(band, name)]
    return []


def source_name(band, name):
    return DUAL_SOURCE if name == DUAL_NAME else band + "_" + name


def resolve_device(library, name):
    """兼容脚本旧的库名与全名组合，禁止按短名猜测波段。"""
    if library == "JNULib" and name.startswith("Pcell_"):
        return PCELL_LIBRARY, name[6:]
    if library in ("JNULib", "JNULib_BlackBox"):
        targets = fixed_targets(name)
        if not targets:
            raise ValueError(f"Specify a wavelength or Pcell_ prefix for {library}/{name}")
        band, short = targets[0]
        return (WHITE if library == "JNULib" else BLACK)[band], short
    return library, name


def remove_libraries(names):
    for lib_id in list(pya.Library.library_ids()):
        lib = pya.Library.library_by_id(lib_id)
        if lib and lib.name() in names:
            lib.delete()


class FixedLibrary(pya.Library):
    def __init__(self, band, blackbox):
        kind = "black-box components" if blackbox else "components"
        self.description = f"{PDK_VERSION}, {band}nm {kind} [Technology {TECHNOLOGY_NAME}]"
        self.layout().dbu = 0.001
        self.loaded_whiteboxes = set()


def register_fixed(directory, *, blackbox):
    """只注册实际存在的波段，完整读入后再替换对应库。"""
    names = BLACK if blackbox else WHITE
    libraries = {}
    files = sorted(path for path in Path(directory).iterdir()
                   if path.is_file() and path.suffix.lower() == ".gds") if directory else []
    stems = {path.stem for path in files}
    for path in files:
        if path.stem.startswith("Pcell_") or path.stem.casefold() == "1550_pr":
            continue
        if path.stem in RENAMED_FIXED_CELLS and (blackbox or RENAMED_FIXED_CELLS[path.stem] in stems):
            continue
        layout = pya.Layout()
        layout.read(str(path))
        if path.stem in FIXED_CELL_ALIASES and not (
                layout.cell(path.stem) or layout.cell(path.stem.replace("×", "*"))):
            raise RuntimeError(f"缺少源 cell：{path}")
        for cell in layout.top_cells():
            if cell.name == "1550_PR" or cell.name.startswith("Pcell_"):
                continue
            if not blackbox and (cell.bbox_per_layer(layout.layer(1, 0)).empty()
                                 or not cell.bbox_per_layer(layout.layer(998, 0)).empty()):
                continue
            targets = fixed_targets(cell.name)
            if not targets:
                print(f"JNU: 缺少波段，跳过 {cell.name}")
            for band, short in targets:
                if band not in libraries:
                    libraries[band] = FixedLibrary(band, blackbox)
                lib = libraries[band]
                dest = lib.layout()
                if dest.cell(short) is not None or cell.bbox().empty():
                    raise RuntimeError(f"器件重名或为空：{names[band]}/{short}")
                dest.create_cell(short).copy_tree(cell)
                if not blackbox:
                    lib.loaded_whiteboxes.add(short)

    for band, name in names.items():
        if band in libraries:
            libraries[band].register(name)
        else:
            remove_libraries((name,))


def install_library_labels():
    """只修改 KLayout 下拉框显示文字，保留库 ID、排序和 GDS 引用。"""
    if not hasattr(pya, "QApplication"):
        return
    for combo in pya.QApplication.allWidgets():
        if combo.objectName not in ("library_selection", "lib_cbx") or not combo.inherits("QComboBox"):
            continue
        model = combo.model
        if model.property("jnuLibraryLabels") == "all-groups":
            continue

        def update(box=combo):
            for row in range(box.count):
                name, sep, detail = box.itemText(row).partition(" - ")
                if sep and name in (PCELL_LIBRARY, *WHITE.values(), *BLACK.values()) and TECHNOLOGY_NAME in detail:
                    box.setItemText(row, "JNULib - " + detail)

        # KLayout 在插行之后才写入显示文本，等本轮列表更新完成再修改。
        timer = pya.QTimer(combo)
        timer.setSingleShot(True)
        timer.timeout(update)

        def refresh(*args, pending=timer):
            pending.start(0)

        model.rowsInserted(refresh)
        model.dataChanged(refresh)
        model.setProperty("jnuLibraryLabels", "all-groups")
        update()
