"""「嘉立创打不开 / 连不上」的自动排查与修复（easyboard doctor [--fix] [--restart]）。

按顺序检查，每项给出 ✓ / ✗ 与处理方法；--fix 自动做安全的修复，--restart 才会停止并重启客户端：
  1 客户端：能否找到可执行文件、版本是否 ≥ 4.1.70
  2 环境：是否在 Agent 沙箱中、能否写「文稿/LCEDA-Pro」（不能自动修复，给出设置方法）
  3 进程与连接：客户端是否在运行、CLI 能否连上（--fix：没运行就启动并等待连上；--restart：卡住时先正常停止再启动）
  4 窗口：在运行却没有可见窗口时（窗口都关了，但后台服务还在），点 Dock 图标常常没反应（--fix：新开一个窗口并确认）
  5 工程目录与运行模式：工程目录可写；运行模式为离线或半离线（.eprj3 文件夹工程需要）
只做对用户无损的操作：不关闭、不中止任何会话；停止客户端只在明确给出 --restart 时进行，且先检查没有用户打开的窗口。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from .cli import EdaCli, EdaError, default_project_root, locate_executable, preflight

MIN_VERSION = (4, 1, 70)


def _version_tuple(text: str) -> tuple:
    import re
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else ()


def _running(exe: str) -> bool:
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {Path(exe).name}"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=20).stdout
            return Path(exe).name.lower() in out.lower()
        out = subprocess.run(["pgrep", "-f", exe], capture_output=True, text=True, timeout=20).stdout
        return bool(out.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def _launch(exe: str) -> None:
    """以普通方式启动客户端（不带命令参数，等同于双击图标）。"""
    if sys.platform == "darwin" and ".app/" in exe:
        subprocess.Popen(["open", "-a", exe.split(".app/")[0] + ".app"])
    elif os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([exe], creationflags=flags, close_fds=True)
    else:
        subprocess.Popen([exe], start_new_session=True)


def _connected(cli: EdaCli) -> bool:
    try:
        return bool((cli.doctor() or {}).get("connected"))
    except (EdaError, OSError, subprocess.SubprocessError):
        return False


def _wait(fn, seconds: float, step: float = 2.0) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if fn():
            return True
        time.sleep(step)
    return fn()


def diagnose(explicit_cli: str | None = None, fix: bool = False, restart: bool = False) -> tuple[list[str], bool]:
    """返回（每项一行的结果，是否全部正常）。"""
    lines, ok = [], True

    def put(good: bool, text: str) -> None:
        nonlocal ok
        ok = ok and good
        lines.append(("✓ " if good else "✗ ") + text)

    # 1 客户端
    try:
        exe = locate_executable(explicit_cli)
    except EdaError as e:
        put(False, f"客户端：{e}。安装嘉立创 EDA 专业版（4.1.70 以上），或用环境变量 EASYBOARD_CLI 指定可执行文件")
        return lines, False
    cli = EdaCli(exe)
    try:
        ver = cli.version()
    except (EdaError, OSError, subprocess.SubprocessError) as e:
        ver = f"读取失败：{e}"
    vt = _version_tuple(ver)
    put(bool(vt) and vt >= MIN_VERSION, f"客户端 {exe}，版本 {ver}" + ("" if vt and vt >= MIN_VERSION else "（需要 4.1.70 以上，请升级）"))

    # 2 环境
    problems = preflight()
    if problems:
        for p in problems:
            put(False, f"环境：{p}")
        return lines, False
    put(True, "环境：不在沙箱中，「文稿/LCEDA-Pro」可写")

    # 3 进程与连接
    running = _running(exe)
    connected = _connected(cli)
    if connected:
        put(True, "连接：客户端在运行，CLI 已连上")
    elif not running:
        if fix:
            _launch(exe)
            connected = _wait(lambda: _connected(cli), 90)
            put(connected, "连接：客户端没有运行，已启动" + ("并连上" if connected else "，但 90 秒内没有连上，请看客户端是否弹出提示（登录、更新、权限）"))
        else:
            put(False, "连接：客户端没有运行。运行 easyboard doctor --fix 自动启动")
    else:
        settled = _wait(lambda: _connected(cli), 20)
        if settled:
            connected = True
            put(True, "连接：客户端正在启动，已连上")
        elif restart:
            users = [s for s in _sessions(cli) if s.get("origin") == "user" and s.get("status") == "alive"]
            if users:
                put(False, f"连接：客户端无响应，但有 {len(users)} 个用户打开的窗口，未重启；请保存后手动退出客户端（Cmd+Q / 关闭全部窗口）再运行 --fix")
            else:
                try:
                    cli.run(["stop"], timeout_s=60)
                except (EdaError, OSError, subprocess.SubprocessError):
                    pass
                _wait(lambda: not _running(exe), 30)
                _launch(exe)
                connected = _wait(lambda: _connected(cli), 90)
                put(connected, "连接：客户端无响应，已正常停止并重新启动" + ("，已连上" if connected else "，仍未连上，请手动退出客户端后重新打开"))
        else:
            put(False, "连接：客户端在运行但 CLI 连不上（可能卡住）。保存工作后运行 easyboard doctor --restart 停止并重启")
    if not connected:
        return lines, False

    # 4 窗口
    visible = lambda: [s for s in _sessions(cli) if s.get("status") == "alive" and not s.get("headless")]
    if visible():
        put(True, f"窗口：有 {len(visible())} 个可见窗口")
    elif fix:
        try:
            cli.run(["activate", "--new-window", "true"], timeout_s=60)
        except (EdaError, OSError, subprocess.SubprocessError):
            pass
        got = _wait(lambda: bool(visible()), 20)
        put(got, "窗口：客户端在后台运行但没有窗口，已新开一个窗口" + ("" if got else "，但没有出现，请手动退出客户端后重新打开"))
    else:
        put(False, "窗口：客户端在后台运行但没有可见窗口（点 Dock 图标可能没反应）。运行 easyboard doctor --fix 或 easyboard window 新开窗口")

    # 5 工程目录与运行模式
    root = default_project_root()
    if root and root.exists() and os.access(root, os.W_OK):
        put(True, f"工程目录：{root}")
    else:
        put(False, f"工程目录：{root or '未找到'} 不存在或不可写；在客户端设置中确认工程目录，或用 EASYBOARD_PROJECT_ROOT 指定")
    try:
        mode = (cli.run(["mode", "query"]) or {}).get("mode", "")
        put(str(mode).lower() in ("offline", "half_offline"), f"运行模式：{mode}"
            + ("" if str(mode).lower() in ("offline", "half_offline") else "（.eprj3 文件夹工程需要离线或半离线模式，可在客户端切换）"))
    except (EdaError, OSError, subprocess.SubprocessError) as e:
        put(False, f"运行模式：读取失败 {e}")
    return lines, ok


def _sessions(cli: EdaCli) -> list[dict]:
    try:
        return cli.sessions() or []
    except (EdaError, OSError, subprocess.SubprocessError):
        return []
