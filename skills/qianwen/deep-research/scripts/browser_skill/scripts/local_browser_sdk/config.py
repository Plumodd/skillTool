"""
LocalBrowserSDKConfig - 本地浏览器 SDK 配置

环境变量约定：
- BROWSER_BACKEND=local        触发本地模式（new_run_task.py 入口判断）
- LOCAL_CDP_ENDPOINT           CDP HTTP 根（默认 http://127.0.0.1:9200，对齐 cowork-agent）
- LOCAL_SDK_BROWSER            浏览器类型 quark|chrome|edge|qwen（默认 quark）
- LOCAL_SDK_BROWSER_EXECUTABLE 显式指定浏览器可执行路径，跳过自动发现
- LOCAL_SDK_HEADLESS           是否 headless 启动（默认 false）
- LOCAL_SDK_VIEWPORT_W/H       视窗尺寸（默认 1280x800）
- LOCAL_NPX_REGISTRY           npm registry（默认 anpm.alibaba-inc.com）
- LOCAL_NPX_PACKAGE            QRI 包名 + 版本（默认与 cowork-agent 一致）
- LOCAL_SDK_TOOL_TIMEOUT       工具调用超时（默认 45s）
- LOCAL_SDK_SCREENSHOT_TIMEOUT 截图超时（默认 12s）
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name, "").strip().lower()
    if not value:
        return default
    return value in {"1", "true", "yes", "y", "on"}


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name, "").strip()
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name, "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _default_output_root() -> Path:
    """SDK 产物默认目录：库内 output/deep-research/local_browser_sdk，不写系统临时目录。"""
    try:
        from utils.paths import get_lib_root
        return get_lib_root() / "output" / "deep-research" / "local_browser_sdk"
    except Exception:
        return Path(__file__).resolve().parents[4] / "output" / "deep-research" / "local_browser_sdk"


@dataclass
class LocalBrowserSDKConfig:
    backend: str = "local"

    # ── CDP / 浏览器 ────────────────────────────────────────────────
    cdp_endpoint: str = "http://127.0.0.1:9200"  # ★ 对齐 cowork-agent BrowserLauncher CDP_PORT=9200
    # browser_type 空表示"未指定"，走 DEFAULT_BROWSER_PRIORITY 自动发现；
    # 非空则表示用户显式选定，只试这一个（不 fallback）。对齐 TS 侧 config.app 的语义。
    browser_type: str = ""
    browser_executable: str = ""  # 显式路径，空则自动发现
    headless: bool = False
    viewport_width: int = 1280
    viewport_height: int = 800
    launch_timeout: float = 15.0  # 对齐 LAUNCH_URL_TIMEOUT_MS
    cdp_probe_timeout: float = 1.0  # 对齐 probeCdpHttp

    # ── 浏览器关闭策略 ──────────────────────────────────────────────
    # 仅关闭"自己启动的"浏览器；attach 到已有进程的不关闭
    close_browser_on_exit: bool = True

    # ── MCP / npx ───────────────────────────────────────────────────
    npx_registry: str = "https://registry.npmjs.org"
    npx_package: str = "@public/browser-remote-interface@0.1.2-beta.8"  # ★ 与 cowork-agent 同一版本
    # npx_package: str = "@public/browser-remote-interface@0.1.2-beta.16"  # ★ 与 cowork-agent 同一版本
    caps: str = "vision,custom"
    output_root: Path = field(default_factory=_default_output_root)

    # ── 调用超时 ───────────────────────────────────────────────────
    tool_timeout: float = 45.0
    screenshot_timeout: float = 40.0
    restart_timeout: float = 20.0
    max_restarts_per_task: int = 3
    disable_action_screenshot: bool = True
    degrade_window_seconds: float = 60.0
    degrade_cdp_timeout_threshold: int = 2
    kill_on_tool_timeout: bool = True

    @classmethod
    def from_env(cls) -> "LocalBrowserSDKConfig":
        # output_root 优先用 LOCAL_BROWSER_SDK_OUTPUT_ROOT，再回退库内 output 目录
        output_root = os.getenv("LOCAL_BROWSER_SDK_OUTPUT_ROOT", "").strip()
        if output_root:
            out_path = Path(output_root).resolve()
        else:
            try:
                from utils.paths import get_mcp_output_dir
                out_path = get_mcp_output_dir()
            except Exception:
                out_path = _default_output_root()

        return cls(
            backend="local",
            cdp_endpoint=os.getenv(
                "LOCAL_CDP_ENDPOINT", "http://127.0.0.1:9200"
            ),
            browser_type=os.getenv(
                "LOCAL_SDK_BROWSER", os.getenv("BROWSER_TYPE", "")
            ).strip().lower(),
            browser_executable=os.getenv("LOCAL_SDK_BROWSER_EXECUTABLE", "").strip(),
            headless=_env_bool("LOCAL_SDK_HEADLESS", False),
            viewport_width=_env_int("LOCAL_SDK_VIEWPORT_W", 1280),
            viewport_height=_env_int("LOCAL_SDK_VIEWPORT_H", 800),
            launch_timeout=_env_float("LOCAL_SDK_LAUNCH_TIMEOUT", 15.0),
            cdp_probe_timeout=_env_float("LOCAL_SDK_CDP_PROBE_TIMEOUT", 1.0),
            close_browser_on_exit=_env_bool("LOCAL_SDK_CLOSE_ON_EXIT", True),
            npx_registry=os.getenv(
                "LOCAL_NPX_REGISTRY", "https://registry.npmjs.org"
            ),
            npx_package=os.getenv(
                "LOCAL_NPX_PACKAGE", "@public/browser-remote-interface@0.1.2-beta.8"
                # "LOCAL_NPX_PACKAGE", "@public/browser-remote-interface@0.1.2-beta.16"
            ),
            caps=os.getenv("LOCAL_SDK_CAPS", "vision,custom"),
            output_root=out_path,
            tool_timeout=_env_float("LOCAL_SDK_TOOL_TIMEOUT", 45.0),
            screenshot_timeout=_env_float("LOCAL_SDK_SCREENSHOT_TIMEOUT", 40.0),
            restart_timeout=_env_float("LOCAL_SDK_RESTART_TIMEOUT", 20.0),
            max_restarts_per_task=_env_int("LOCAL_SDK_MAX_RESTARTS_PER_TASK", 3),
            disable_action_screenshot=_env_bool(
                "LOCAL_SDK_DISABLE_ACTION_SCREENSHOT", True
            ),
            degrade_window_seconds=_env_float(
                "LOCAL_SDK_DEGRADE_WINDOW_SECONDS", 60.0
            ),
            degrade_cdp_timeout_threshold=_env_int(
                "LOCAL_SDK_DEGRADE_CDP_TIMEOUT_THRESHOLD", 2
            ),
            kill_on_tool_timeout=_env_bool("LOCAL_SDK_KILL_ON_TOOL_TIMEOUT", True),
        )
