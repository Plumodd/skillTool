"""Skill IPC adapter for cowork-agent's Host Native Browser capability."""

from __future__ import annotations

import asyncio
import os
from typing import Any, Callable, Optional

from utils.logging_setup import get_logger
from utils.native_ipc_trace import trace_native_ipc


CallTool = Callable[[str, dict[str, Any]], Any]
logger = get_logger(__name__)

_TERMINAL_PREVIEW_ERRORS = {
    "sidebar_host_unavailable", "target_lost", "preview_control_stopped",
    "preview_result_invalid", "preview_unavailable", "cancelled_by_user",
}


def _load_call_tool() -> CallTool:
    from qwen_agent_skill_sdk import ctx

    return ctx.call_tool


class HostNativeBrowserSDK:
    """Expose Host Native Browser actions through the executor SDK interface."""

    _active_backend = "host_native"

    def __init__(self, call_tool: Optional[CallTool] = None, task_cycle_id: str = "", *, new_tab: bool = False) -> None:
        self._call_tool = call_tool or _load_call_tool()
        self._tools: Optional[list[dict[str, Any]]] = None
        self._initial_url = ""
        self._has_browser_context = False
        self._new_tab = new_tab
        self._initial_creation_attempted = False
        self._terminal_error: Optional[str] = None
        self._release_attempted = False
        self._task_cycle_id = task_cycle_id.strip() if isinstance(task_cycle_id, str) else ""

    async def __aenter__(self) -> "HostNativeBrowserSDK":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.disconnect()

    async def _ipc_call(
        self,
        method: str,
        params: dict[str, Any],
    ) -> Any:
        call_tool = self._call_tool
        if call_tool is None:
            raise RuntimeError("HostNativeBrowserSDK is disconnected")
        logger.info(
            "[HostNativeBrowserSDK] Skill IPC call start "
            f"method={method} "
            f"action={params.get('action', '') if isinstance(params, dict) else ''}"
        )
        trace_native_ipc(
            "skill_ipc_call_start",
            method=method,
            action=params.get("action", "") if isinstance(params, dict) else "",
            command_id=params.get("command_id", "") if isinstance(params, dict) else "",
            params_keys=sorted(str(key) for key in params.keys()) if isinstance(params, dict) else [],
        )
        try:
            result = await asyncio.to_thread(call_tool, method, params)
        except Exception as exc:
            logger.error(
                "[HostNativeBrowserSDK] Skill IPC call failed "
                f"method={method} "
                f"action={params.get('action', '') if isinstance(params, dict) else ''}: "
                f"{type(exc).__name__}: {exc}",
                exc_info=True,
            )
            trace_native_ipc(
                "skill_ipc_call_error",
                method=method,
                action=params.get("action", "") if isinstance(params, dict) else "",
                command_id=params.get("command_id", "") if isinstance(params, dict) else "",
                error_type=type(exc).__name__,
                error=str(exc),
            )
            raise
        logger.info(
            "[HostNativeBrowserSDK] Skill IPC call complete "
            f"method={method} "
            f"result_type={type(result).__name__}"
        )
        trace_native_ipc(
            "skill_ipc_call_complete",
            method=method,
            result_type=type(result).__name__,
            result_summary=_summarize_ipc_result(result),
        )
        return result

    async def _ensure_connected(self, initial_url: str = "") -> None:
        # Keep connection setup side-effect free. Tool discovery is performed by
        # NewExecutorToolkit.init_tools() so native matches the QRI flow:
        # fetch tools -> MsgInit.tools -> remote tool_call -> call_tool().
        if isinstance(initial_url, str) and initial_url.strip():
            self._initial_url = initial_url.strip()
        if self._call_tool is None:
            raise RuntimeError("HostNativeBrowserSDK is disconnected")

    async def fetch_tools(self) -> list[dict[str, Any]]:
        if self._tools is not None:
            return self._tools
        response = await self._ipc_call("browser.get_tools", {})
        if not isinstance(response, dict):
            raise TypeError("browser.get_tools response must be an object")
        if "tools" not in response:
            raise ValueError("browser.get_tools response is missing tools")
        tools = response["tools"]
        if not isinstance(tools, list):
            raise TypeError("browser.get_tools response tools must be a list")
        self._tools = tools
        logger.info(
            "[HostNativeBrowserSDK] browser.get_tools loaded "
            f"tool_count={len(tools)}"
        )
        trace_native_ipc(
            "browser_get_tools_loaded",
            tool_count=len(tools),
            tools=[tool.get("name", "") for tool in tools if isinstance(tool, dict)],
        )
        return tools

    async def fetch_connection_config(self) -> dict[str, Any]:
        response = await self._ipc_call(
            "browser.get_connection_config",
            _connection_config_hint_from_env(),
        )
        if not isinstance(response, dict):
            raise TypeError("browser.get_connection_config response must be an object")
        server_url = response.get("server_url")
        headers = response.get("headers", {})
        reject_unauthorized_tls = response.get("reject_unauthorized_tls", True)
        if not isinstance(server_url, str) or not server_url:
            raise ValueError("browser.get_connection_config response is missing server_url")
        if not isinstance(headers, dict):
            raise TypeError("browser.get_connection_config headers must be an object")
        if not isinstance(reject_unauthorized_tls, bool):
            raise TypeError("browser.get_connection_config reject_unauthorized_tls must be a boolean")
        logger.info(
            "[HostNativeBrowserSDK] browser.get_connection_config loaded "
            f"server_url={server_url} "
            f"header_keys={sorted(str(key) for key in headers.keys())} "
            f"reject_unauthorized_tls={reject_unauthorized_tls}"
        )
        trace_native_ipc(
            "browser_get_connection_config_loaded",
            server_url=server_url,
            header_keys=sorted(str(key) for key in headers.keys()),
            reject_unauthorized_tls=reject_unauthorized_tls,
        )
        return {
            "server_url": server_url,
            "headers": {str(key): str(value) for key, value in headers.items()},
            "reject_unauthorized_tls": reject_unauthorized_tls,
        }

    async def call_tool(
        self,
        tool_name: str,
        tool_args: dict[str, Any],
        timeout: Optional[float] = None,
        command_id: Optional[str] = None,
    ) -> dict[str, Any]:
        # Host owns timeout and retry policy; executor timeout is not forwarded.
        del timeout
        if self._terminal_error:
            raise RuntimeError(self._terminal_error)
        if self._new_tab and self._initial_creation_attempted and not self._has_browser_context:
            raise RuntimeError('Initial tab creation was not confirmed; do not retry creation')
        if not isinstance(tool_name, str) or not tool_name:
            raise ValueError("tool_name must be a non-empty string")
        if not isinstance(tool_args, dict):
            raise TypeError("tool_args must be an object")

        if self._new_tab and not self._has_browser_context and tool_name == 'browser_tab_select':
            raise RuntimeError('This task requires a new initial tab; observe the initial page or create a tab instead of selecting an old tab')
        if self._new_tab and not self._has_browser_context and tool_name == 'browser_navigate':
            tool_name = 'browser_tab_new'
            tool_args = {'url': tool_args.get('url') or self._initial_url, 'foreground': True}
        if self._new_tab and not self._has_browser_context and tool_name == 'browser_tab_new':
            tool_args = {**tool_args, 'foreground': True}
        normalized_args = _normalize_native_tool_args(tool_name, tool_args)

        params: dict[str, Any] = {
            "action": tool_name,
            "params": normalized_args,
        }
        if command_id:
            params["command_id"] = command_id
        if self._task_cycle_id:
            params["task_cycle_id"] = self._task_cycle_id

        await self._bootstrap_initial_page_if_needed(tool_name, command_id)

        logger.info(
            "[HostNativeBrowserSDK] browser.execute start "
            f"action={tool_name} "
            f"command_id={command_id or ''}"
        )
        trace_native_ipc(
            "browser_execute_start",
            action=tool_name,
            command_id=command_id or "",
            tool_arg_keys=sorted(str(key) for key in normalized_args.keys()),
            url=normalized_args.get("url", ""),
            need_screenshot=normalized_args.get("needScreenshot", False),
        )
        if tool_name == "browser_batch_actions":
            trace_native_ipc(
                "browser_execute_input",
                action=tool_name,
                command_id=command_id or "",
                params=_sanitize_browser_action_params(normalized_args),
            )
        try:
            if self._new_tab and not self._has_browser_context and tool_name == 'browser_tab_new':
                self._initial_creation_attempted = True
            result = await self._ipc_call("browser.execute", params)
        except Exception as exc:
            trace_native_ipc(
                "browser_execute_exception",
                action=tool_name,
                command_id=command_id or "",
                error_type=type(exc).__name__,
                error=str(exc),
            )
            raise
        if not isinstance(result, dict):
            raise TypeError("browser.execute response must be an object")
        logger.info(
            "[HostNativeBrowserSDK] browser.execute complete "
            f"action={tool_name} "
            f"ok={result.get('ok')} "
            f"status={result.get('status')} "
            f"duration_ms={result.get('duration_ms')}"
        )
        trace_native_ipc(
            "browser_execute_complete",
            action=tool_name,
            command_id=command_id or "",
            ok=result.get("ok"),
            status=result.get("status"),
            duration_ms=result.get("duration_ms"),
            text_len=len(str(result.get("text", "") or "")),
            content_count=len(result.get("content", []) if isinstance(result.get("content"), list) else []),
            error=result.get("error") if isinstance(result.get("error"), dict) else None,
        )
        if result.get("ok") is True and _action_establishes_browser_context(tool_name):
            self._has_browser_context = True
        self._remember_terminal_failure(result)
        return result

    def _remember_terminal_failure(self, result: Any) -> None:
        if not isinstance(result, dict) or result.get("ok") is not False:
            return
        error = result.get("error")
        if isinstance(error, dict) and error.get("code") in _TERMINAL_PREVIEW_ERRORS:
            self._terminal_error = _format_failure_for_error(result)

    async def get_desktop_url(self) -> str:
        return ""

    async def release_control(self, reason: str = "browser_agent_task_finished") -> dict[str, Any]:
        if self._release_attempted:
            return {
                "protocol": "browser_skill_release_result",
                "version": 1,
                "action": "browser_handoff_to_user",
                "status": "success",
                "ok": True,
                "duration_ms": 0,
                "skipped": "already_released",
            }
        if self._call_tool is None:
            return {
                "protocol": "browser_skill_release_result",
                "version": 1,
                "action": "browser_handoff_to_user",
                "status": "success",
                "ok": True,
                "duration_ms": 0,
                "skipped": "disconnected",
            }

        self._release_attempted = True
        logger.info(
            "[HostNativeBrowserSDK] browser.release start "
            f"reason={reason}"
        )
        trace_native_ipc(
            "browser_release_start",
            reason=reason,
        )
        result = await self._ipc_call("browser.release", {"reason": reason})
        if not isinstance(result, dict):
            raise TypeError("browser.release response must be an object")
        logger.info(
            "[HostNativeBrowserSDK] browser.release complete "
            f"ok={result.get('ok')} "
            f"status={result.get('status')} "
            f"duration_ms={result.get('duration_ms')}"
        )
        trace_native_ipc(
            "browser_release_complete",
            ok=result.get("ok"),
            status=result.get("status"),
            changed=result.get("changed"),
            released_control=result.get("released_control"),
            duration_ms=result.get("duration_ms"),
            error=result.get("error") if isinstance(result.get("error"), dict) else None,
        )
        return result

    async def disconnect(self) -> None:
        self._call_tool = None
        self._tools = None
        self._initial_url = ""
        self._has_browser_context = False

    async def _bootstrap_initial_page_if_needed(
        self,
        tool_name: str,
        command_id: Optional[str],
    ) -> None:
        if self._terminal_error:
            raise RuntimeError(self._terminal_error)
        if self._has_browser_context:
            return
        if not self._initial_url:
            return
        if not _action_requires_current_page(tool_name):
            return

        logger.info(
            "[HostNativeBrowserSDK] bootstrap initial page before current-page action "
            f"action={tool_name} "
            f"url={self._initial_url}"
        )
        trace_native_ipc(
            "browser_initial_page_bootstrap_start",
            trigger_action=tool_name,
            command_id=command_id or "",
            url=self._initial_url,
        )
        if self._new_tab:
            self._initial_creation_attempted = True
        result = await self._ipc_call("browser.execute", {
            "action": "browser_tab_new" if self._new_tab else "browser_navigate",
            "params": {
                "url": self._initial_url,
                **({"foreground": True} if self._new_tab else {"needScreenshot": False}),
            },
            **({"command_id": f"{command_id}:bootstrap"} if command_id else {}),
            **({"task_cycle_id": self._task_cycle_id} if self._task_cycle_id else {}),
        })
        ok = isinstance(result, dict) and result.get("ok") is True
        self._remember_terminal_failure(result)
        if ok:
            self._has_browser_context = True
        trace_native_ipc(
            "browser_initial_page_bootstrap_complete",
            trigger_action=tool_name,
            command_id=command_id or "",
            ok=ok,
            status=result.get("status") if isinstance(result, dict) else None,
            error=result.get("error") if isinstance(result, dict) else None,
            result_summary=_summarize_ipc_result(result),
        )
        if not ok:
            raise RuntimeError(
                "initial browser page bootstrap failed: "
                f"{_format_failure_for_error(result)}"
            )


