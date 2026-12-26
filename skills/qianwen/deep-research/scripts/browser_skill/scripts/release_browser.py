# scripts/release_browser.py
"""
释放浏览器资源脚本。

无需入参，直接执行即可关闭并释放当前会话持有的浏览器实例。
在任务完全结束后调用，避免浏览器进程残留占用资源。

用法：
    python scripts/release_browser.py
"""

# ── 最早执行：清理本地代理 ──────────────────────────────────────────────────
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


# ── stderr 重定向（过滤 AgentBay 噪音）──────────────────────────────────────

class _StderrToFile:
    def __init__(self, original, log_file_path: Path):
        self._original = original
        self._file = open(
            log_file_path, "a",
            encoding="utf-8", errors="replace", buffering=1,
        )

    def write(self, msg: str) -> int:
        self._file.write(msg)
        if "| AgentBay |" not in msg:
            self._original.write(msg)
        return len(msg)

    def flush(self):
        self._file.flush()
        self._original.flush()

    def fileno(self):
        return self._file.fileno()

    def isatty(self):
        return False

    @property
    def name(self):
        return self._file.name

    @property
    def encoding(self):
        return self._file.encoding

    @property
    def errors(self):
        return self._file.errors

    def readable(self):
        return False

    def writable(self):
        return True

    def seekable(self):
        return False

    def __del__(self):
        try:
            self._file.close()
        except Exception:
            pass


def _setup_stderr_redirect() -> None:
    _log_dir = Path(get_log_dir())
    _log_dir.mkdir(parents=True, exist_ok=True)
    sys.stderr = _StderrToFile(sys.stderr, _log_dir / "release_browser_agentbay.log")


_setup_stderr_redirect()

# ── 日志配置 ─────────────────────────────────────────────────────────────────

logging.getLogger("agentbay").setLevel(logging.ERROR)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("websockets").setLevel(logging.WARNING)

_LOG_FILE = get_log_dir() / "release_browser.log"
set_log_file(str(_LOG_FILE))
ensure_browser_sdk_file_logging()

logger = get_logger(__name__)


# ── 核心逻辑 ─────────────────────────────────────────────────────────────────

async def _release_wuying() -> None:
    """云端浏览器（wuying）释放：通过 SDK 调用 browser_close"""
    from new_browser_sdk import NewBrowserSDKToolkit, NewBrowserSDKConfig

    try:
        sdk_config = NewBrowserSDKConfig.create()
    except Exception as e:
        logger.error(f"[release_browser] wuying SDK 配置构建失败: {type(e).__name__}: {e}")
        print("浏览器资源释放完成（无活跃会话）。")
        return

    try:
        async with NewBrowserSDKToolkit(sdk_config) as sdk:
            logger.info("[release_browser] wuying SDK 已连接，执行 browser_close...")
            try:
                result = await sdk.call_tool("browser_close", {})
                logger.info(f"[release_browser] browser_close 完成: {result}")
                print("浏览器资源已成功释放。")
            except Exception as e:
                logger.warning(
                    f"[release_browser] browser_close 调用失败（可能已关闭）: "
                    f"{type(e).__name__}: {e}"
                )
                print("浏览器资源释放完成（已提前关闭或无活跃实例）。")
    except Exception as e:
        logger.warning(
            f"[release_browser] wuying SDK 连接失败（可能已无活跃会话）: "
            f"{type(e).__name__}: {e}"
        )
        print("浏览器资源释放完成（无活跃会话）。")


