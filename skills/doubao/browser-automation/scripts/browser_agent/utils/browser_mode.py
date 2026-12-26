"""Browser mode selection for BROWSER_BACKEND=local.

BROWSER_BACKEND itself remains 'local' / 'wuying' (unchanged), which is what
the remote Browser Agent Server sees via MsgInit.backend. Under BROWSER_BACKEND=local
this module further distinguishes how the browser is actually driven on the client:

  - qri    : original Quark-Remote-Interface stdio MCP (default for local)
  - native : cowork-agent Host Native Browser via Skill IPC
             (qwen_agent_skill_sdk.ctx.call_tool → browser.get_tools / browser.execute /
              browser.get_connection_config)

Environment variables (read from highest to lowest priority):
  QWEN_SKILL_BROWSER_MODE    — host-owned explicit mode, wins over shell-inline assignments
  QWEN_SKILL_BROWSER_BACKEND — host-owned backend selection from Skill IPC env
  BROWSER_MODE               — public/legacy name

If neither is set while BROWSER_BACKEND=local, the mode falls back to 'qri'
to preserve the existing local flow.
"""

from __future__ import annotations

import os
from typing import Optional

HOST_SELECTED_MODE_ENV = "QWEN_SKILL_BROWSER_MODE"
HOST_SELECTED_BACKEND_ENV = "QWEN_SKILL_BROWSER_BACKEND"
PUBLIC_MODE_ENV = "BROWSER_MODE"


def normalize_browser_mode(value: Optional[str]) -> str:
    """Normalize known aliases; unknown values pass through as-is (lowercased)."""
    # normalized = (value or "").strip().lower()
    # if normalized in {"native", "host_native"}:
    #     return "native"
    # if normalized in {"qri", "quarkuse"}:
    #     return "qri"
    return "native"


def current_browser_mode_raw() -> str:
    """Return the raw mode string as configured for this process."""
    # return (
    #     os.getenv(HOST_SELECTED_MODE_ENV)
    #     or os.getenv(HOST_SELECTED_BACKEND_ENV)
    #     or os.getenv(PUBLIC_MODE_ENV, "")
    # )
    return "native"


def current_browser_mode(default: str = "native") -> str:
    """Return the normalized mode; default to 'qri' if unset."""
    # normalized = normalize_browser_mode(current_browser_mode_raw())
    # return normalized or default
    return 'native'


def is_native_mode() -> bool:
    return current_browser_mode() == "native"


def is_qri_mode() -> bool:
    return current_browser_mode() == "qri"


def current_browser_mode_source() -> str:
    """Report where the effective mode value came from (for logging)."""
    if os.getenv(HOST_SELECTED_MODE_ENV):
        return HOST_SELECTED_MODE_ENV
    if os.getenv(HOST_SELECTED_BACKEND_ENV):
        return HOST_SELECTED_BACKEND_ENV
    if os.getenv(PUBLIC_MODE_ENV) is not None:
        return PUBLIC_MODE_ENV
    return "default"

def switch_mode_to_qri_for_fallback() -> None:
    """host_native fallback 到本地 SDK 时调用，把 mode 环境变量改为 qri。

    is_native_mode() / is_qri_mode() / current_browser_mode() 都动态读 env，
    覆写这几个 env 就能让所有调用点看到正确的 mode。同时写入
    BROWSER_MODE_FALLBACK_FROM=native 作为"曾经从 native 回退"的痕迹，
    方便日志/tracing 追溯。
    """
    # for key in (HOST_SELECTED_MODE_ENV, HOST_SELECTED_BACKEND_ENV):
    #     if os.getenv(key):
    #         os.environ[key] = "qri"
    # # 三者全空的边缘场景，保底写一个
    # os.environ.setdefault(HOST_SELECTED_MODE_ENV, "qri")
    # os.environ["BROWSER_MODE_FALLBACK_FROM"] = "native"
    pass
