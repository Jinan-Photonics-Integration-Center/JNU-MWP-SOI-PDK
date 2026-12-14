# -*- coding: utf-8 -*-
# 时间: 2026-12
"""在独立 KLayout -z -e 会话中检查分类显示、跨波段替换与公告。"""

from pathlib import Path
import tempfile

import pya

from JNU_MWP_tools.actions import startup_update
from JNU_MWP_tools.actions.replace_blackboxes import replace_in_view
from JNU_MWP_tools.core.component_libraries import BLACK, WHITE, DUAL_NAME


def check_groups(window):
    cv = window.create_layout("JNU_MWP_SOI_PDK", 1)
    layout = cv.layout()
    top = layout.create_cell("GROUP_TEST")
    cv.cell = top
    view = window.current_view()
    auth = pya.Library.library_by_name(WHITE["1550"]) is not None
    boxes = {band: pya.Library.library_by_name(lib).layout() for band, lib in BLACK.items()}
    common = set.intersection(*({c.name for c in ly.top_cells()} for ly in boxes.values()))
    assert len(common - {DUAL_NAME}) == 7 and "PBS" in common and DUAL_NAME in common
    expected = {}
    for short in sorted(common):
        for band, name in BLACK.items():
            cell = layout.create_cell(short, name)
            y = len(expected) * 300000
            top.insert(pya.CellInstArray(cell.cell_index(), pya.Trans(0, y)))
            expected[y] = (band, short)

    # 等待 KLayout 重建两个选择框及其标签。
    for _ in range(3):
        pya.QApplication.processEvents()
    selectors = [w for w in pya.QApplication.allWidgets()
                 if w.objectName in ("library_selection", "lib_cbx") and w.inherits("QComboBox")]
    assert selectors
    for combo in selectors:
        labels = [combo.itemText(i) for i in range(combo.count) if combo.itemText(i).startswith("JNULib")]
        assert len(set(labels)) == (5 if auth else 3), labels
        assert all(s.startswith("JNULib - ") for s in labels), labels
        assert sum("Pcell components" in s for s in labels) == 1, labels

    if auth:
        assert replace_in_view(view) == len(expected)
    else:
        try:
            replace_in_view(view)
        except ValueError as error:
            assert "authorized" in str(error)
        else:
            raise AssertionError("Public installation must refuse replacement")
    for inst in top.each_inst():
        band, short = expected[inst.trans.disp.y]
        assert inst.cell.basic_name() == short
        assert inst.cell.library().name() == (WHITE if auth else BLACK)[band]
    if auth:
        for band, ly in boxes.items():
            static = layout.create_cell("PBS$" + band)
            static.copy_tree(ly.cell("PBS"))
            top.insert(pya.CellInstArray(static, pya.Trans()))
            assert replace_in_view(view) == 1
            assert next(static.each_inst()).cell.library().name() == WHITE[band]


def check_notice(window):
    factory = startup_update._library_notice
    calls = []

    def dialog(parent, chinese):
        box = factory(parent, chinese)
        box.setAttribute(pya.Qt.WA_DontShowOnScreen, True)
        timer = pya.QTimer(box)
        timer.setSingleShot(True)
        box.checkBox.checked = bool(calls)
        calls.append(chinese)
        timer.timeout(box.accept)
        timer.start(20)
        return box

    with tempfile.TemporaryDirectory() as home:
        startup_update._library_notice = dialog
        try:
            for _ in range(3):
                startup_update._show_library_notice(window, Path(home))
            assert len(calls) == 2
        finally:
            startup_update._library_notice = factory


if __name__ == "__main__":
    main_window = pya.Application.instance().main_window()
    check_groups(main_window)
    check_notice(main_window)
    print("PASS: library labels, band-specific replacement and notice preference")