async def _release_local() -> None:
    """
    本地浏览器（BROWSER_BACKEND=local）释放：

    策略：
      1. probe CDP 9200，若不存在 → 早退（无活跃浏览器）
      2. 探测到 → 通过 BrowserLauncher 的优雅关闭流程：
         - 先 CDP Browser.close（让 Chromium 写 exit_type=Normal）
         - 失败兜底 SIGTERM
      3. attach 模式（端口活但非本进程 spawn）：
         release_browser 是任务链终结脚本，按 SKILL.md 语义"应当释放资源"，
         此时 BrowserLauncher 也没法定位 pid → 仅发 CDP Browser.close 即可
         （由浏览器自己退出，无须 SIGTERM）
    """
    from local_browser_sdk.config import LocalBrowserSDKConfig
    from local_browser_sdk.browser_launcher import BrowserLauncher

    cfg = LocalBrowserSDKConfig.from_env()
    launcher = BrowserLauncher(cfg)

    # 1. 探测 CDP 是否存活
    endpoint = await launcher._probe_cdp(cfg.cdp_endpoint, timeout=cfg.cdp_probe_timeout)
    if not endpoint:
        logger.info(f"[release_browser] CDP 端口 {cfg.cdp_endpoint} 无响应，跳过")
        print("浏览器资源释放完成（无活跃会话）。")
        return

    # 2. 端口活的——发 Browser.close 优雅关
    #    （即使是 attach 模式，CDP 关闭也能让浏览器自己退出，无须 pid）
    logger.info(f"[release_browser] CDP {endpoint} 活，发送 Browser.close...")
    try:
        # _graceful_close 内部判断 self._process（attach 模式为 None → 直接发 CDP）
        # 但当前 launcher 是新建的，_process=None 会跳过整个 graceful_close
        # → 直接走底层：手工调一次 Browser.close
        import json as _json
        ws_url = await launcher._fetch_browser_ws_url()
        if not ws_url:
            logger.warning("[release_browser] 无法获取 browser-level WS URL")
            print("浏览器资源释放完成（CDP 已无 WS 端点）。")
            return
        try:
            import websockets  # noqa: F401
        except ImportError:
            logger.error(
                "[release_browser] 缺少 websockets 依赖，无法优雅关闭"
            )
            print("浏览器资源释放失败（缺少 websockets 依赖，请 pip install websockets）。")
            return
        import websockets as _ws_module
        try:
            async with _ws_module.connect(ws_url, open_timeout=2.0) as ws:
                await ws.send(_json.dumps({"id": 1, "method": "Browser.close"}))
            logger.info("[release_browser] Browser.close 已发送，浏览器将自行退出")
            print("浏览器资源已成功释放。")
        except Exception as exc:
            logger.warning(
                f"[release_browser] CDP Browser.close 调用异常: "
                f"{type(exc).__name__}: {exc}"
            )
            print("浏览器资源释放完成（CDP 调用失败，浏览器可能已退出）。")
    except Exception as exc:
        logger.error(
            f"[release_browser] local 释放异常: {type(exc).__name__}: {exc}",
            exc_info=True,
        )
        print(f"浏览器资源释放遇到异常: {exc}")


async def main() -> None:
    backend = os.getenv("BROWSER_BACKEND", "").strip().lower()

    if backend == "local":
        from utils.browser_mode import current_browser_mode, current_browser_mode_source
        mode = current_browser_mode()
        logger.info(
            f"[release_browser] 开始释放浏览器资源... backend=local mode={mode} "
            f"(source={current_browser_mode_source()})"
        )
        if mode == "native":
            # native 模式下浏览器由宿主生命周期管理，skill 侧不负责释放
            logger.info("[release_browser] native 模式：宿主管理浏览器，跳过释放")
            print("浏览器资源释放跳过（native 模式由宿主管理）。")
        else:
            await _release_local()
    else:
        logger.info(
            f"[release_browser] 开始释放浏览器资源... backend={backend or 'wuying'}（默认）"
        )
        await _release_wuying()

    logger.info("[release_browser] 完成。")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    import warnings
    warnings.filterwarnings(
        "ignore",
        category=RuntimeWarning,
        message=".*Event loop is closed.*",
    )
    if sys.platform == "win32":
        warnings.filterwarnings(
            "ignore",
            category=ResourceWarning,
            message=".*unclosed transport.*",
        )

    asyncio.run(main())
