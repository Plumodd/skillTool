#!/usr/bin/env python3
"""WPS CLI 转换通道（docx skill 与 pdf skill 共用同一份实现，请勿单边修改）。

wpscli 全平台无头运行，不弹授权窗，是首选引擎；macOS 的 WPS 是沙盒应用，
文件必须经其容器目录周转，且共用同一个 WPS 服务，故按跨进程锁串行化。
"""

import os
import platform
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

IS_MAC = platform.system() == "Darwin"

WPSCLI_TIMEOUT = 300
_WPS_STALE_SECONDS = 3600
_WPSCLI_EXIT_HINTS = {
    3: "wpscli 内部超时",
    100: "未登录 WPS 账号",
    101: "WPS 账号无 VIP 权限",
    207: "输入文件超过 200MB",
    209: "文档有打开密码",
    210: "文档密码错误",
}

# 与 pptx skill 的 render_preview 共用同一把锁，跨 skill 串行化 macOS WPS CLI
_WPS_LOCK_PATH = Path(os.environ.get("PPTX_WPS_RENDER_LOCK")
                      or (Path.home() / ".cache" / "pptx-native" / "wps-render.lock"))


def _log(msg):
    print(msg, file=sys.stderr, flush=True)


def find_wpscli():
    """定位 WPS 的 wpscli（PATH + macOS/Windows 常见安装路径）；未装返回 None。"""
    exe = shutil.which("wpscli")
    if exe:
        return exe
    if IS_MAC:
        for cand in (
            "/Applications/wpsoffice.app/Contents/MacOS/wpscli",
            str(Path.home() / "Applications/wpsoffice.app/Contents/MacOS/wpscli"),
        ):
            if os.path.isfile(cand):
                return cand
        return None
    if os.name != "nt":
        return None
    for var in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        base = os.environ.get(var)
        root = Path(base) / "Kingsoft" / "WPS Office" if base else None
        if not root or not root.is_dir():
            continue
        for pattern in ("*/office6/wpscli.exe", "*/wpscli.exe", "wpscli.exe"):
            hits = sorted(root.glob(pattern))
            if hits:
                return str(hits[-1])  # 版本号目录排序最后 ≈ 最新
    return None


@contextmanager
def _macos_lock():
    """串行化 macOS WPS CLI：它经 IPC 复用同一个沙盒 WPS 服务，不支持可靠并发。"""
    try:
        import fcntl
    except ImportError as error:
        raise RuntimeError("macOS 缺少 fcntl，无法安全串行化 WPS CLI") from error
    _WPS_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_WPS_LOCK_PATH, "a+", encoding="utf8") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            _log("注意: 检测到并发转换，正在排队等待 WPS CLI")
            fcntl.flock(lock_file, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file, fcntl.LOCK_UN)


def _sandbox_workdir():
    """WPS 沙盒容器内 wpscli 可读写的周转目录；定位失败返回 None。"""
    data = Path.home() / "Library/Containers/com.kingsoft.wpsoffice.mac.global/Data"
    if not data.is_dir():
        return None
    for sub in ("wpscli", "tmp"):
        if (data / sub).is_dir():
            return data / sub
    try:
        (data / "wpscli").mkdir(parents=True, exist_ok=True)
        return data / "wpscli"
    except OSError:
        return None


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _sweep_stale(workdir):
    """清扫沙盒内本脚本的残留：创建者进程已死立即删，否则按 1 小时阈值。"""
    now = time.time()
    for leftover in workdir.glob("pdfskill-*"):
        try:
            m = re.match(r"pdfskill-(?:in|out)-(\d+)-", leftover.name)
            owner_dead = bool(m) and not _pid_alive(int(m.group(1)))
            if owner_dead or now - leftover.stat().st_mtime > _WPS_STALE_SECONDS:
                leftover.unlink()
        except OSError:
            pass


def _run(exe, subcmd, src, dst):
    """跑 wpscli；输出已存在时它会改名 file(1).pdf 而非覆盖，故先删目标。

    偶发瞬态失败（WPS 服务未就绪等）重试一次；登录/VIP/密码/超限等确定性错误不重试。
    """
    for attempt in range(2):
        if os.path.exists(dst):
            os.remove(dst)
        try:
            r = subprocess.run(
                [exe, subcmd, str(src), "-o", str(dst), "--json"],
                capture_output=True, text=True, timeout=WPSCLI_TIMEOUT,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f"wpscli 转换超时（>{WPSCLI_TIMEOUT} 秒）") from error
        if r.returncode == 0 and os.path.isfile(dst):
            return
        detail = next((ln.strip() for ln in (r.stdout or "").splitlines()
                       if '"type":"error"' in ln or '"type": "error"' in ln), "")
        detail = detail or (r.stderr or r.stdout).strip() or "未知"
        hint = _WPSCLI_EXIT_HINTS.get(r.returncode)
        if hint or attempt:
            raise RuntimeError(f"exit {r.returncode}，{hint or detail}"
                               + (f"（{detail}）" if hint else ""))
        _log(f"wpscli 转换失败（exit {r.returncode}），2 秒后重试一次")
        time.sleep(2)


def convert_to_pdf(input_path, output_path, subcmd="word2pdf"):
    """用 wpscli 把文档转成 PDF（默认 word2pdf）。"""
    exe = find_wpscli()
    if not exe:
        raise RuntimeError("未找到 wpscli")
    if not IS_MAC:
        _run(exe, subcmd, input_path, output_path)
        return
    workdir = _sandbox_workdir()
    if workdir is None:
        raise RuntimeError("WPS 沙盒容器目录不可用")
    with _macos_lock():
        _sweep_stale(workdir)
        tag = f"{os.getpid()}-{int(time.time() * 1000) % 10**9}"
        src = workdir / f"pdfskill-in-{tag}{Path(input_path).suffix.lower()}"
        dst = workdir / f"pdfskill-out-{tag}.pdf"
        try:
            try:
                shutil.copy2(input_path, src)
            except OSError as error:
                raise RuntimeError(f"拷入 WPS 沙盒容器失败: {error}") from error
            _run(exe, subcmd, src, dst)
            try:
                shutil.copy2(dst, output_path)
            except OSError as error:
                raise RuntimeError(f"从 WPS 沙盒容器拷出失败: {error}") from error
        finally:
            for tmp in (src, dst):
                try:
                    tmp.unlink()
                except OSError:
                    pass
