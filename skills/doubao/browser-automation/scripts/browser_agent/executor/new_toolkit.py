# scripts/executor/new_toolkit.py
"""
NewExecutorToolkit - 基于 new_browser_sdk 的 executor 层工具管理

职责：
  - 定义工具白名单（与原 ExecutorToolkit 保持一致）
  - 从 NewBrowserSDKToolkit 按白名单过滤工具 schema
  - 统一 tool schema 格式转换（MCP 原始格式 → Agent Server 格式）
  - 转发 call_tool 给 SDK 层
  - 供 NewWsLocalLoop 使用

工具过滤层级：
  new_browser_sdk (全量工具，fetch_tools 触发懒连接)
    ↓ _convert_tool_schema()
  格式统一层（inputSchema → parameters）
    ↓ 白名单过滤
  NewExecutorToolkit (过滤层，决定暴露哪些工具)
    ↓ get_tools_schema()
  NewWsLocalLoop → Agent Server
"""
import asyncio
import uuid
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

if TYPE_CHECKING:
    from new_browser_sdk import NewBrowserSDKToolkit

from executor import tool_alias_v2
from executor.protocol import MsgToolResult
from host_browser_sdk.result_adapter import browser_skill_result_to_msg, host_native_exception_to_msg
from utils.logging_setup import get_logger

logger = get_logger(__name__)
# 只写文件，不往控制台冒泡（避免刷屏）
logger.propagate = False


# ── 工具白名单定义（与原 executor/toolkit.py 保持一致）──────────────────────

# 基础工具集（非 GUI 模式）
BASE_TOOLS: Set[str] = {
    # 标签页
    "browser_tab_list",
    "browser_tab_select",
    "browser_tab_close",
    "browser_tab_new",
    # 导航
    "browser_navigate",
    # "browser_navigate_back",
    # "browser_navigate_forward",
    # 窗口
    "browser_close",
    "browser_resize",
    # 交互
    "browser_click",
    "browser_type",
    "browser_press_key",
    "browser_select_option",
    "browser_hover",
    "browser_drag",
    # 脚本
    "browser_evaluate",
    # 资源嗅探
    "browser_resouce_sniff",
    # "browser_resource_sniff",

    # 滚动加载
    "browser_scroll_load_more",
}

# GUI 扩展工具集（坐标操作，需要截图配合）
GUI_EXTRA_TOOLS: Set[str] = {
    "browser_mouse_click_xy",
    "browser_type_xy",
}

# 完整 GUI 工具集
GUI_TOOLS: Set[str] = BASE_TOOLS | GUI_EXTRA_TOOLS


# ── schema 格式转换 ───────────────────────────────────────────────────────────

def _convert_tool_schema(raw: dict) -> dict:
    """
    将 new_browser_sdk 返回的 tool schema 统一转换为
    Agent Server 期望的格式。

    兼容两种输入格式：
      1. MCP 原始格式（含 inputSchema）
      2. 已转换格式（含 parameters）→ 直接透传

    输入示例（MCP 原始）:
        {
            "name": "browser_navigate",
            "description": "Navigate to a URL",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The URL to navigate to"
                    }
                },
                "required": ["url"]
            }
        }

    输出示例（Agent Server 格式）:
        {
            "name": "browser_navigate",
            "description": "Navigate to a URL",
            "parameters": {
                "url": {
                    "type": "string",
                    "description": "The URL to navigate to",
                    "required": True
                }
            }
        }
    """
    name = raw.get("name", "")
    description = raw.get("description", "")

    # 已经是目标格式，直接返回（避免重复转换）
    if "parameters" in raw and "inputSchema" not in raw:
        return raw

    input_schema = raw.get("inputSchema", {})
    properties = input_schema.get("properties", {})
    required_list = input_schema.get("required", [])

    parameters: Dict[str, Any] = {}
    for prop_name, prop_info in properties.items():
        param: Dict[str, Any] = {
            "type": prop_info.get("type", "string"),
            "description": prop_info.get("description", ""),
            "required": prop_name in required_list,
        }
        # 保留额外字段
        for extra in ("enum", "items", "default"):
            if extra in prop_info:
                param[extra] = prop_info[extra]
        parameters[prop_name] = param

    return {
        "name": name,
        "description": description,
        "parameters": parameters,
    }


# ── 错误提取（native envelope） ───────────────────────────────────────────────

