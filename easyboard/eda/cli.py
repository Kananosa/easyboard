"""嘉立创 EDA 专业版内置 CLI 的封装：定位可执行文件、解析 JSON 响应、管理会话、执行编辑器脚本。

只通过官方 CLI 与编辑器交互，不直接读写 .eprj3 文件格式。
"""
from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

JS_DIR = Path(__file__).with_name("js")
CLI_NAMES = ("lceda-pro", "easyeda-pro")


class EdaError(RuntimeError):
    """CLI 或编辑器脚本返回失败。code 取自响应中的 error.code。"""

    def __init__(self, code: str, message: str, raw: object = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.raw = raw


def _mac_candidates() -> list[str]:
    """按 App 包的可执行文件名识别客户端，国内版 App 名为中文也能找到。"""
    out = []
    for base in (Path("/Applications"), Path.home() / "Applications"):
        if not base.is_dir():
            continue
        for app in sorted(base.glob("*.app")):
            try:
                with open(app / "Contents" / "Info.plist", "rb") as f:
                    exe = plistlib.load(f).get("CFBundleExecutable", "")
            except (OSError, plistlib.InvalidFileException, ValueError):
                continue
            if exe.lower() in CLI_NAMES:
                out.append(str(app / "Contents" / "MacOS" / exe))
    return out


def _windows_candidates() -> list[str]:
    """Windows：Program Files（含 x86 / W6432）与 %LOCALAPPDATA%\\Programs 下的常见安装目录，以及注册表卸载项里的安装位置
    （与官方 easyeda-cli skill 的 detect-easyeda-cli.ps1 一致）。"""
    roots = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")] + ["C:/Program Files"]
    local = os.environ.get("LOCALAPPDATA")
    out = []
    for name in CLI_NAMES:
        for root in [r for r in roots if r]:
            out += [f"{root}/{name}/{name}.exe", f"{root}/JLCEDA Pro/{name}.exe", f"{root}/EasyEDA Pro/{name}.exe"]
        if local:
            out += [f"{local}/Programs/{name}/{name}.exe", f"{local}/Programs/JLCEDA Pro/{name}.exe", f"{local}/Programs/EasyEDA Pro/{name}.exe"]
    try:
        import winreg
        keys = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
        for hive, path in keys:
            try:
                with winreg.OpenKey(hive, path) as k:
                    for i in range(winreg.QueryInfoKey(k)[0]):
                        try:
                            with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sub:
                                loc = winreg.QueryValueEx(sub, "InstallLocation")[0]
                        except OSError:
                            continue
                        out += [f"{loc}/{name}.exe" for name in CLI_NAMES if loc]
            except OSError:
                continue
    except ImportError:
        pass
    return out


def _documents_dir() -> Path:
    """「文档」目录。Windows 上可能被重定向（如 OneDrive），从注册表 User Shell Folders 读取。"""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return Path(os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0]))
        except (ImportError, OSError):
            pass
    return Path.home() / "Documents"


def locate_executable(explicit: str | None = None) -> str:
    """查找顺序：参数 → 环境变量 EASYBOARD_CLI → PATH → 系统默认安装位置。"""
    candidates = [c for c in (explicit, os.environ.get("EASYBOARD_CLI")) if c]
    candidates += [p for p in (shutil.which(n) for n in CLI_NAMES) if p]
    if sys.platform == "darwin":
        candidates += _mac_candidates()
    elif os.name == "nt":
        candidates += _windows_candidates()
    for c in candidates:
        if Path(c).exists():
            return c
    raise EdaError("CLI_NOT_FOUND", "未找到嘉立创 EDA 专业版客户端（需 v4.1.70 以上），可用 --cli 或 EASYBOARD_CLI 指定可执行文件")


SANDBOX_ENV = ("CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED")


def preflight() -> list[str]:
    """启动编辑器 CLI 之前的环境检查。编辑器 CLI 启动时会先往「文稿/LCEDA-Pro/logs」写日志，
    写不进去时客户端会弹「文件权限不足」对话框，所以先在本进程里试写，不行就给出原因，不去启动它。返回问题列表（空表示正常）。"""
    problems = []
    sandbox = [k for k in SANDBOX_ENV if os.environ.get(k)]
    if sandbox:
        problems.append(f"当前命令运行在 Agent 沙箱中（{', '.join(sandbox)}）：沙箱禁止写「文稿」目录、禁止连接编辑器。"
                        "请让该命令在沙箱外运行（Codex：批准提升权限或使用 --sandbox danger-full-access，"
                        "或在 config.toml 的 [sandbox_workspace_write] 加 writable_roots = [\"~/Documents/LCEDA-Pro\"] 与 network_access = true）")
    for name in ("LCEDA-Pro", "EasyEDA-Pro"):
        d = _documents_dir() / name
        if not d.exists():
            continue
        probe = d / ".easyboard-write-test"
        try:
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except PermissionError as e:
            hint = ("macOS 隐私保护阻止了访问「文稿」：系统设置 → 隐私与安全性 → 文件与文件夹（或完全磁盘访问权限），"
                    "给运行 Agent 的应用（终端、VS Code、Codex、OpenCode 等）打开「文稿」权限后重启该应用"
                    if sys.platform == "darwin" else "当前用户或安全软件（受控文件夹访问）不允许写该目录，请在安全设置中放行运行 Agent 的程序")
            problems.append(f"无法写入 {d}（{e.strerror or e}）：{hint}")
        except OSError:
            pass
        break
    return problems


