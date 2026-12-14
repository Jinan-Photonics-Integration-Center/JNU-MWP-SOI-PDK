# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

"""KLayout 启动后独立检查公开 PDK 与已安装的私有白盒。"""

import builtins
from pathlib import Path
import queue
import threading

import pya

from JNU_MWP_tools.actions.install_pdk import probe_main_update, probe_private_update, show_installer
from JNU_MWP_tools.core.ui_language import LANGUAGE_ZH, active_language


_SESSION_KEY = "_jnu_mwp_pdk_startup_update_scheduled"
_ACTIVE_CHECK = None


_NOTICE_ID = "v116-library-names"


def _library_notice(main_window, chinese):
    message = pya.QMessageBox(main_window)
    message.setIcon(pya.QMessageBox.Information)
    message.setWindowTitle("JNU SOI PDK V1.16 器件库更新公告" if chinese
                           else "JNU SOI PDK V1.16 Library Update")
    message.setText("本次更新对器件库进行了重新分类，并调整了器件命名规则。" if chinese
                    else "The component libraries and device names have changed.")
    message.setInformativeText(
        "由于器件名称及所属 Library 发生变化，部分旧版 PDK 版图可能出现器件失效（Defunct）或引用丢失。\n\n"
        "建议提前备份原始版图，并使用 AI Agent 将旧版 PDK 器件替换为新版对应器件。替换完成后，请检查器件连接及版图完整性。"
        if chinese else
        "Older layouts may show Defunct devices or missing references because device and library names have changed.\n\n"
        "Back up the original layout. We recommend using an AI agent to replace old PDK devices with their new equivalents. "
        "Then check connectivity and layout integrity."
    )
    message.setCheckBox(pya.QCheckBox("本次更新不再提示" if chinese else "Do not show this notice again", message))
    message.setStandardButtons(pya.QMessageBox.Ok)
    message.button(pya.QMessageBox.Ok).setText("确定" if chinese else "OK")
    return message


def _show_library_notice(main_window, home):
    """按公告标识记录用户选择，历史标识不影响下一次公告。"""
    acknowledged = Path(home) / ("jnu-notice-" + _NOTICE_ID + ".seen")
    if acknowledged.is_file():
        return
    message = _library_notice(main_window, active_language() == LANGUAGE_ZH)
    try:
        message.exec_()
        if message.checkBox.checked:
            try:
                acknowledged.touch()
            except OSError as error:
                print("JNU PDK: cannot save notice preference:", error)
    finally:
        message.deleteLater()


def _confirm_update(main_window, revisions, mode="update"):
    """只在 GUI 主线程询问；确认后直接启动现有安全更新流程。"""
    chinese = active_language() == LANGUAGE_ZH
    message = pya.QMessageBox(main_window)
    message.setIcon(pya.QMessageBox.Information)
    if mode == "private":
        message.setWindowTitle("JNU 白盒器件库更新" if chinese else "JNU Whitebox Library Update")
        message.setText("已安装的白盒器件库有新版本，是否立即更新？"
                        if chinese else "An update is available for the installed whitebox library. Update now?")
    else:
        message.setWindowTitle("JNU PDK 更新" if chinese else "JNU PDK Update")
        message.setText("当前 JNU PDK 与 GitHub main 版本不同，是否立即更新？"
                        if chinese else "Your JNU PDK differs from GitHub main. Update now?")
    message.setInformativeText(
        ("当前：%s；远端 main：%s。仅当本地 main 干净且可以快进时才会更新；完成后请重启 KLayout。"
         if chinese else
         "Installed: %s; GitHub main: %s. The update requires a clean main branch that can fast-forward. Restart KLayout when it finishes.")
        % (revisions[0][:8], revisions[1][:8])
    )
    message.setStandardButtons(pya.QMessageBox.Yes | pya.QMessageBox.No)
    message.button(pya.QMessageBox.Yes).setText("立即更新" if chinese else "Update now")
    message.button(pya.QMessageBox.No).setText("稍后" if chinese else "Later")
    message.setDefaultButton(pya.QMessageBox.No)
    if pya.QMessageBox_StandardButton(message.exec_()) == pya.QMessageBox.Yes:
        show_installer(mode, auto_start=True)


def schedule_startup_update_check():
    """每个 KLayout 进程检查一次；网络和 Git 操作不阻塞界面。"""
    global _ACTIVE_CHECK
    if getattr(builtins, _SESSION_KEY, False):
        return False
    app = pya.Application.instance()
    main_window = app.main_window() if app is not None else None
    if main_window is None:
        return False

    home = str(app.application_data_path())
    events = queue.Queue()
    timer = pya.QTimer(main_window)
    timer.setInterval(100)

    def worker():
        updates = []
        for mode, probe in (("update", probe_main_update), ("private", probe_private_update)):
            try:
                revisions = probe(home)
            except Exception:
                continue
            if revisions is not None:
                updates.append((mode, revisions))
        events.put(updates)

    notice_pending = True

    def poll():
        global _ACTIVE_CHECK
        nonlocal notice_pending
        if notice_pending:
            if not main_window.isVisible():
                return
            notice_pending = False
            # 弹窗会启动嵌套事件循环，暂停定时器以免更新提示重叠。
            timer.stop()
            try:
                _show_library_notice(main_window, home)
            finally:
                timer.start()
        try:
            updates = events.get_nowait()
        except queue.Empty:
            return
        timer.stop()
        _ACTIVE_CHECK = None
        for mode, revisions in updates:
            _confirm_update(main_window, revisions, mode)

    timer.timeout(poll)
    _ACTIVE_CHECK = (timer, poll)
    setattr(builtins, _SESSION_KEY, True)
    threading.Thread(target=worker, daemon=True).start()
    timer.start()
    return True
