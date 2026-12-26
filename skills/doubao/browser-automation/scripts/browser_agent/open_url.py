# scripts/open_url.py
from utils.proxy import clear_local_proxy
clear_local_proxy()

import sys
import os
import asyncio
import logging
from pathlib import Path

# ── 加载 .env（确保 BROWSER_BACKEND 等变量可读）────────────────────────────────
try:
    from dotenv import load_dotenv

    def _find_skill_root() -> Path:
        cur = Path(__file__).resolve()
        for parent in cur.parents:
            if (parent / "SKILL.md").exists():
                return parent
            if (parent / ".env").exists():
                return parent
        return Path(__file__).resolve().parent

    _env_path = _find_skill_root() / ".env"
    if _env_path.exists():
        load_dotenv(str(_env_path), override=False)
except ImportError:
    pass

from utils.logging_setup import set_log_file, get_logger, ensure_browser_sdk_file_logging
from utils.paths import get_log_dir


class _StderrToFile:
    """劫持 stderr：非 AgentBay 噪音仍透传给原始 stderr，其余落日志文件。

    日志文件打不开时（Windows 上常见于文件被占用 / ACL 不足）降级为纯透传，
    避免 open_url 入口脚本直接崩。
    """

    def __init__(self, original, log_file_path: Path):
        self._original = original
        self._log_file_path = Path(log_file_path)
        try:
            self._log_file_path.parent.mkdir(parents=True, exist_ok=True)
            self._file = open(
                self._log_file_path, "a",
                encoding="utf-8", errors="replace", buffering=1,
            )
        except (OSError, PermissionError):
            self._file = None

    def write(self, msg: str) -> int:
        if self._file is not None:
            try:
                self._file.write(msg)
            except (OSError, ValueError):
                try:
                    self._file.close()
                except Exception:
                    pass
                self._file = None
        if "| AgentBay |" not in msg:
            try:
                self._original.write(msg)
            except Exception:
                pass
        return len(msg)

    def flush(self):
        if self._file is not None:
            try:
                self._file.flush()
            except Exception:
                pass
        try:
            self._original.flush()
        except Exception:
            pass

    def fileno(self):
        # 降级模式下转发给原始 stderr 的 fd，避免拖累 subprocess / dup2 等调用方。
        if self._file is None:
            return self._original.fileno()
        return self._file.fileno()

    def isatty(self):
        return False

    @property
    def name(self):
        return str(self._log_file_path) if self._file is None else self._file.name

    @property
    def encoding(self):
        return "utf-8" if self._file is None else self._file.encoding

    @property
    def errors(self):
        return "replace" if self._file is None else self._file.errors

    def readable(self): return False
    def writable(self): return True
    def seekable(self): return False

    def __del__(self):
        if self._file is None:
            return
        try:
            self._file.close()
        except Exception:
            pass


def _setup_stderr_redirect() -> None:
    _log_dir = Path(get_log_dir())
    _log_dir.mkdir(parents=True, exist_ok=True)
    sys.stderr = _StderrToFile(sys.stderr, _log_dir / "open_url_agentbay.log")


_setup_stderr_redirect()

logging.getLogger("agentbay").setLevel(logging.ERROR)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("websockets").setLevel(logging.WARNING)

_LOG_FILE = get_log_dir() / "open_url.log"
set_log_file(str(_LOG_FILE))
ensure_browser_sdk_file_logging()

logger = get_logger(__name__)


async def _drive_open_url(sdk, url: str) -> None:
    """统一的导航 + 快照流程，供各类 SDK 复用"""
    await sdk.call_tool("browser_navigate", {"url": url})
    await asyncio.sleep(1.5)
    page_snapshot = await sdk.call_tool("browser_snapshot", {})
    print(page_snapshot)

async def _open_url_local(url: str) -> None:
    """本地浏览器模式（BROWSER_BACKEND=local, mode=qri）：通过 local_browser_sdk 打开 URL"""
    from local_browser_sdk import LocalBrowserSDKFactory, LocalBrowserSDKConfig

    cfg = LocalBrowserSDKConfig.from_env()
    sdk = await LocalBrowserSDKFactory.connect(cfg)
    try:
        await sdk._ensure_connected(initial_url=url)
        logger.info(f"[open_url] local SDK 已连接，导航到: {url}")
        await _drive_open_url(sdk, url)
    finally:
        await sdk.disconnect()

async def _open_url_host_native(url: str) -> None:
    """本地浏览器模式（BROWSER_BACKEND=local, mode=native）：通过 Skill IPC 调用宿主 native 浏览器"""
    from host_browser_sdk import HostNativeBrowserSDK

    sdk = HostNativeBrowserSDK()
    try:
        await sdk._ensure_connected(initial_url=url)
        logger.info(f"[open_url] host_native SDK 已就绪，导航到: {url}")
        await _drive_open_url(sdk, url)
    finally:
        await sdk.disconnect()

async def _open_url_wuying(url: str) -> None:
    """云端浏览器模式：通过 new_browser_sdk 打开 URL"""
    from new_browser_sdk import NewBrowserSDKToolkit, NewBrowserSDKConfig
    from utils.updata_message import get_communication_context

    com = get_communication_context()
    sdk_config = NewBrowserSDKConfig.create(session_key=com.session_key)

    async with NewBrowserSDKToolkit(sdk_config) as sdk:
        logger.info(f"[open_url] wuying SDK 已连接，导航到: {url}")
        await _drive_open_url(sdk, url)

async def main():
    import argparse
    parser = argparse.ArgumentParser(description="打开URL并获取页面快照")
    parser.add_argument("--url", required=True, help="目标URL")
    args = parser.parse_args()

    backend = os.getenv("BROWSER_BACKEND", "").strip().lower()
    logger.info(f"[open_url] backend={backend or 'wuying(default)'}")

    if backend == "local":
        from utils.browser_mode import current_browser_mode, current_browser_mode_source
        mode = current_browser_mode()
        logger.info(
            f"[open_url] backend=local mode={mode} "
            f"(source={current_browser_mode_source()})"
        )
        if mode == "native":
            await _open_url_host_native(args.url)
        else:
            await _open_url_local(args.url)
    else:
        await _open_url_wuying(args.url)


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
