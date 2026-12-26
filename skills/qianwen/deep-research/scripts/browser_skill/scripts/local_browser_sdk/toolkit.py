"""
LocalBrowserSDK - 本地浏览器 SDK 工具包

对外接口对齐 NewBrowserSDKToolkit（task_runner.run 调用的方法集）：
  - fetch_tools() / get_all_tools_schema() / get_tools_by_names(names)
  - call_tool(tool_name, tool_args, timeout, command_id) -> str
  - get_info() -> dict（带 backend="local"）
  - get_desktop_url() -> ""（local 永远空）
  - is_alive 属性
  - _active_backend = "local"
  - disconnect()  / __aenter__ / __aexit__

同时负责浏览器进程的关闭（通过 BrowserLauncher）。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .browser_launcher import BrowserLauncher
from .config import LocalBrowserSDKConfig
from .mcp_process import ManagedStdioMcpProcess

logger = logging.getLogger(__name__)


# ★ 动作类工具：默认禁用附加截图（截图通过单独的 browser_take_screenshot 调用获得）
_ACTION_TOOLS = {
    # "browser_click",
    # "browser_type",
    # "browser_navigate",
    # "browser_resize",
    # "browser_press_key",
    # "browser_hover",
    # "browser_select_option",
    # "browser_tab_select",
    # "browser_tab_new",
    # "browser_mouse_click_xy",
    # "browser_type_xy",
}


def _convert_mcp_tool(mcp_tool: dict) -> dict:
    """MCP tool schema → NewBrowserSDKToolkit 兼容格式"""
    name = mcp_tool.get("name", "")
    description = mcp_tool.get("description", "")
    input_schema = mcp_tool.get("inputSchema", {})
    properties = input_schema.get("properties", {})
    required_list = input_schema.get("required", [])

    parameters: Dict[str, Any] = {}
    for prop_name, prop_info in properties.items():
        param: Dict[str, Any] = {
            "type": prop_info.get("type", "string"),
            "description": prop_info.get("description", ""),
            "required": prop_name in required_list,
        }
        for extra in ("enum", "items", "default"):
            if extra in prop_info:
                param[extra] = prop_info[extra]
        parameters[prop_name] = param

    return {
        "name": name,
        "description": description,
        "parameters": parameters,
    }


class LocalBrowserSDK:
    """
    与 NewBrowserSDKToolkit 接口对齐的本地浏览器 SDK。

    负责：
      - 持有 BrowserLauncher（管理浏览器进程）
      - 持有 ManagedStdioMcpProcess（QRI MCP 子进程）
      - 提供工具列表 / 工具调用 / 信息查询 / 关闭
    """

    def __init__(
        self,
        process: ManagedStdioMcpProcess,
        launcher: BrowserLauncher,
        config: LocalBrowserSDKConfig,
    ):
        self._process = process
        self._launcher = launcher
        self._config = config
        self._all_tools_schema: Optional[List[dict]] = None
        # ★ 对齐 SDK 接口
        self._active_backend = config.backend

    # ── 上下文管理 ─────────────────────────────────────────────────

    async def __aenter__(self) -> "LocalBrowserSDK":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.disconnect()

    # ── 健康状态 ─────────────────────────────────────────────────

    @property
    def is_alive(self) -> bool:
        return self._process.is_alive

    # ── 兼容 NewBrowserSDKToolkit 的 _ensure_connected ────────────

    async def _ensure_connected(self, initial_url: str = "") -> None:
        """
        签名兼容 NewBrowserSDKToolkit._ensure_connected。
        本地 SDK 在 factory.connect() 时已经完成连接，此处仅做幂等校验。
        initial_url 暂不主动 navigate（由服务端通过 browser_navigate 工具触发）。
        """
        if not self.is_alive:
            raise RuntimeError("LocalBrowserSDK 未连接")
        if initial_url:
            logger.debug(
                "[LocalBrowserSDK] _ensure_connected 忽略 initial_url=%s "
                "（由服务端 browser_navigate 触发）", initial_url
            )

    # ── 工具集 ───────────────────────────────────────────────────

    async def fetch_tools(self) -> List[dict]:
        raw_tools = await self._process.list_tools()
        self._all_tools_schema = [_convert_mcp_tool(tool) for tool in raw_tools]
        logger.info(
            "[LocalBrowserSDK] fetched %s tools", len(self._all_tools_schema)
        )
        return self._all_tools_schema

    def get_all_tools_schema(self) -> List[dict]:
        if self._all_tools_schema is None:
            logger.warning("[LocalBrowserSDK] call fetch_tools() first")
            return []
        return self._all_tools_schema

    def get_tools_by_names(self, names: "set[str] | list[str]") -> List[dict]:
        all_tools = self.get_all_tools_schema()
        name_set = set(names)
        return [tool for tool in all_tools if tool.get("name") in name_set]

    async def call_tool(
        self,
        tool_name: str,
        tool_args: Dict[str, Any],
        timeout: Optional[float] = None,
        command_id: Optional[str] = None,
    ) -> str:
        args = dict(tool_args or {})
        if (
            self._config.disable_action_screenshot
            and tool_name in _ACTION_TOOLS
            and args.get("needScreenshot")
        ):
            # logger.info(
            #     "[LocalBrowserSDK] 移除动作工具附加截图 tool=%s command_id=%s",
            #     tool_name, command_id,
            # )
            args["needScreenshot"] = False

        # logger.info(
        #     "[LocalBrowserSDK] → %s args=%s command_id=%s timeout=%s",
        #     tool_name, args, command_id, timeout,
        # )
        try:
            result = await self._process.call_tool(tool_name, args, timeout=timeout)
            logger.debug("[LocalBrowserSDK] ← %s len=%s", tool_name, len(result))
            return result
        except Exception as exc:
            logger.error(
                "[LocalBrowserSDK] %s failed: %s", tool_name, exc, exc_info=True
            )
            return f"[mcp_error] {tool_name} failed: {type(exc).__name__}: {exc}"

    # ── 信息查询 ─────────────────────────────────────────────────

    async def get_info(self) -> dict:
        return {
            "backend": self._config.backend,
            "_backend": self._config.backend,
            "cdp_endpoint": self._config.cdp_endpoint,
            "browser_type": self._launcher.browser_type,
            "browser_attached": self._launcher.is_attached,
            "browser_pid": self._launcher.pid,
            "mcp_pid": self._process.pid,
            "mcp_alive": self._process.is_alive,
            "output_dir": str(self._process.output_dir),
            "mcp_log_file": str(self._process.log_file),
            "restart_count": self._process.restart_count,
            "degraded_reason": self._process.degraded_reason,
            "late_response_count": self._process.late_response_count,
            "tool_timeout": self._process.last_tool_timeout,
        }

    async def get_desktop_url(self) -> str:
        """本地模式无远程桌面，永远返回空"""
        return ""

    # ── 关闭 ────────────────────────────────────────────────────

    async def disconnect(self, *, keep_browser: bool = True) -> None:
        """
        关闭 MCP 子进程。默认保留浏览器进程，由主模型显式调用 release_browser.py 关闭。

        Args:
            keep_browser:
              True（默认，对齐 SKILL.md 规则）：仅关 MCP，保留浏览器进程。
                   browser-skill 任何任务结束都不主动关浏览器
                   （含 success / takeover / failure 三种场景），下次任务续跑时
                   BrowserLauncher 会探测到 9200 端口仍活，直接 attach，复用登录态。
                   整条任务链结束时由主模型显式 `python scripts/release_browser.py` 关闭。
              False：同步关浏览器。仅 release_browser.py 等"显式释放"路径使用。
        """
        try:
            await self._process.stop()
        except Exception as exc:
            logger.warning("[LocalBrowserSDK] MCP stop 异常: %s", exc)

        if keep_browser:
            logger.info(
                "[LocalBrowserSDK] keep_browser=True 保留浏览器进程 "
                "pid=%s endpoint=%s（下次任务可 attach 复用登录态；"
                "主模型决定何时调用 release_browser.py 关闭）",
                self._launcher.pid, self._launcher.endpoint,
            )
            return

        try:
            await self._launcher.close()
        except Exception as exc:
            logger.warning("[LocalBrowserSDK] BrowserLauncher close 异常: %s", exc)

    async def close_browser(self) -> dict:
        """
        显式关闭浏览器进程，供 release_browser.py 调用。

        Returns:
          {"closed": bool, "reason": str}
            - closed=True：浏览器已被关闭（spawn 模式）
            - closed=False：浏览器未被关闭（attach 模式 / 不存在 / 配置禁止）
        """
        if self._launcher.is_attached:
            logger.info(
                "[LocalBrowserSDK] close_browser: attach 模式，不关闭已有进程"
                "（非本进程 spawn，无权关）"
            )
            return {"closed": False, "reason": "attached_external_process"}
        if not self._launcher.pid:
            return {"closed": False, "reason": "no_process"}
        try:
            await self._launcher.close()
            return {"closed": True, "reason": "ok"}
        except Exception as exc:
            logger.warning("[LocalBrowserSDK] close_browser 异常: %s", exc)
            return {"closed": False, "reason": f"error: {exc}"}