def _summarize_ipc_result(result: Any) -> dict[str, Any]:
    if not isinstance(result, dict):
        return {}
    summary: dict[str, Any] = {}
    for key in ("ok", "status", "action", "duration_ms"):
        if key in result:
            summary[key] = result.get(key)
    if "tools" in result and isinstance(result["tools"], list):
        summary["tool_count"] = len(result["tools"])
    if "server_url" in result:
        summary["server_url"] = result.get("server_url")
        headers = result.get("headers", {})
        if isinstance(headers, dict):
            summary["header_keys"] = sorted(str(key) for key in headers.keys())
    if "text" in result:
        summary["text_len"] = len(str(result.get("text", "") or ""))
    if "content" in result and isinstance(result["content"], list):
        summary["content_count"] = len(result["content"])
    if "error" in result and isinstance(result["error"], dict):
        error = result["error"]
        summary["error"] = {
            "code": error.get("code"),
            "message": error.get("message"),
        }
    elif "error" in result:
        summary["error"] = result.get("error")
    return summary


def _format_failure_for_error(result: Any) -> str:
    if not isinstance(result, dict):
        return f"non-object result {type(result).__name__}"
    error = result.get("error")
    if isinstance(error, dict):
        code = str(error.get("code") or "").strip()
        message = str(error.get("message") or "").strip()
        if code and message:
            return f"{code}: {message}"
        if code:
            return code
        if message:
            return message
    text = str(result.get("text") or "").strip()
    if text:
        return text
    status = str(result.get("status") or "").strip()
    return status or "unknown failure"