def default_project_root() -> Path | None:
    """半离线 / 离线模式下客户端允许写入的第一个工程目录（config.json 的 APP_PROJECT_DIR）。
    可用环境变量 EASYBOARD_PROJECT_ROOT 指定。config.json 在「文档/LCEDA-Pro」（国际版 EasyEDA-Pro）下，macOS 与 Windows 相同。"""
    if os.environ.get("EASYBOARD_PROJECT_ROOT"):
        return Path(os.environ["EASYBOARD_PROJECT_ROOT"])
    for name in ("LCEDA-Pro", "EasyEDA-Pro"):
        cfg = _documents_dir() / name / "config.json"
        try:
            dirs = json.loads(cfg.read_text(encoding="utf-8")).get("APP_PROJECT_DIR") or []
        except (OSError, ValueError):
            continue
        if dirs:
            return Path(dirs[0])
    return None


@dataclass
class EdaCli:
    executable: str

    _checked = False

    @classmethod
    def find(cls, explicit: str | None = None) -> "EdaCli":
        if not cls._checked and not os.environ.get("EASYBOARD_SKIP_PREFLIGHT"):
            problems = preflight()
            if problems:
                raise EdaError("ENV_BLOCKED", "；".join(problems))
            cls._checked = True
        return cls(locate_executable(explicit))

    def run(self, args: list[str], timeout_s: float = 120) -> object:
        """执行一条 CLI 命令，返回响应的 value；ok 为 false 时抛出 EdaError。"""
        proc = subprocess.run([self.executable, *args], capture_output=True, text=True,
                              timeout=timeout_s, encoding="utf-8", errors="replace")
        line = next((ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")), None)
        if line is None:
            raise EdaError("NO_JSON", (proc.stdout + proc.stderr).strip()[:500] or f"exit {proc.returncode}")
        resp = json.loads(line)
        if not resp.get("ok"):
            err = resp.get("error") or {}
            raise EdaError(err.get("code", "UNKNOWN"), err.get("message", ""), resp)
        return resp.get("value")

    def version(self) -> str:
        proc = subprocess.run([self.executable, "--help"], capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
        return proc.stdout.splitlines()[0].strip() if proc.stdout else ""

    def doctor(self) -> dict:
        return self.run(["doctor"])

    def sessions(self) -> list[dict]:
        return self.run(["session", "list"])

    def session(self, path: str | None = None, headless: bool = True, keep_open: bool = False,
                reuse_id: str | None = None) -> "Session":
        return Session(self, path, headless, keep_open, reuse_id)


class Session:
    """一个编辑器窗口。用 with 语句打开，退出时关闭（keep_open=True 时保留窗口）。

    只关闭本对象自己打开的会话，从不关闭用户打开的窗口。
    """

    def __init__(self, cli: EdaCli, path: str | None, headless: bool, keep_open: bool, reuse_id: str | None = None):
        self.cli, self.path, self.headless, self.keep_open = cli, path, headless, keep_open
        self.id: str | None = reuse_id  # 已有窗口打开了同一工程时直接复用，不另开、不关闭

    def __enter__(self) -> "Session":
        if self.id:
            return self
        args = ["open", "--headless", "true" if self.headless else "false"]
        if self.path:
            args[1:1] = ["--path", self.path]
        self.id = self.cli.run(args)["sessionId"]
        return self

    def __exit__(self, *exc) -> None:
        if self.id and not self.keep_open:
            try:
                self.cli.run(["session", "close", "--session", self.id, "--destroy"])
            except EdaError:
                pass

    def invoke(self, script: str, args: dict | None = None, timeout_ms: int = 120000) -> object:
        """执行编辑器脚本。script 为 easyboard/eda/js 下的文件名（不含 .js）或脚本路径。"""
        path = Path(script) if script.endswith(".js") else JS_DIR / f"{script}.js"
        cmd = ["invoke", "--session", self.id, "--timeout", str(timeout_ms), "--code-file", str(path)]
        if args is not None:
            cmd += ["--args", json.dumps(args, ensure_ascii=False)]
        return self.cli.run(cmd, timeout_s=timeout_ms / 1000 + 30)