def _extract_native_error(raw: Any) -> str:
    """从 native BrowserActionResultEnvelope 中抽出 error 字符串，无错则返回 ''。

    envelope 形态：
      {ok: false, status: 'failed', error: {code, message}, ...}
      或 legacy 包装：{errorCode: <非0>, errorMessage: '...'}
    """
    if not isinstance(raw, dict):
        return ""
    # v2 envelope：ok=False + error{code,message}
    if raw.get("ok") is False:
        err = raw.get("error")
        if isinstance(err, dict):
            code = str(err.get("code") or "").strip()
            msg = str(err.get("message") or "").strip()
            if code and msg:
                return f"{code}: {msg}"
            return code or msg
        if isinstance(err, str) and err:
            return err
    # legacy 包装：errorCode 非 0
    err_code = raw.get("errorCode")
    if isinstance(err_code, int) and err_code != 0:
        return f"{err_code}: {raw.get('errorMessage') or ''}"
    return ""

# ── NewExecutorToolkit ────────────────────────────────────────────────────────

class NewExecutorToolkit:
    """
    基于 new_browser_sdk 的 Executor 层工具管理器。

    使用方式：
        config = NewBrowserSDKConfig.create(
            device_id="...",
            wuying_api_key="...",
        )
        async with NewBrowserSDKToolkit(config) as sdk:
            toolkit = NewExecutorToolkit(sdk, gui_mode=True)
            await toolkit.init_tools()            # 拉取 + 转换 + 过滤
            schemas = toolkit.get_tools_schema()  # 发给 Agent Server
            result = await toolkit.call_tool(name, args)
    """

    def __init__(
        self,
        sdk_toolkit: "NewBrowserSDKToolkit",
        gui_mode: bool = True,
        extra_tools: Optional[Set[str]] = None,
        exclude_tools: Optional[Set[str]] = None,
    ):
        """
        Args:
            sdk_toolkit:   NewBrowserSDKToolkit 实例
            gui_mode:      True → GUI_TOOLS，False → BASE_TOOLS
            extra_tools:   额外追加到白名单的工具名
            exclude_tools: 从白名单中移除的工具名
        """
        self._sdk = sdk_toolkit
        self._gui_mode = gui_mode

        # 构建最终白名单
        base = GUI_TOOLS if gui_mode else BASE_TOOLS
        allowed = set(base)
        if extra_tools:
            allowed |= extra_tools
        if exclude_tools:
            allowed -= exclude_tools
        self._allowed: Set[str] = allowed

        self._tools_schema: Optional[List[dict]] = None

        # ── host_native 模式：走 tool_alias_v2 双向映射 ─────────────────
        # 上行：把 native SDK 的新工具集反查 quarkuse 老 schema 投给远程；
        # 下行：远程下发老 tool_name → 翻译成新 native tool_name 再调 SDK。
        active_backend = getattr(sdk_toolkit, "_active_backend", "") or ""
        self._is_native: bool = active_backend == "host_native"

        logger.info(
            f"[NewExecutorToolkit] init "
            f"gui_mode={gui_mode} "
            f"allowed_count={len(self._allowed)} "
            f"active_backend={active_backend!r} "
            f"is_native={self._is_native}"
        )

    @property
    def allowed_tools(self) -> frozenset:
        """返回当前白名单工具名集合（只读）"""
        return frozenset(self._allowed)

    # ── 初始化 ────────────────────────────────────────────────────────────────

    async def init_tools(self) -> None:
        """
        从 SDK 拉取全量工具并生成上行 schema。

        - qri / wuying 模式：MCP 原始 schema → 格式转换 → 白名单过滤
        - host_native 模式：native 新工具集 → tool_alias_v2.project_upstream_schema
                            → 挑出能兼容的老 quarkuse schema 投给远程
        必须在 get_tools_schema() / call_tool() 前调用一次。
        """
        logger.info(
            f"[NewExecutorToolkit] 开始拉取工具列表... is_native={self._is_native}"
        )

        # 1. 拉取全量工具（懒连接可能在此触发）
        try:
            all_tools_raw = await self._sdk.fetch_tools()
        except Exception as e:
            logger.error(
                f"[NewExecutorToolkit] fetch_tools() 失败: "
                f"{type(e).__name__}: {e}",
                exc_info=True,
            )
            if self._is_native:
                raise RuntimeError(
                    "host native browser tools unavailable; "
                    f"browser.get_tools failed: {e}"
                ) from e
            self._tools_schema = []
            return

        logger.info(
            f"[NewExecutorToolkit] 共获取 {len(all_tools_raw)} 个工具"
        )

        # ── host_native 分支：直接用 tool_alias_v2 做上行 schema 投影 ──
        if self._is_native:
            sdk_tool_names: Set[str] = {
                raw.get("name", "")
                for raw in all_tools_raw
                if isinstance(raw, dict) and raw.get("name")
            }
            all_tools = tool_alias_v2.project_upstream_schema(sdk_tool_names)
            self._tools_schema = [t for t in all_tools if t["name"] in self._allowed]
            projected = sorted(t["name"] for t in self._tools_schema)
            logger.info(
                f"[NewExecutorToolkit] host_native 就绪 "
                f"native_sdk_tools={len(sdk_tool_names)} "
                f"projected_legacy_tools={len(projected)}: {projected}"
            )
            return

        # 2. 格式统一转换（MCP inputSchema → parameters）
        all_tools: List[dict] = []
        for raw in all_tools_raw:
            try:
                converted = _convert_tool_schema(raw)
                all_tools.append(converted)
            except Exception as e:
                logger.warning(
                    f"[NewExecutorToolkit] schema 转换失败 "
                    f"name={raw.get('name', '?')} "
                    f"error={type(e).__name__}: {e}"
                )

        # 3. 按白名单过滤
        self._tools_schema = [
            t for t in all_tools
            if t["name"] in self._allowed
        ]

        actual = {t["name"] for t in self._tools_schema}
        missing = self._allowed - actual
        if missing:
            logger.warning(
                f"[NewExecutorToolkit] 白名单中以下工具 SDK 未提供，"
                f"将被忽略: {sorted(missing)}"
            )

        logger.info(
            f"[NewExecutorToolkit] 就绪 "
            f"filtered={len(self._tools_schema)} tools: "
            f"{sorted(actual)}"
        )

    def get_tools_schema(self) -> List[dict]:
        """
        返回过滤后的工具 schema 列表。
        供 NewWsLocalLoop 放入 MsgInit.tools 发给 Agent Server。
        """
        if self._tools_schema is None:
            logger.warning(
                "[NewExecutorToolkit] 请先调用 init_tools()"
            )
            return []
        return self._tools_schema

    # ── 工具调用 ──────────────────────────────────────────────────────────────

    async def call_tool(
            self,
            tool_name: str,
            tool_args: Dict[str, Any],
            timeout: Optional[float] = None,
            command_id: Optional[str] = None,  # ★ 新增
    ) -> Any:
        """
        转发调用到底层 SDK。

        - qri / wuying：直接透传给 SDK（工具名一致）。
        - host_native：走 tool_alias_v2 翻译
            1) map_downstream_call：老工具名 → 新 native 工具名 + 参数改写
            2) 静态返回类（browser_close 等）直接返回
            3) 若 needScreenshot=True 且 native 返回无 image → 追调
               browser_take_screenshot 补图
            4) build_final_result 拼成 "b64\\n{page_text}" 或 "{page_text}"
        """
        logger.info(
            f"[NewExecutorToolkit] → {tool_name} "
            f"args={str(tool_args)[:100]} "
            f"command_id={command_id!r} "
            f"is_native={self._is_native}"
        )

        if self._is_native:
            return await self._call_tool_native(tool_name, tool_args, command_id)

        try:
            kwargs: Dict[str, Any] = {"command_id": command_id or ""}
            if timeout is not None:
                kwargs["timeout"] = timeout

            result = await self._sdk.call_tool(tool_name, tool_args, **kwargs)
            _active_backend = None
            try:
                _active_backend = getattr(self._sdk , "_active_backend")
            except AttributeError:
                _active_backend = "UNKNOWN"

            logger.info(
                f"[NewExecutorToolkit] ← {tool_name}"
                f", result_len={len(result)}"
                f", backend={_active_backend}"
                f", command_id={command_id!r}"
                # f", result={str(result)[:1000]}"
                
            )
            return result
        except Exception as e:
            logger.error(
                f"[NewExecutorToolkit] {tool_name} 调用失败: "
                f"{type(e).__name__}: {e}",
                exc_info=True,
            )
            return f"Error: {tool_name} failed: {e}"

    async def _call_tool_native(
        self,
        legacy_name: str,
        legacy_args: Dict[str, Any],
        command_id: Optional[str],
    ) -> Any:
        """host_native 分支：老工具名/参数 ↔ native SDK v2 之间的双向翻译。

        返回值口径与 qri / wuying 完全一致（供 NewWsLocalLoop 原样组装 MsgToolResult.result），
        服务端不需要区分本地是 qri 还是 native。
        """
        try:
            (
                native_tool,
                native_args,
                static_result,
                need_shot,
                _shot_quality,
            ) = tool_alias_v2.map_downstream_call(legacy_name, legacy_args or {})
        except Exception as e:
            logger.error(
                f"[NewExecutorToolkit] map_downstream_call 失败 "
                f"legacy={legacy_name}: {type(e).__name__}: {e}",
                exc_info=True,
            )
            return host_native_exception_to_msg(e, call_id=command_id or "")
        logger.info(
            f"[NewExecutorToolkit] map_downstream_call "
            f"legacy={legacy_name} legacy_args={legacy_args} "
            f"native={native_tool} native_args={native_args} "
            f"static_result={static_result} "
            f"need_shot={need_shot} "
            f"command_id={command_id!r}"
        )

        # 1) 静态返回（browser_close / 显式禁用工具等），可能仍需追加截图
        if native_tool is None:
            base = static_result or ""
            b64 = ""
            if need_shot:
                b64 = await self._fetch_screenshot_b64(command_id)
            return tool_alias_v2.build_final_result(
                main_result=base,
                screenshot_b64=b64,
                page_text="",
                legacy_name=legacy_name,
            )

        # 2) 正常调用 native SDK
        cmd_id = command_id or ""
        try:
            raw = await self._sdk.call_tool(native_tool, native_args, command_id=cmd_id)
        except Exception as e:
            logger.error(
                f"[NewExecutorToolkit] native call_tool 失败 "
                f"legacy={legacy_name} native={native_tool}: "
                f"{type(e).__name__}: {e}",
                exc_info=True,
            )
            return host_native_exception_to_msg(e, call_id=command_id or "")
        logger.info(
            f"[NewExecutorToolkit] ← {legacy_name} native={native_tool} "
            f"tool_result={raw} "
            f"command_id={command_id!r}"
        )

        # Explicit evaluate failures must reach the existing wire error field.
        # A legacy result string alone is treated as transport success by the
        # WS loop and leaves the server to infer failure from formatted text.
        if (
            native_tool == "browser_evaluate"
            and isinstance(raw, dict)
            and raw.get("protocol") == "browser_skill_action_result"
            and raw.get("ok") is False
        ):
            try:
                return browser_skill_result_to_msg(
                    raw, call_id=cmd_id, expected_action=native_tool,
                )
            except (TypeError, ValueError) as e:
                return host_native_exception_to_msg(e, call_id=cmd_id)

        # 3) 抽取 image + page_text；若需要截图但无 image → 追调 screenshot
        # ★ page_text 抽取需要传入 legacy_name，让 evaluate/resize 走
        #   rawActionOutput.evaluation_result 兜底路径，避免拿不到真正的返回值
        b64 = tool_alias_v2.extract_b64_from_sdk_result(raw)
        page_text = tool_alias_v2.extract_page_text_from_sdk_result(raw, legacy_name=legacy_name)

        # ★ 兜底补拉 Page Snapshot：evaluate / 下载类等 native 工具不返回快照，
        #   服务端会二次下发 browser_snapshot，白白多一轮 tool_call。
        #   仅当当前 legacy_name 不是快照工具本身，且 page_text 里既没有
        #   '- Page Snapshot' 也没有 '### Page state' 时，本地追调一次，
        #   然后按 merge_snapshot_into_page_text 的规则合并进 page_text。
        _err_for_snapshot = _extract_native_error(raw)
        # handoff 是显式交接，成功后控制权已释放，不能再自动访问页面。
        # 其他 Tab 操作仍按既有规则补观察；主动作失败时也不追加请求。
        allows_followup_observation = (
            native_tool != "browser_handoff_to_user" and not _err_for_snapshot
        )
        if (
            allows_followup_observation
            and legacy_name not in {"browser_snapshot", "browser_take_screenshot"}
            and "- Page Snapshot" not in page_text
            and "### Page state" not in page_text
        ):
            try:
                snap_raw = await self._sdk.call_tool(
                    "browser_snapshot", {}, command_id=command_id or ""
                )
                snap_text = tool_alias_v2.extract_page_text_from_sdk_result(
                    snap_raw, legacy_name="browser_snapshot"
                )
                merged = tool_alias_v2.merge_snapshot_into_page_text(page_text, snap_text)
                if merged != page_text:
                    logger.info(
                        f"[NewExecutorToolkit] ← {legacy_name} native={native_tool} "
                        f"auto-appended page snapshot: "
                        f"page_text_len={len(page_text)}→{len(merged)}"
                    )
                    page_text = merged
            except Exception as snap_e:  # 静默兜底：不影响主流程
                logger.info(
                    f"[NewExecutorToolkit] ← {legacy_name} native={native_tool} "
                    f"auto browser_snapshot failed: {type(snap_e).__name__}: {snap_e}"
                )

        if allows_followup_observation and need_shot and not b64 and native_tool != "browser_take_screenshot":
            b64 = await self._fetch_screenshot_b64(command_id, fallback_from=legacy_name)
        logger.info(
            f"[NewExecutorToolkit] ← {legacy_name} native={native_tool} "
            f"b64={str(b64)[:1000]} page_text={str(page_text)[:1000]} "
            f"command_id={command_id!r}"
        )
        
        # 4) 失败态：附上 error.code/message
        err_msg = _extract_native_error(raw)
        if err_msg:
            body = f"Error: {err_msg}"
            if page_text:
                body = f"{body}\n{page_text}"
            logger.warning(
                f"[NewExecutorToolkit] ← {legacy_name} native={native_tool} failed: "
                f"{err_msg}"
            )
            return tool_alias_v2.build_final_result(
                main_result=body,
                screenshot_b64=b64,
                page_text="",
                legacy_name=legacy_name,
            )

        final = tool_alias_v2.build_final_result(
            main_result="",
            screenshot_b64=b64,
            page_text=page_text,
            legacy_name=legacy_name,
        )
        logger.info(
            f"[NewExecutorToolkit] ← {legacy_name} native={native_tool} "
            f"result_len={len(final)} has_shot={bool(b64)} "
            f"command_id={command_id!r} "
            f"final={final}"
        )
        return final

    async def _fetch_screenshot_b64(
        self,
        command_id: Optional[str],
        fallback_from: str = "",
    ) -> str:
        """追调一次 browser_take_screenshot，从 envelope 中抽出 base64。"""
        try:
            shot_cmd_id = f"{command_id}:shot" if command_id else f"shot:{uuid.uuid4()}"
            shot_raw = await self._sdk.call_tool(
                "browser_take_screenshot",
                {},
                command_id=shot_cmd_id,
            )
        except Exception as e:
            logger.warning(
                f"[NewExecutorToolkit] 追调 browser_take_screenshot 失败 "
                f"fallback_from={fallback_from!r}: {type(e).__name__}: {e}"
            )
            return ""
        return tool_alias_v2.extract_b64_from_sdk_result(shot_raw)
    async def get_desktop_url(self) -> str:
        """
        获取远程桌面连接地址。
        自动兼容同步/异步两种版本的 get_desktop_url。
        异常时返回空字符串，由调用方决定如何处理。
        """
        try:
            fn = getattr(self._sdk, "get_desktop_url", None)
            if fn is None:
                logger.warning(
                    "[NewExecutorToolkit] 当前 SDK 版本不支持 get_desktop_url，跳过"
                )
                return ""

            # ── 兼容同步/异步两种实现 ────────────────────────────────────────
            if asyncio.iscoroutinefunction(fn):
                # 异步版本：直接 await
                url = await fn()
            else:
                # 同步版本：放入线程池避免阻塞事件循环
                loop = asyncio.get_event_loop()
                url = await loop.run_in_executor(None, fn)

            logger.info(
                f"[NewExecutorToolkit] get_desktop_url: "
                f"{'(有值)' if url else '(空)'}"
            )
            return url or ""

        except Exception as e:
            logger.error(
                f"[NewExecutorToolkit] get_desktop_url 失败: "
                f"{type(e).__name__}: {e}",
                exc_info=True,
            )
            return ""

    async def disconnect(self) -> None:
        """
        释放 SDK 资源。
        使用 async context manager 时由 __aexit__ 自动调用，
        手动管理生命周期时需显式调用。
        """
        try:
            await self._sdk.disconnect()
            logger.info("[NewExecutorToolkit] SDK 已断开")
        except Exception as e:
            logger.warning(
                f"[NewExecutorToolkit] disconnect 异常: "
                f"{type(e).__name__}: {e}"
            )