def _sanitize_browser_action_params(value: Any) -> Any:
    """Keep native action params inspectable without dumping large/binary fields."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        if len(value) <= 4000:
            return value
        return value[:4000] + f"...[truncated,len={len(value)}]"
    if isinstance(value, list):
        return [_sanitize_browser_action_params(item) for item in value[:20]]
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            key_lower = key_str.lower()
            if any(token in key_lower for token in (
                "authorization",
                "cookie",
                "password",
                "secret",
                "token",
            )):
                sanitized[key_str] = "<redacted>"
            elif key_lower in {"data", "image", "screenshot", "base64"} and isinstance(item, str):
                sanitized[key_str] = f"<redacted,len={len(item)}>"
            else:
                sanitized[key_str] = _sanitize_browser_action_params(item)
        return sanitized
    return repr(value)[:4000]


def _action_requires_current_page(action: str) -> bool:
    return action in {
        "browser_snapshot",
        "browser_snapshot_html",
        "browser_take_screenshot",
        "browser_observe_elements_within_viewport",
        "browser_evaluate",
        "browser_inspect_form",
        "browser_fill_form",
    }


def _normalize_native_tool_args(action: str, args: dict[str, Any]) -> dict[str, Any]:
    """Drop Browser Agent Server display-only fields before strict Host IPC validation."""
    if action != "browser_evaluate":
        return args

    allowed = {
        "expression",
        "script",
        "function",
        "await_promise",
        "use_main_world",
        "arg",
        "ref",
        "needScreenshot",
    }
    return {key: value for key, value in args.items() if key in allowed}


def _action_establishes_browser_context(action: str) -> bool:
    if _action_requires_current_page(action):
        return True
    return action in {
        "browser_navigate",
        "browser_tab_new",
        "browser_tab_select",
        "browser_click",
        "browser_click_coords",
        "browser_double_click",
        "browser_drag",
        "browser_drag_coords",
        "browser_hover",
        "browser_press_key",
        "browser_scroll_load_more",
        "browser_select_option",
        "browser_type",
    }


def _connection_config_hint_from_env() -> dict[str, Any]:
    """Pass official skill Browser Agent Server hints to Host for validation."""
    hint: dict[str, Any] = {}
    server_url = os.getenv("BROWSER_AGENT_SERVER_URL", "").strip()
    server_host = os.getenv("BROWSER_AGENT_SERVER_HOST", "").strip().strip('"').strip("'")
    api_key = (
        os.getenv("BROWSER_AGENT_API_NAME", "").strip()
        or os.getenv("API_KEY", "").strip()
    )
    if server_url:
        hint["server_url"] = server_url
    elif server_host:
        hint["server_host"] = server_host
    if api_key:
        hint["api_key"] = api_key
    return hint
