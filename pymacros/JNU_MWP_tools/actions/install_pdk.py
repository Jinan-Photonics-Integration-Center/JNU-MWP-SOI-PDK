# -*- coding: utf-8 -*-
# 创建者: Junyi Zhang
# 时间: 2026-12

"""拖入安装宏与菜单共用的 Git 安装器；后台任务不接触 KLayout 对象。"""

import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import tempfile
import threading


PUBLIC_URL = "https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK.git"
PRIVATE_URL = "https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-Library.git"
LEGACY_PACKAGE = Path("salt/JNU_MWP_PDK")


def _package_root(repository):
    if (repository / "JNU_MWP_PDK.lyt").is_file():
        return repository
    return repository / LEGACY_PACKAGE

PRIVATE_SYNC_MANIFEST = ".jnu_private_gds_sync.json"


def _file_digest(path):
    """判断已同步副本是否被用户改动，决定能否安全替换或移除。"""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sync_private_gds(home, repository, notify=lambda _message: None):
    """将授权 GDS 同步到原白盒目录，保留用户自行修改的文件。"""
    source_dir = Path(repository) / "JNU_MWP_gds"
    source_files = sorted(path for path in source_dir.glob("*.gds") if path.is_file())
    if not source_files:
        raise RuntimeError("私有仓库内没有找到 JNU_MWP_gds/*.gds。")
    checkout_dir = _existing_public_checkout(Path(home).resolve())
    if checkout_dir is None:
        notify("尚未安装公开 PDK，授权 GDS 已保留在 jnu_private。")
        return 0
    destination_dir = _package_root(checkout_dir) / "pymacros" / "JNU_MWP_gds"
    legacy_dir = checkout_dir / LEGACY_PACKAGE / "pymacros" / "JNU_MWP_gds"
    if not any(destination_dir.glob("*.gds")) and any(legacy_dir.glob("*.gds")):
        destination_dir = legacy_dir
    if not destination_dir.is_dir():
        notify("请先更新公开 PDK；授权 GDS 已保留在 jnu_private。")
        return 0
    if not destination_dir.resolve().is_relative_to(checkout_dir.resolve()):
        raise RuntimeError("白盒目标目录不属于当前 PDK Git 克隆：%s" % destination_dir)

    manifest_path = destination_dir / PRIVATE_SYNC_MANIFEST
    previous = {}
    if manifest_path.is_file():
        document = json.loads(manifest_path.read_text(encoding="utf-8"))
        previous = document["files"]
        if not isinstance(previous, dict) or any(
                Path(name).name != name or not name.lower().endswith(".gds")
                or not isinstance(value, str)
                for name, value in previous.items()):
            raise RuntimeError("私有 GDS 同步记录无效，已保留原文件：%s" % manifest_path)

    managed = {}
    conflicts = []
    current_names = {path.name for path in source_files}
    for source_path in source_files:
        target_path = destination_dir / source_path.name
        source_digest = _file_digest(source_path)
        if target_path.exists():
            target_digest = _file_digest(target_path)
            recorded_digest = previous.get(source_path.name)
            if recorded_digest is not None and target_digest != recorded_digest:
                conflicts.append(source_path.name)
                continue
            if recorded_digest is None and target_digest != source_digest:
                conflicts.append(source_path.name)
                continue
        else:
            target_digest = None
        if target_digest != source_digest:
            with tempfile.NamedTemporaryFile(dir=destination_dir, suffix=".gds.tmp",
                                             delete=False) as temporary:
                temporary_path = Path(temporary.name)
            try:
                shutil.copy2(source_path, temporary_path)
                os.replace(temporary_path, target_path)
            finally:
                temporary_path.unlink(missing_ok=True)
        managed[source_path.name] = source_digest

    for name, recorded_digest in previous.items():
        if name in current_names:
            continue
        target_path = destination_dir / name
        if target_path.is_file() and _file_digest(target_path) == recorded_digest:
            target_path.unlink()
        elif target_path.exists():
            conflicts.append(name)

    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination_dir,
                                     suffix=".json.tmp", delete=False) as temporary:
        temporary_path = Path(temporary.name)
        json.dump({"files": managed}, temporary, ensure_ascii=False, indent=2)
    try:
        os.replace(temporary_path, manifest_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    if conflicts:
        notify("已保留手动修改或同名冲突的白盒 GDS：%s" % ", ".join(sorted(conflicts)))
    notify("已同步 %d 个授权 GDS 到 %s" % (len(managed), destination_dir))
    return len(managed)


def find_git():
    candidates = [shutil.which("git")]
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(variable)
        if base:
            candidates.extend(str(Path(base) / suffix) for suffix in (
                "Git/cmd/git.exe", "Programs/Git/cmd/git.exe"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise RuntimeError("未找到 Git。请点击 Install Git，安装后重新打开 KLayout。")


def _run(arguments, cwd=None):
    environment = os.environ.copy()
    # 凭据交给用户的 Git Credential Manager；禁止等待隐藏终端输入密码。
    environment["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(
        [str(arg) for arg in arguments], cwd=cwd, env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace", timeout=600,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        # Git 的原始错误可能包含凭据 URL，不把原文展示或写入日志。
        raise RuntimeError(
            "命令执行失败（退出码 %d）。请检查网络、目录权限和 GitHub 授权。"
            "私有器件库需要实验室授权；已有文件已保留。" % result.returncode)
    return result.stdout.strip()


def _git(git, directory, *arguments):
    return _run([git, "-C", directory, *arguments])


def _repo_identity(url):
    identity = url.strip().removesuffix(".git").replace(
        "git@github.com:", "https://github.com/").rstrip("/")
    if identity.lower() == "https://github.com/jerry-behappy/jnu-mwp-soi-pdk":
        return "https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-PDK"
    if identity.lower() == "https://github.com/jerry-behappy/jnu-mwp-soi-library":
        return "https://github.com/Jinan-Photonics-Integration-Center/JNU-MWP-SOI-Library"
    return identity


def check_checkout(git, directory, url):
    directory = Path(directory)
    if not (directory / ".git").exists():
        raise RuntimeError("已有目录不是 Git 克隆，保留原内容：%s" % directory)
    if _repo_identity(_git(git, directory, "remote", "get-url", "origin")) != _repo_identity(url):
        raise RuntimeError("已有目录的 origin 不属于目标仓库：%s" % directory)
    if _git(git, directory, "branch", "--show-current") != "main":
        raise RuntimeError("当前克隆不在 main 分支，请先处理工作分支：%s" % directory)
    tracked = _git(git, directory, "status", "--porcelain", "--untracked-files=no")
    if tracked:
        raise RuntimeError("检测到已跟踪文件的本地修改，请先保存并处理：%s\n%s" % (directory, tracked))


class DivergedPublicMain(RuntimeError):
    def __init__(self, directory, local, remote, ahead, behind):
        self.revisions = (directory.resolve(), local, remote)
        super().__init__(
            "本地独有 %d 个提交，远端独有 %d 个提交。点击“备份并同步 main”可把本地提交"
            "保存到本机备份分支，并让当前安装使用官方版本。本地提交中的自定义功能将只在备份分支中可用。"
            "也可以直接关闭窗口。\n%s" % (ahead, behind, directory))


def checkout(git, directory, url, notify, recovery=None):
    """常规更新仅快进；公开库分歧时可由用户确认备份后重新对齐。"""
    directory = Path(directory)
    if directory.exists():
        check_checkout(git, directory, url)
        notify("检查远端更新……")
        _git(git, directory, "fetch", "origin", "+refs/heads/main:refs/remotes/origin/main")
        remote = _git(git, directory, "rev-parse", "refs/remotes/origin/main")
        ahead, behind = map(int, _git(git, directory, "rev-list", "--left-right",
                                      "--count", "HEAD..." + remote).split())
        if ahead and behind:
            if url != PUBLIC_URL:
                raise RuntimeError("白盒器件库 main 已分歧，请先处理本地提交：%s" % directory)
            local = _git(git, directory, "rev-parse", "HEAD")
            divergence = DivergedPublicMain(directory, local, remote, ahead, behind)
            if recovery != divergence.revisions:
                raise divergence
            backup = "jnu-backup/main-" + local
            if not _git(git, directory, "branch", "--list", backup):
                _git(git, directory, "branch", backup, local)
            if _git(git, directory, "rev-parse", "refs/heads/" + backup) != local:
                raise RuntimeError("同名备份分支指向其他提交，请检查：%s" % backup)
            notify("原 main 已备份到本机分支：" + backup)
            try:
                _git(git, directory, "switch", "--no-overwrite-ignore", "-C", "main", remote)
            except RuntimeError as error:
                raise RuntimeError("无法切换到官方版本。请检查未完成的 Git 操作或与新版同名的本地文件：%s" % directory) from error
            notify("main 已同步到官方版本。")
        elif ahead and url == PRIVATE_URL:
            raise RuntimeError("白盒器件库有 %d 个本地未发布提交，请先处理：%s" % (ahead, directory))
        elif ahead:
            notify("已包含远端最新版本，保留本地的 %d 个提交。" % ahead)
        elif not behind:
            notify("已是最新版本。")
        else:
            notify("正在更新……")
            try:
                _git(git, directory, "merge", "--ff-only", "--no-overwrite-ignore", remote)
            except RuntimeError as error:
                raise RuntimeError("更新未完成；本地未跟踪文件若与新版同名，请备份后移开。所有本地文件已保留：%s\n%s" % (directory, error)) from error
    else:
        directory.parent.mkdir(parents=True, exist_ok=True)
        notify("正在克隆仓库，请稍候……")
        _run([git, "clone", "--branch", "main", "--single-branch", url, directory])
        check_checkout(git, directory, url)
    return directory


def _existing_public_checkout(home):
    target = Path(home) / "salt" / "JNU_MWP_PDK"
    if not os.path.lexists(target):
        repository = target.parent / "JNU-MWP-SOI-PDK"
        if (repository / ".git").exists() and (repository / "JNU_MWP_PDK.lyt").is_file():
            return repository
        return None
    resolved = target.resolve()
    for repository in (resolved, resolved.parent.parent):
        if (repository / ".git").exists() and resolved in (
            _package_root(repository), repository / LEGACY_PACKAGE
        ):
            return repository
    raise RuntimeError(
        "检测到旧版手动安装，已保留：%s\n"
        "请关闭 KLayout，将此目录及旧 tech/JNU_MWP_PDK 备份到配置目录外，"
        "保留白盒 GDS，再重新运行安装宏。" % target)


def _probe_branch_update(repository, url, timeout, *, authenticated=False):
    """只读比较本机与远端 main；私有库使用现有凭据，禁止交互认证。"""
    if repository is None or not (repository / ".git").exists():
        return None
    git = find_git()
    environment = os.environ.copy()
    environment.update(
        GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never",
        GIT_ASKPASS="", SSH_ASKPASS_REQUIRE="never",
    )
    options = ["-c", "core.askPass="]
    if authenticated:
        environment.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes -o StrictHostKeyChecking=yes")
    else:
        options.extend(("-c", "credential.helper="))

    def read(*arguments):
        result = subprocess.run(
            [git, *options, "-C", str(repository), *arguments],
            env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return result.stdout.strip() if result.returncode == 0 else None

    if read("branch", "--show-current") != "main":
        return None
    origin = read("remote", "get-url", "origin")
    if not origin or _repo_identity(origin).casefold() != _repo_identity(url).casefold():
        return None
    local_revision = read("rev-parse", "HEAD")
    remote_line = read("ls-remote", "--exit-code", "origin" if authenticated else url, "refs/heads/main")
    if not local_revision or not remote_line:
        return None
    remote_revision, separator, branch = remote_line.partition("\t")
    if not separator or branch != "refs/heads/main" or remote_revision == local_revision:
        return None
    if read("merge-base", "--is-ancestor", remote_revision, local_revision) is not None:
        # 本机已包含远端版本，避免把本机超前误报为有更新。
        return None
    return local_revision, remote_revision


def probe_main_update(home, timeout=8):
    """公开 PDK 的开发分支及离线安装不提示更新。"""
    try:
        return _probe_branch_update(_existing_public_checkout(home), PUBLIC_URL, timeout)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None


def probe_private_update(home, timeout=8):
    """仅对已安装白盒、且仍能非交互读取远端 main 的用户提示。"""
    try:
        repository = Path(home) / "jnu_private"
        if not any(path.is_file() for path in (repository / "JNU_MWP_gds").glob("*.gds")):
            return None
        return _probe_branch_update(repository, PRIVATE_URL, timeout, authenticated=True)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None


def _check_legacy(home):
    for relative in ("tech/JNU_MWP_PDK", "pymacros/JNU_MWP_PDK_loader.py",
                     "pymacros/JNU_MWP_PDK_blackbox_loader.py"):
        if os.path.lexists(Path(home) / relative):
            raise RuntimeError("检测到旧技术文件或 loader，请先关闭 KLayout 并移至配置目录外备份：%s"
                               % (Path(home) / relative))


def _link_directory(source, target):
    source, target = Path(source).resolve(), Path(target)
    if os.path.lexists(target):
        if target.resolve() == source:
            return
        if (source / ".git").exists() and target.resolve() == source / LEGACY_PACKAGE:
            if os.name == "nt":
                _run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                      "Bypass", "-File", source / "Install_Cloned_PDK.ps1",
                      "-KLayoutHome", target.parent.parent])
            elif target.is_symlink():
                with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
                    replacement = Path(temporary) / "package"
                    replacement.symlink_to(source, target_is_directory=True)
                    os.replace(replacement, target)
            if target.resolve() == source:
                return
        raise RuntimeError("安装目标已存在，原文件保留：%s" % target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        # 使用环境变量传路径，避免空格、中文或引号被 PowerShell 解释为代码。
        environment = os.environ.copy()
        environment["JNU_LINK_SOURCE"] = str(source)
        environment["JNU_LINK_TARGET"] = str(target)
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "$ErrorActionPreference='Stop'; New-Item -ItemType Junction "
             "-Path $env:JNU_LINK_TARGET -Target $env:JNU_LINK_SOURCE | Out-Null"],
            env=environment, capture_output=True, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise RuntimeError("无法创建目录联接，请检查目标目录权限：%s" % target)
    else:
        target.symlink_to(source, target_is_directory=True)
    if target.resolve() != source:
        raise RuntimeError("目录联接核验失败：%s" % target)


def install_public(home, notify=lambda _message: None, recovery=None):
    home = Path(home).resolve()
    _check_legacy(home)
    repository = _existing_public_checkout(home)
    if repository is None:
        repository = home / "jnu_repositories" / "JNU-MWP-SOI-PDK"
    repository = checkout(find_git(), repository, PUBLIC_URL, notify, recovery)
    source = _package_root(repository)
    if not (source / "JNU_MWP_PDK.lyt").is_file():
        raise RuntimeError("克隆中缺少 JNU_MWP_PDK.lyt，未建立安装联接。")
    if repository != home / "salt" / "JNU-MWP-SOI-PDK":
        _link_directory(source, home / "salt" / "JNU_MWP_PDK")
    private_dir = home / "jnu_private"
    if (private_dir / "JNU_MWP_gds").is_dir():
        _sync_private_gds(home, private_dir, notify)
    return "安装/更新完成。请保存版图并重启 KLayout。\n源码：%s" % repository


def update_public(home, notify=lambda _message: None, recovery=None):
    if _existing_public_checkout(home) is None:
        raise RuntimeError("尚未安装 Git 克隆版 PDK，请先运行 Install_JNU_PDK.lym。")
    return install_public(home, notify, recovery)


def install_private(home, notify=lambda _message: None):
    # 私有仓库单独克隆，授权 GDS 同步到原白盒目录且不进入公开 Git。
    repository = checkout(find_git(), Path(home) / "jnu_private", PRIVATE_URL, notify)
    count = _sync_private_gds(home, repository, notify)
    return "白盒器件库安装/更新完成，已同步 %d 个授权 GDS；请重启 KLayout。" % count


def show_installer(mode="install", execute=True, auto_start=False):
    import pya

    app = pya.Application.instance()
    home = str(app.application_data_path())
    task = {"install": install_public, "update": update_public, "private": install_private}[mode]

    class InstallerDialog(pya.QDialog):
        def __init__(self):
            super().__init__(app.main_window())
            self.busy = False
            self.recovery = None
            self.events = queue.Queue()
            self.setWindowTitle("JNU PDK Installer")
            self.resize(640, 330)
            layout = pya.QVBoxLayout(self)
            title = {"install": "安装 JNU PDK", "update": "检查并更新 JNU PDK",
                     "private": "安装/更新授权白盒器件库"}[mode]
            label = pya.QLabel(title, self)
            layout.addWidget(label)
            location = pya.QLineEdit(home, self)
            location.setReadOnly(True)
            layout.addWidget(location)
            self.output = pya.QPlainTextEdit(self)
            self.output.setReadOnly(True)
            if mode == "private":
                self.output.setPlainText("需要实验室授予私有仓库访问权。认证由 Git/Git Credential Manager 完成。")
            layout.addWidget(self.output)
            row = pya.QHBoxLayout()
            self.start_button = pya.QPushButton("安装" if mode == "install" else "检查并更新", self)
            self.close_button = pya.QPushButton("关闭", self)
            git_button = pya.QPushButton("Install Git", self)
            git_button.clicked(lambda _checked=False: pya.QDesktopServices.openUrl(pya.QUrl("https://git-scm.com/downloads")))
            self.start_button.clicked(lambda _checked=False: self.start())
            self.close_button.clicked(lambda _checked=False: self.reject())
            for button in (git_button, self.start_button, self.close_button):
                row.addWidget(button)
            layout.addLayout(row)
            self.timer = pya.QTimer(self)
            self.timer.setInterval(100)
            self.timer.timeout(self.poll)

        def reject(self):
            if not self.busy:
                super().reject()

        def closeEvent(self, event):
            if self.busy:
                event.ignore()
            else:
                super().closeEvent(event)

        def start(self):
            if self.busy:
                return
            self.busy = True
            self.start_button.setEnabled(False)
            self.close_button.setEnabled(False)
            self.output.setPlainText("正在检查安装环境……")
            recovery, self.recovery = self.recovery, None
            self.start_button.setText("安装" if mode == "install" else "检查并更新")

            def worker():
                try:
                    options = {"recovery": recovery} if recovery is not None else {}
                    result = task(home, lambda message: self.events.put(("progress", message)), **options)
                    self.events.put(("done", result))
                except DivergedPublicMain as error:
                    self.events.put(("diverged", error))
                except Exception as error:
                    self.events.put(("error", str(error)))

            self.worker = threading.Thread(target=worker, daemon=True)
            self.worker.start()
            self.timer.start()

        def poll(self):
            while not self.events.empty():
                kind, message = self.events.get_nowait()
                self.output.appendPlainText(str(message))
                if kind == "diverged":
                    self.recovery = message.revisions
                    self.start_button.setText("备份并同步 main")
                if kind != "progress":
                    self.timer.stop()
                    self.busy = False
                    self.close_button.setEnabled(True)
                    self.start_button.setEnabled(kind in ("error", "diverged"))

    dialog = InstallerDialog()
    if auto_start:
        dialog.start()
    if execute:
        dialog.exec_()
    return dialog


if __name__ == "__main__":
    show_installer()
