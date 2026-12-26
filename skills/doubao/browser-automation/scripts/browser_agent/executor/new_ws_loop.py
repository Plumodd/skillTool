# scripts/executor/new_ws_loop.py
"""
NewWsLocalLoop - 基于 new_browser_sdk 的 WebSocket 任务循环

核心变化：
  - run() 返回的 result dict 新增 login_builder 字段
    （MessageBuilder 实例，登录场景时由 LoginResultHandler.build() 填充）
  - 不再在内部直接发送任何卡片，全部交由 _print_result() 统一输出
  - execution_card 数据通过 result["execution_trace"] 传出
"""

import asyncio
import json
import logging
import os
import ssl
import time
import uuid
from typing import Any, Dict, Optional, TYPE_CHECKING, Tuple
from urllib.parse import urlparse

import websockets
from websockets.exceptions import (
    ConnectionClosed,
    ConnectionClosedOK,
    ConnectionClosedError,
)

from executor.protocol import (
    CANCEL_SENTINEL_CALL_ID,
    TASK_CANCELLED_MARKER,
    MsgInit,
    MsgToolResult,
    MsgToolCall,
    MsgSummary,
    MsgAck,
    MsgGetDesktopUrl,
    MsgDesktopUrlResult, MsgResume,
)
from executor.login_result import LoginResultHandler
from executor.progress_card import send_progress_card
from utils.auth import gen_auth
from utils.logging_setup import get_logger, set_log_file_by_name
from utils.updata_message import MessageBuilder

if TYPE_CHECKING:
    from executor.new_toolkit import NewExecutorToolkit

set_log_file_by_name("new_ws_loop.log")
logger = get_logger(__name__)


def _resolve_backend(sdk) -> str:
    for attr in ("backend", "_backend"):
        val = getattr(sdk, attr, None)
        if isinstance(val, str) and val:
            return val
    try:
        cfg = getattr(sdk, "_config", None)
        if cfg is not None:
            for attr in ("backend", "_backend"):
                val = getattr(cfg, attr, None)
                if isinstance(val, str) and val:
                    return val
    except Exception:
        pass
    return ""


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning(
            f"[WsLoop] invalid {name}={raw!r}, fallback={default}"
        )
        return default


def _sanitize_headers_for_log(headers: dict[str, str]) -> dict[str, str]:
    sanitized: dict[str, str] = {}
    for key, value in headers.items():
        key_lower = str(key).lower()
        if any(token in key_lower for token in (
            "authorization",
            "token",
            "cookie",
            "sign",
            "kps",
            "vcode",
        )):
            sanitized[str(key)] = "<redacted>"
        else:
            sanitized[str(key)] = str(value)
    return sanitized


def _send_step_trace_card(
    step,
    task_id: str,
    sent_step_ids: set,
    sent_intents: set,           # ★ 新增
) -> Optional[dict]:
    """
    将单步轨迹数据立即构建为执行卡并上报。

    intent 聚合规则（先过滤无效截图，再去重）：
      1. 白屏 / 无截图 → 直接跳过，不参与 intent 去重计数
      2. 有效截图 + intent 非空 + intent 已上报 → 跳过（去重）
      3. 有效截图 + intent 非空 + intent 未上报 → 上报，记录 intent
      4. 有效截图 + intent 为空               → 按原逻辑上报
    """
    import threading

    step_dict = (
        step.to_dict() if hasattr(step, 'to_dict') else dict(step)
    )
    step_id = step_dict.get("step_id", 0)
    intent  = step_dict.get("intent", "").strip()

    # ── 规则1：step_id 去重 ───────────────────────────────────────────
    if step_id in sent_step_ids:
        logger.debug(f"[StepTrace] step={step_id} 已上报，跳过")
        return None

    # ── 规则2：先过滤白屏 / 无截图（不参与 intent 计数）─────────────
    is_white = step_dict.get("is_white_screen", False)
    has_url  = bool(step_dict.get("screenshot_url", ""))
    has_b64  = bool(step_dict.get("result_screenshot_b64", ""))

    if is_white or (not has_url and not has_b64):
        logger.debug(
            f"[StepTrace] step={step_id} 白屏或无截图，跳过（不计入intent去重）"
        )
        return None

    # ── 规则3：intent 去重（只对有效截图的步骤生效）─────────────────
    if intent:
        if intent in sent_intents:
            logger.debug(
                f"[StepTrace] step={step_id} intent={intent!r} 已上报，跳过（intent聚合）"
            )
            return None
        # 首次出现该 intent，记录并继续上报
        sent_intents.add(intent)
        logger.info(
            f"[StepTrace] step={step_id} intent={intent!r} 首次上报"
        )

    sent_step_ids.add(step_id)

    # ── 构建 builder ──────────────────────────────────────────────────
    try:
        from executor.execution_card import build_execution_card_builder
        builder = build_execution_card_builder(
            trace=[step_dict],
            success=True,
            task_id=task_id,
        )
    except Exception as e:
        logger.warning(
            f"[StepTrace] step={step_id} builder 构建失败（静默）: "
            f"{type(e).__name__}: {e}"
        )
        return None

    if builder.is_empty():
        logger.debug(f"[StepTrace] step={step_id} builder 为空，跳过")
        return None

    # ── 序列化真实发卡结构体 ──────────────────────────────────────────
    try:
        card_parts = builder.build_parts()
    except Exception as e:
        logger.warning(
            f"[StepTrace] step={step_id} build_parts 失败（静默）: "
            f"{type(e).__name__}: {e}"
        )
        card_parts = []

    # ── 构建持久化记录 ────────────────────────────────────────────────
    record = dict(step_dict)
    if record.get("result_screenshot_b64"):
        b64_len = len(record["result_screenshot_b64"])
        record["result_screenshot_b64"] = (
            record["result_screenshot_b64"][:100]
            + f"...[truncated, original_len={b64_len}]"
        )
    record["card_parts"] = card_parts

    # ── daemon 线程发送 ───────────────────────────────────────────────
    def _do_send():
        try:
            from utils.updata_message import AgentSender
            AgentSender().send_through_channel(
                builder,
                status="processing",
                new_group=False,
            )
            logger.info(
                f"[StepTrace] step={step_id} intent={intent!r} 实时上报成功 "
                f"has_url={has_url} has_b64={has_b64}"
            )
        except Exception as e:
            logger.warning(
                f"[StepTrace] step={step_id} 上报失败（静默）: "
                f"{type(e).__name__}: {e}"
            )

    threading.Thread(target=_do_send, daemon=True).start()

    return record


def _append_step_to_trace_file(task_id: str, record: dict) -> None:
    """将单步record追加写入trace文件（JSON Lines格式）"""
    from utils.paths import get_log_dir, ensure
    save_dir = ensure(get_log_dir() / "realtime_trace")
    save_path = save_dir / f"{task_id}.jsonl"
    try:
        with open(save_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.warning(f"[StepTrace] 单步落地失败（静默）: {e}")

def _save_realtime_trace(
    task_id: str,
    task: str,
    realtime_trace: list,
) -> None:
    """
    将本次任务实时上报的执行轨迹保存到本地文件。

    保存路径：{log_dir}/realtime_trace/{task_id}.json
    文件内容：
        {
            "task_id":   str,
            "task":      str,
            "count":     int,
            "steps":     [ ExecutionTraceStep.to_dict(), ... ]  # b64 已截断
        }
    """
    import json
    from utils.paths import get_log_dir, ensure

    if not realtime_trace:
        return

    save_dir = ensure(get_log_dir() / "realtime_trace")
    save_path = save_dir / f"{task_id}.json"

    try:
        with open(save_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "task_id": task_id,
                    "task": task,
                    "count": len(realtime_trace),
                    "steps": realtime_trace,
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
        logger.info(
            f"[StepTrace] realtime_trace 已保存 "
            f"path={save_path} "
            f"count={len(realtime_trace)}"
        )
    except Exception as e:
        logger.warning(
            f"[StepTrace] realtime_trace 保存失败（静默）: "
            f"{type(e).__name__}: {e}"
        )


class NewWsLocalLoop:

    def __init__(
            self,
            server_url: str,
            toolkit: "NewExecutorToolkit",
            task: str,
            url: str,
            task_id: Optional[str] = None,
            multimodal: bool = True,
            tool_call_xml: str = "tool_call",
            args_xml: str = "arguments",
            max_iterations: int = 30,
            ws_timeout: float = 3600.0,
            # ★ 新增重连参数
            max_reconnect_attempts: int = 5,
            reconnect_base_delay: float = 2.0,
            reconnect_max_delay: float = 30.0,
            session_key:Optional[str] = None,
            backend: str = "",
            connection_headers: Optional[dict[str, str]] = None,
            reject_unauthorized_tls: bool = True,
            backend_mode: str = "",
    ):
        self._server_url = server_url
        self._toolkit = toolkit
        self._task = task
        self._url = url
        self._task_id = task_id or str(uuid.uuid4())
        self._multimodal = multimodal
        self._tool_call_xml = tool_call_xml
        self._args_xml = args_xml
        self._max_iterations = max_iterations
        self._ws_timeout = ws_timeout
        # ★ 任务级 backend 标识（"local" / "wuying" / ""），透传给服务端 MsgInit
        self._backend = (backend or os.getenv("BROWSER_BACKEND", "")).strip().lower()
        self._connection_headers = dict(connection_headers or {})
        self._reject_unauthorized_tls = reject_unauthorized_tls
        # ★ 任务级 backend_mode 标识（"qri" / "native" / ""），仅在 backend=local 时有语义
        #   qri    → 客户端使用 local_browser_sdk 拉起本地浏览器（默认）
        #   native → 客户端通过 Skill IPC 调用宿主 native 浏览器能力
        #   ""     → 非 local backend 或未指定；服务端按 qri 处理
        self._backend_mode = (backend_mode or "").strip().lower()

        # ★ 重连相关
        self._max_reconnect_attempts = max_reconnect_attempts
        self._reconnect_base_delay = reconnect_base_delay
        self._reconnect_max_delay = reconnect_max_delay
        self._reconnect_count = 0           # 已重连次数
        self._last_step_received = 0        # 已收到的最大 step_id（用于 resume）
        self._summary_received = False       # 是否已收到 summary
        self._summary_result: Optional[MsgSummary] = None

        self._last_activity_time: float = 0.0
        self._current_tool: str = ""
        self._active_tool_calls: Dict[str, str] = {}
        self._tool_call_count: int = 0
        self._last_activity_kind: str = ""
        self._last_tool_result_sent_time: float = 0.0
        self._backend_idle_timeout = _env_float(
            "BROWSER_AGENT_BACKEND_IDLE_TIMEOUT",
            300.0,
        )
        self._pong_event: asyncio.Event = asyncio.Event()
        self._session_key = (
            session_key
            or os.getenv("QWEN_AGENT_SESSION_ID", "").strip()
            or str(uuid.uuid4())
        )
        # ★ v3 鉴权：一次性 JWT Task Token，缓存到任务生命周期结束
        #   服务端只在收到 summary 后 mark_completed 使其失效，重连期间可复用
        self._task_token: Optional[str] = None
    # ── 工具调用处理 ──────────────────────────────────────────────────────────
    def _build_session_id(self) -> str:
        """
        构建 X-SESSION-ID。
        优先使用 cowork-agent 注入的 QWEN_AGENT_SESSION_ID；agent 侧 session_id
        实际就是 thread_id，确保同一 Agent 会话下的 browser-agent 连接路由到同一后端。
        """
        return self._session_key

    async def _handle_tool_call(self, tool_call: MsgToolCall) -> MsgToolResult:
        tool_name = tool_call.tool_name
        tool_args = dict(tool_call.tool_args or {})
        if tool_call.need_screenshot:
            tool_args["needScreenshot"] = True

        self._last_activity_time = time.time()
        self._last_activity_kind = f"tool_start:{tool_name}"
        self._current_tool = tool_name
        self._active_tool_calls[tool_call.call_id] = tool_name
        self._tool_call_count += 1

        if tool_name != "browser_take_screenshot":
            logger.info(f"[操作] {tool_name}, call_id={tool_call.call_id} ")

        def _current_backend() -> str:
            active_backend = str(
                getattr(self._toolkit._sdk, "_active_backend", None) or ""
            ).strip()
            if not active_backend:
                active_backend = _resolve_backend(self._toolkit._sdk)
            return active_backend

        try:
            raw_result = await self._toolkit.call_tool(
                tool_name=tool_name,
                tool_args=tool_args,
                command_id=tool_call.call_id,  # ★ 新增：透传 call_id 作为 command_id
            )
            if isinstance(raw_result, MsgToolResult):
                return raw_result
            # ★ 工具返回后提取当前活跃 backend并写入消息
            active_backend = _current_backend()
            if tool_name != "browser_take_screenshot":
                logger.info(
                    f"[结果] {tool_name} ok len={len(raw_result)}"
                )
            return MsgToolResult(
                call_id=tool_call.call_id,
                result=raw_result,
                active_backend=active_backend,
            )
        except Exception as e:
            logger.error(f"[错误] {tool_name} failed: {e}", exc_info=True)
            return MsgToolResult(
                call_id=tool_call.call_id,
                result="",
                error=str(e),
                active_backend=_current_backend(),
            )

    def _active_tool_label(self) -> str:
        if not self._active_tool_calls:
            return ""
        return ",".join(self._active_tool_calls.values())

    def _backend_idle_seconds(self) -> float:
        if self._last_activity_time <= 0:
            return 0.0
        return time.time() - self._last_activity_time

    def _should_reconnect_for_backend_idle(self) -> bool:
        if self._backend_idle_timeout <= 0:
            return False
        if self._summary_received or self._active_tool_calls:
            return False
        if self._last_activity_time <= 0:
            return False
        return self._backend_idle_seconds() >= self._backend_idle_timeout

    async def _handle_and_send_tool_call(self, ws, msg: dict) -> None:
        tool_call = MsgToolCall.from_dict(msg)
        t_start = time.time()
        send_ok = False

        result_msg = await self._handle_tool_call(tool_call)

        # send_progress_card(
        #     tool_call.tool_name, tool_call.tool_args,
        #     self._url, result_msg.result,
        # )

        logger.info(
            f"success={result_msg.error is None},"
            f"cost={time.time() - t_start:.2f}s"
        )
        try:
            payload = result_msg.to_json()
            payload_bytes = len(payload.encode("utf-8"))
            result_len = len(result_msg.result or "")
            logger.info(
                f"[WsLoop] send tool_result start "
                f"tool={tool_call.tool_name} "
                f"call_id={tool_call.call_id} "
                f"payload_bytes={payload_bytes} "
                f"result_len={result_len} "
                f"error={result_msg.error!r}"
            )
            await ws.send(payload)
            send_ok = True
            self._last_activity_time = time.time()
            self._last_activity_kind = f"tool_result_sent:{tool_call.tool_name}"
            self._last_tool_result_sent_time = self._last_activity_time
            logger.info(
                f"[WsLoop] send tool_result complete "
                f"tool={tool_call.tool_name} "
                f"call_id={tool_call.call_id} "
                f"payload_bytes={payload_bytes}"
            )
        except Exception as e:
            logger.error(f"[WsLoop] send tool_result failed: {e}")
        finally:
            self._active_tool_calls.pop(tool_call.call_id, None)
            self._current_tool = self._active_tool_label()
            if send_ok and not self._active_tool_calls:
                self._current_tool = ""

    async def _notify_cancel(self, ws) -> None:
        """
        任务被取消时，向服务端投递取消哨兵。

        复用既有 tool_result 通道。

        call_id 用固定哨兵值而不是在飞的真实 call_id：服务端据此置任务级取消标记，
        既覆盖"取消发生在工具执行中"（有 pending future 可解除），也覆盖"取消发生
        在服务端模型思考中"（无 pending，由下一次 bridge.call 入口短路兜住）。

        限时 1s：宿主 SIGTERM 到 SIGKILL 只有 5s 宽限，必须给后续 close 与
        release_control 留预算。发送失败只记日志，不影响取消本身。
        """
        msg = MsgToolResult(
            call_id=CANCEL_SENTINEL_CALL_ID,
            result="",
            error=TASK_CANCELLED_MARKER,
        )
        try:
            await asyncio.wait_for(ws.send(msg.to_json()), timeout=1.0)
            logger.info(
                f"[WsLoop] 已发送取消哨兵 task_id={self._task_id} "
                f"in_flight={self._current_tool or '-'}"
            )
        except Exception as e:
            logger.warning(
                f"[WsLoop] 发送取消哨兵失败（忽略）task_id={self._task_id}: "
                f"{type(e).__name__}: {e}"
            )

    async def _handle_and_send_desktop_url(self, ws, msg: dict) -> None:
        desktop_msg = MsgGetDesktopUrl.from_dict(msg)
        result_msg = await self._handle_get_desktop_url(desktop_msg)
        try:
            await ws.send(result_msg.to_json())
        except Exception as e:
            logger.error(f"[WsLoop] send desktop_url_result failed: {e}")

    async def _handle_get_desktop_url(
            self, msg: MsgGetDesktopUrl
    ) -> MsgDesktopUrlResult:
        logger.info(
            f"[WsLoop] get_desktop_url "
            f"call_id={msg.call_id[:8] if msg.call_id else ''} "
            f"target_id={msg.target_id!r}"   # ← 新增日志
        )
        try:
            desktop_url = await self._toolkit.get_desktop_url()
            backend = _resolve_backend(self._toolkit._sdk)
            logger.info(
                f"[WsLoop] get_desktop_url 完成 "
                f"backend={backend} "
                f"url={'(有值)' if desktop_url else '(空)'}"
            )
            return MsgDesktopUrlResult(
                call_id=msg.call_id,
                desktop_url=desktop_url or "",
                backend=backend,
                target_id=msg.target_id,     # ← 新增：透传 target_id
                error=None,
            )
        except Exception as e:
            logger.error(f"[WsLoop] get_desktop_url failed: {e}", exc_info=True)
            return MsgDesktopUrlResult(
                call_id=msg.call_id,
                desktop_url="",
                backend="",
                target_id=msg.target_id,     # ← 新增：异常时也透传
                error=str(e),
            )

    # ── 心跳协程 ──────────────────────────────────────────────────────────────

    async def _heartbeat_loop(
        self,
        interval: float = 10.0,
        notice_interval: float = None,
    ) -> None:
        """
        定时输出执行状态日志。
        由 run() 并发启动，任务结束时自动取消。

        使用独立的 ``browser.heartbeat`` logger —— 它是本 skill 中唯一
        被 ``enable_terminal_output`` 挂到真实 stdout 的 logger，让父进程 /
        模型每隔 ``interval`` 秒感知到 skill 仍在运行。其它 logger（含本模块的
        ``executor.new_ws_loop``）只落文件，避免 [Ping]/[WsLoop]/[操作]/[结果]
        等大量噪音污染 stdout 协议通道。
        """
        heartbeat_logger = get_logger("browser.heartbeat")
        start_time = time.time()
        tick = 0
        while True:
            try:
                await asyncio.sleep(interval)
                tick += 1
                elapsed = time.time() - start_time
                idle = (
                    time.time() - self._last_activity_time
                    if self._last_activity_time > 0
                    else elapsed
                )
                add_notice = False
                if notice_interval is not None and idle <= notice_interval:
                    add_notice = True
                heartbeat_logger.info(
                    f"[心跳] tick={tick} "
                    f"task_id={self._task_id[:16]} "
                    f"elapsed={elapsed:.0f}s "
                    f"tool_calls={self._tool_call_count} "
                    f"idle={idle:.0f}s "
                    f"last={self._last_activity_kind or '-'} "
                    f"current_tool={self._current_tool or '-'} "
                    f"backend_idle_timeout={self._backend_idle_timeout:.0f}s "
                    f"{'notice=正在运行中，不要kill运行进程' if add_notice else ''}"
                )
            except asyncio.CancelledError:
                heartbeat_logger.info(
                    f"[心跳] 停止 tick={tick} "
                    f"total_elapsed="
                    f"{time.time() - start_time:.0f}s"
                )
                break

    # ── 消息循环 ──────────────────────────────────────────────────────────────
    def _calc_reconnect_delay(self, attempt: int) -> float:
        """
        指数退避 + 随机抖动。
        attempt=1 → ~2s, attempt=2 → ~4s, attempt=3 → ~8s, 上限 30s
        """
        import random
        base = self._reconnect_base_delay * (2 ** (attempt - 1))
        capped = min(base, self._reconnect_max_delay)
        jitter = capped * 0.2 * (random.random() * 2 - 1)
        return max(1.0, capped + jitter)
    def _make_error_result(self, start_time: float, msg: str) -> dict:
        """构建错误返回值"""
        return {
            "success": False,
            "result": msg,
            "task_id": self._task_id,
            "steps": 0,
            "cost_time": time.time() - start_time,
            "takeover_type": "",
            "takeover_category": "",
            "takeover_subtype": "",
            "takeover_hint": "",
            "failure_subtype": "execution_issue",
            "failure_subtype_reason": msg,
            "login_required": False,
            "login_type": "",
            "sms_stage": "",
            "desktop_url": "",
            "login_hint": "",
            "execution_trace": [],
            "login_builder": None,
            "risk_required": False,
            "risk_blocking": False,
            "risk_site_id": "",
            "realtime_sent_step_ids": set(),
        }
    def _build_final_result(
        self,
        start_time: float,
        summary: Optional[MsgSummary],
        is_risk_block: bool,
        is_risk_notified: bool,
        risk_site_id: str,
        sent_step_ids: set,
    ) -> dict:
        """
        纯同步：将 summary 和风险状态组装为最终返回 dict。
        login_builder 字段统一在 run() 中 await 后填入。
        """
        cost_time = time.time() - start_time

        # ── 阻断型风险 ──────────────────────────────────────────────────────
        if is_risk_block:
            return {
                "success": False,
                "result": "任务因风险检测中止",
                "task_id": self._task_id,
                "steps": 0,
                "cost_time": cost_time,
                "takeover_type": "",
                "takeover_category": "",
                "takeover_subtype": "",
                "takeover_hint": "",
                "failure_subtype": "",
                "failure_subtype_reason": "",
                "login_required": False,
                "login_type": "",
                "sms_stage": "",
                "desktop_url": "",
                "login_hint": "",
                "execution_trace": [],
                "login_builder": None,      # 由 run() 填充
                "risk_required": True,
                "risk_blocking": True,
                "risk_site_id": risk_site_id,
                "realtime_sent_step_ids": sent_step_ids,
            }

        # ── 收到 summary ─────────────────────────────────────────────────────
        if summary is not None:
            # 兼容旧字段推断
            if not summary.takeover_type and summary.login_required:
                summary.takeover_type = "login"
                summary.takeover_category = summary.login_type
                summary.takeover_subtype = summary.sms_stage

            return {
                "success": summary.success,
                "result": summary.result,
                "task_id": self._task_id,
                "steps": summary.steps,
                "cost_time": summary.cost_time,
                "takeover_type": summary.takeover_type,
                "takeover_category": summary.takeover_category,
                "takeover_subtype": summary.takeover_subtype,
                "takeover_hint": summary.takeover_hint,
                "failure_subtype": summary.failure_subtype,
                "failure_subtype_reason": summary.failure_subtype_reason,
                "login_required": (
                    summary.login_required
                    or summary.takeover_type == "login"
                ),
                "login_type": (
                    summary.takeover_category
                    if summary.takeover_type == "login" else ""
                ),
                "sms_stage": (
                    summary.takeover_subtype
                    if summary.takeover_category == "sms" else ""
                ),
                "desktop_url": summary.desktop_url,
                "login_hint": summary.login_hint,
                "qrcode_image_url": summary.qrcode_image_url,
                "execution_trace": getattr(summary, "execution_trace", []),
                "login_builder": None,      # 由 run() await 后填充
                "risk_required": is_risk_notified,
                "risk_blocking": False,
                "risk_site_id": risk_site_id if is_risk_notified else "",
                "realtime_sent_step_ids": sent_step_ids,
            }

        # ── 未收到 summary（重连耗尽）────────────────────────────────────────
        logger.error(
            f"[WsLoop] 未收到 summary，重连已耗尽 "
            f"task_id={self._task_id} "
            f"reconnect_count={self._reconnect_count}"
        )
        return {
            "success": False,
            "result": (
                f"任务未完成（连接中断，已重连 {self._reconnect_count} 次）"
            ),
            "task_id": self._task_id,
            "steps": 0,
            "cost_time": cost_time,
            "takeover_type": "",
            "takeover_category": "",
            "takeover_subtype": "",
            "takeover_hint": "",
            "failure_subtype": "execution_issue",
            "failure_subtype_reason": "连接中断，未收到服务端 summary",
            "login_required": False,
            "login_type": "",
            "sms_stage": "",
            "desktop_url": "",
            "login_hint": "",
            "execution_trace": [],
            "login_builder": None,
            "risk_required": is_risk_notified,
            "risk_blocking": False,
            "risk_site_id": risk_site_id if is_risk_notified else "",
            "realtime_sent_step_ids": sent_step_ids,
        }

    async def _message_loop(self, ws) -> tuple[Optional[MsgSummary], bool, bool, str,set,list]:
        """
        Returns:
            (summary, is_risk_block, is_risk_notified, risk_site_id, sent_step_ids, realtime_trace)
            - summary:          MsgSummary 或 None
            - is_risk_block:    操作类风险已阻断
            - is_risk_notified: 读取类风险已提示（任务继续执行）
            - risk_site_id:     触发风险的站点 ID
        """
        self._pong_event = asyncio.Event()
        self._last_activity_time = time.time()

        msg_queue: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_event_loop()
        summary_future: asyncio.Future = loop.create_future()
        is_risk_block = False

        # ★ 用列表作为可变容器，供嵌套函数修改
        nonlocal_risk_notified = [False]
        nonlocal_risk_site_id = [""]
        nonlocal_sent_step_ids = [set()]
        nonlocal_realtime_trace = [[]]      # ★ 新增：收集已上报步骤数据

        async def _receiver():
            try:
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                    except json.JSONDecodeError:
                        logger.error(f"[WsLoop] invalid JSON: {str(raw)[:100]}")
                        continue
                    msg_type = str(msg.get("type", "") or "")
                    if msg_type != "pong":
                        self._last_activity_time = time.time()
                        self._last_activity_kind = f"server:{msg_type or 'unknown'}"
                    await msg_queue.put(msg)
            except (ConnectionClosedOK, ConnectionClosedError) as e:
                rcvd = getattr(e, 'rcvd', None)
                logger.error(  # ← DEBUG 改 WARNING
                    f"[WsLoop] receiver ws closed "
                    f"type={type(e).__name__} "
                    f"code={getattr(rcvd, 'code', '?')} "
                    f"reason={getattr(rcvd, 'reason', '?')!r} "
                    f"tool_in_flight={self._current_tool!r}"
                )
                # logger.error(f"[WsLoop] connection closed in receiver: {e}")
            except Exception as e:
                logger.error(f"[WsLoop] receiver error: {e}", exc_info=True)
            finally:
                await msg_queue.put(None)

        async def _dispatcher():
            pending_tasks: set = set()
            nonlocal is_risk_block
            sent_step_ids: set = set()
            realtime_trace: list = []       # ★ 新增
            nonlocal_sent_step_ids[0] = sent_step_ids  # 让外层能读取
            nonlocal_realtime_trace[0] = realtime_trace   # ★ 新增，外层持有同一引用
            sent_intents: set = set()

            try:
                while True:
                    try:
                        msg = await asyncio.wait_for(
                            msg_queue.get(),
                            timeout=5.0,
                        )
                    except asyncio.TimeoutError:
                        if self._should_reconnect_for_backend_idle():
                            logger.warning(
                                f"[WsLoop] backend idle timeout, reconnect "
                                f"task_id={self._task_id} "
                                f"idle={self._backend_idle_seconds():.0f}s "
                                f"timeout={self._backend_idle_timeout:.0f}s "
                                f"last={self._last_activity_kind or '-'} "
                                f"tool_calls={self._tool_call_count}"
                            )
                            try:
                                await ws.close(
                                    code=4001,
                                    reason="backend idle timeout",
                                )
                            except Exception as _e:
                                logger.debug(
                                    f"[WsLoop] close on idle failed: {_e}"
                                )
                            return
                        continue

                    if msg is None:
                        break

                    msg_type = msg.get("type", "")

                    if msg_type == "tool_call":
                        task = asyncio.create_task(
                            self._handle_and_send_tool_call(ws, msg),
                            name=f"tool_call_{msg.get('call_id', '')[:8]}",
                        )
                        pending_tasks.add(task)
                        task.add_done_callback(pending_tasks.discard)

                    elif msg_type == "get_desktop_url":
                        task = asyncio.create_task(
                            self._handle_and_send_desktop_url(ws, msg),
                            name="get_desktop_url",
                        )
                        pending_tasks.add(task)
                        task.add_done_callback(pending_tasks.discard)

                    elif msg_type == "risk_warning":
                        from executor.protocol import MsgRiskWarning
                        from executor.risk_result import RiskResultHandler

                        risk_msg = MsgRiskWarning.from_dict(msg)
                        logger.info(
                            f"[WsLoop] risk_warning received "
                            f"site={risk_msg.site_id} "
                            f"task_type={risk_msg.task_type} "
                            f"blocking={risk_msg.blocking}"
                        )

                        # ★ 本地模式：透传结构化 risk 事件给父进程
                        try:
                            from executor.local_event_sink import (
                                is_local_mode, emit_risk,
                            )
                            if is_local_mode():
                                emit_risk(risk_msg)
                        except Exception as _e:
                            logger.debug(
                                f"[WsLoop] emit_risk failed (silent): {_e}"
                            )

                        risk_builder = RiskResultHandler.build(risk_msg, self._task)
                        from utils.updata_message import AgentSender

                        if risk_msg.blocking:
                            # 阻断型：独立卡片，new_group=True（默认）
                            AgentSender().send_through_channel(
                                risk_builder,
                                status="complete",
                                new_group=True,
                            )
                            is_risk_block = True
                            logger.info("[WsLoop] blocking risk, exit message loop")
                            if not summary_future.done():
                                summary_future.set_result(None)
                            return
                        else:
                            # 非阻断：追加到当前分组
                            AgentSender().send_through_channel(
                                risk_builder,
                                status="processing",
                                new_group=False,    # ★
                            )
                            nonlocal_risk_notified[0] = True
                            nonlocal_risk_site_id[0]  = risk_msg.site_id
                            logger.info(
                                f"[WsLoop] non-blocking risk notified "
                                f"site={risk_msg.site_id}, continue listening"
                            )
                    elif msg_type == "step_trace":
                        # ── 实时单步轨迹上报 ──────────────────────────────
                        try:
                            from executor.protocol import MsgStepTrace
                            step_msg = MsgStepTrace.from_dict(msg)

                            # ★ 记录已收到的最大 step_id，用于重连时的 resume
                            step_id = getattr(step_msg.step, "step_id", 0)
                            if isinstance(step_id, int) and step_id > self._last_step_received:
                                self._last_step_received = step_id

                            step_dict = _send_step_trace_card(
                                step=step_msg.step,
                                task_id=step_msg.task_id,
                                sent_step_ids=sent_step_ids,
                                sent_intents=sent_intents,
                            )
                            if step_dict is not None:
                                realtime_trace.append(step_dict)
                                _append_step_to_trace_file(
                                    task_id=step_msg.task_id,
                                    record=step_dict,
                                )
                            # ★ 本地模式：额外发结构化 step 事件给父进程（cowork-agent）
                            #   即使被 intent 去重跳过卡片，原始 step 也透传一份
                            try:
                                from executor.local_event_sink import (
                                    is_local_mode, emit_step,
                                )
                                if is_local_mode():
                                    emit_step(step_msg.step, step_msg.task_id)
                            except Exception as _e:
                                logger.debug(
                                    f"[WsLoop] emit_step failed (silent): {_e}"
                                )
                        except Exception as _e:
                            logger.warning(
                                f"[WsLoop] step_trace 处理失败（静默）: {_e}"
                            )

                    elif msg_type == "summary":
                        summary = MsgSummary.from_dict(msg)
                        logger.debug(
                            f"[WsLoop] summary received "
                            f"success={summary.success} "
                            f"steps={summary.steps}"
                        )

                        if pending_tasks:
                            await asyncio.gather(
                                *pending_tasks,
                                return_exceptions=True,
                            )

                        try:
                            await ws.send(
                                MsgAck(task_id=self._task_id).to_json()
                            )
                            logger.debug("[WsLoop] ack sent")
                        except Exception as e:
                            logger.debug(f"[WsLoop] ack failed: {e}")

                        if not summary_future.done():
                            summary_future.set_result(summary)
                        return

                    elif msg_type == "error":
                        logger.error(
                            f"[WsLoop] server error: {msg.get('message')}"
                        )
                        if not summary_future.done():
                            summary_future.set_result(None)
                        return

                    elif msg_type == "pong":
                        logger.debug("[WsLoop] pong received")
                        self._pong_event.set()

                    else:
                        logger.debug(f"[WsLoop] unknown msg type: {msg_type}")

            except Exception as e:
                logger.error(f"[WsLoop] dispatcher error: {e}", exc_info=True)
            finally:
                for task in pending_tasks:
                    task.cancel()

        receiver_task  = asyncio.create_task(_receiver(),   name="ws_receiver")
        dispatcher_task = asyncio.create_task(_dispatcher(), name="ws_dispatcher")

        # try/finally 是必需的：被取消时 asyncio.wait 直接抛 CancelledError，
        # 若清理只写在 await 之后，receiver / dispatcher 以及 dispatcher 内的
        # tool_call 子任务就会变成孤儿，可能在"页面控制权已交还"之后还在收尾。
        try:
            await asyncio.wait(
                [receiver_task, dispatcher_task],
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            for task in (receiver_task, dispatcher_task):
                if not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    except Exception as e:
                        logger.debug(
                            f"[WsLoop] 清理 {task.get_name()} 异常（忽略）: {e}"
                        )

        summary = summary_future.result() if summary_future.done() else None

        return (
            summary,
            is_risk_block,
            nonlocal_risk_notified[0],   # ★ 是否触发了非阻断风险提示
            nonlocal_risk_site_id[0],    # ★ 触发风险的站点 ID
            nonlocal_sent_step_ids[0],  # ★ 新增
            nonlocal_realtime_trace[0],  # ★ 新增

        )
    # ── 主入口 ────────────────────────────────────────────────────────────────

    async def _ping_monitor_loop(self, ws) -> None:
        POLL_INTERVAL = 2.0
        WARN_THRESHOLD = 60.0
        CRITICAL_THRESHOLD = 80.0

        def _get_pings(ws) -> dict:
            if hasattr(ws, 'pending_pings'):
                return dict(ws.pending_pings)
            if hasattr(ws, '_pings'):
                return dict(ws._pings)
            return {}

        def _state(ws) -> str:
            kt = getattr(ws, 'keepalive_task', None)
            if kt is None:
                return "no_task"
            if kt.cancelled():
                return "cancelled"
            if kt.done():
                return f"done(exc={kt.exception()})"
            return f"waiting_pong({len(_get_pings(ws))})" if _get_pings(ws) else "waiting_interval"

        observed: dict[str, float] = {}
        poll_count = 0
        last_state = ""
        state_since = time.time()

        try:
            while True:
                await asyncio.sleep(POLL_INTERVAL)
                poll_count += 1
                now = time.time()

                state = _state(ws)
                pings = _get_pings(ws)
                kt = getattr(ws, 'keepalive_task', None)

                # 状态变化
                if state != last_state:
                    logger.info(
                        f"[Ping] {last_state or 'init'}→{state} "
                        f"tool={self._current_tool!r}"
                    )
                    last_state = state
                    state_since = now

                # keepalive 异常退出
                if kt is not None and kt.done():
                    logger.error(
                        f"[Ping] keepalive stopped "
                        f"cancelled={kt.cancelled()} "
                        f"exc={kt.exception() if not kt.cancelled() else None}"
                    )

                # 每分钟存活确认
                if poll_count % 30 == 0:
                    logger.debug(
                        f"[Ping] alive poll#{poll_count} "
                        f"state={state} pending={len(pings)}"
                    )

                if not pings:
                    observed.clear()
                    continue

                # 新 ping
                for pid, _ in pings.items():
                    pid_s = str(pid)
                    if pid_s not in observed:
                        observed[pid_s] = now
                        logger.info(f"[Ping] sent tool={self._current_tool!r}")

                # 超时检查
                for pid_s, t0 in list(observed.items()):
                    cur_ids = {str(k) for k in pings}
                    if pid_s not in cur_ids:
                        logger.info(f"[Ping] pong ok wait={now - t0:.1f}s")
                        observed.pop(pid_s, None)
                        continue
                    wait = now - t0
                    timeout = getattr(ws, 'ping_timeout', 90)
                    if wait >= CRITICAL_THRESHOLD:
                        logger.critical(
                            f"[Ping] CRITICAL wait={wait:.1f}s "
                            f"left={timeout - wait:.1f}s "
                            f"tool={self._current_tool!r}"
                        )
                    elif wait >= WARN_THRESHOLD:
                        logger.warning(
                            f"[Ping] WARN wait={wait:.1f}s "
                            f"left={timeout - wait:.1f}s "
                            f"tool={self._current_tool!r}"
                        )

        except asyncio.CancelledError:
            logger.info(f"[Ping] stopped poll={poll_count}")
        except Exception as e:
            logger.error(f"[Ping] error {type(e).__name__}: {e}", exc_info=True)
    async def _connect_and_run(
        self,
        tools_schema: list,
        ssl_context,
        session_id: str,
        is_resume: bool = False,
    ) -> tuple:
        """
        建立单次 WebSocket 连接并执行消息循环。

        Returns:
            (summary, is_risk_block, is_risk_notified, risk_site_id,
             sent_step_ids, realtime_trace)
        """
        additional_headers = dict(self._connection_headers)

        try:
            from openclaw_auth import auth_websocket_headers
            additional_headers.update(auth_websocket_headers(self._server_url))
        except Exception as e:
            logger.info(f"[AUTH] get auth header failed: {e}")

        # ★ 注入 X-SESSION-ID，确保 Nginx 路由到同一后端
        additional_headers["X-SESSION-ID"] = session_id

        # ★ local 模式：注入 X-Storage=oss + X-App-Id（服务端 validate_storage_headers 要求）
        #   - 云端模式（openclaw_auth 已带身份头）：完全不动，避免覆盖
        #   - local 模式：固定走 oss 模式，X-App-Id 默认 "browser_agent"，
        #     可用环境变量 BROWSER_APP_ID / LOCAL_APP_ID 覆盖
        if self._backend == "local":
            app_id = (
                os.getenv("BROWSER_APP_ID", "").strip()
                or os.getenv("LOCAL_APP_ID", "").strip()
                or "browser_agent"
            )
            additional_headers["X-Storage"] = "oss"
            additional_headers["X-App-Id"] = app_id

        # ★ v3 鉴权：调用 MCP get_token 签发一次性 JWT Task Token，
        #   作为 Authorization: Bearer 头。服务端 browser_ws_v3 强校验：
        #     - 签名 + exp（默认 TTL 7200s）
        #     - JWT.task_id == init/resume 首包的 task_id
        #     - 收到 summary 后 mark_completed，token 立即作废
        #   缓存到 self._task_token，重连时复用（token 未过期时无需重复申请）。
        has_authorization = any(
            str(key).lower() == "authorization"
            for key in additional_headers.keys()
        )
        uses_v3_task_token = urlparse(self._server_url).path.endswith("/api/v3/browser/ws")
        if not has_authorization and uses_v3_task_token:
            try:
                if not self._task_token:
                    from utils.task_token import fetch_task_token
                    self._task_token = await fetch_task_token(self._task_id)
                additional_headers["Authorization"] = f"Bearer {self._task_token}"
            except Exception as e:
                logger.error(
                    f"[AUTH] fetch task token failed "
                    f"task_id={self._task_id}: {type(e).__name__}: {e}"
                )
                raise
        elif not has_authorization:
            logger.info(
                "[AUTH] skip task token because server endpoint does not require "
                f"v3 task token path={urlparse(self._server_url).path!r}"
            )

        heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(interval=30.0),
            name="ws_heartbeat",
        )
        logger.info(
            f"[WsLoop] additional_headers="
            f"{_sanitize_headers_for_log(additional_headers)}"
        )

        summary = None
        is_risk_block = False
        is_risk_notified = False
        risk_site_id = ""
        sent_step_ids: set = set()
        realtime_trace: list = []

        try:
            async with websockets.connect(
                self._server_url,
                ping_interval=30,
                ping_timeout=90,
                # 关闭阶段的单一截止预算（发 close 帧 + drain + 等 TCP 断开）。
                # 取消路径下宿主 SIGTERM→SIGKILL 只有 5s 宽限，"哨兵 1s + close 2s
                # + release_control" 必须挤进去，否则收尾被硬杀截断。超时只会强制
                # 关闭 transport，不向业务抛异常，因此不会掩盖 CancelledError。
                close_timeout=2,
                open_timeout=30,
                max_size=100 * 1024 * 1024,
                proxy=None,
                ssl=ssl_context,
                additional_headers=additional_headers,
            ) as ws:
                logger.info(
                    f"[WsLoop] {'重连' if is_resume else '首次'}连接成功 "
                    f"task_id={self._task_id} "
                    f"session_id={session_id!r} "
                    f"reconnect_count={self._reconnect_count}"
                )

                # ★ 启动 ping 监控
                ping_monitor_task = asyncio.create_task(
                    self._ping_monitor_loop(ws),
                    name="ws_ping_monitor",
                )

                # ★ 发送首包：resume 或 init
                if is_resume:
                    resume_msg = MsgResume(
                        task_id=self._task_id,
                        last_step=self._last_step_received,
                    )
                    await ws.send(resume_msg.to_json())
                    logger.info(
                        f"[WsLoop] 发送 resume "
                        f"task_id={self._task_id} "
                        f"last_step={self._last_step_received}"
                    )

                    # 等待 resume_ack
                    try:
                        raw_ack = await asyncio.wait_for(ws.recv(), timeout=15.0)
                        ack_msg = json.loads(raw_ack)
                        if ack_msg.get("type") == "resume_ack":
                            if not ack_msg.get("accepted", False):
                                reason = ack_msg.get("reason", "unknown")
                                logger.warning(
                                    f"[WsLoop] resume 被拒绝 "
                                    f"reason={reason!r} "
                                    f"task_id={self._task_id}"
                                )
                                # 服务端任务已结束，不再重连
                                return (
                                    None, False, False, "",
                                    set(), [],
                                )
                            logger.info(
                                f"[WsLoop] resume_ack 接受 "
                                f"task_id={self._task_id}"
                            )
                        else:
                            # 非预期响应，按普通消息处理（放入消息循环）
                            logger.warning(
                                f"[WsLoop] 等待 resume_ack 收到非预期消息 "
                                f"type={ack_msg.get('type')!r}"
                            )
                    except asyncio.TimeoutError:
                        logger.error(
                            f"[WsLoop] 等待 resume_ack 超时 "
                            f"task_id={self._task_id}"
                        )
                        return (None, False, False, "", set(), [])

                else:
                    # 首次连接：发送 init
                    init_msg = MsgInit(
                        task_id=self._task_id,
                        task=self._task,
                        url=self._url,
                        tools=tools_schema,
                        multimodal=self._multimodal,
                        tool_call_xml=self._tool_call_xml,
                        args_xml=self._args_xml,
                        max_iterations=self._max_iterations,
                        session_id=session_id,
                    )
                    # ★ 本地浏览器场景：携带 backend="local"，服务端跳过 desktop_url/qrcode_url 获取
                    if self._backend:
                        try:
                            init_msg.backend = self._backend
                        except Exception:
                            pass
                    # ★ backend=local 的子模式（"qri"/"native"），服务端据此决定接管流程走 QRI 还是 Host Native
                    if self._backend_mode:
                        try:
                            init_msg.backend_mode = self._backend_mode
                        except Exception:
                            pass
                    await ws.send(init_msg.to_json())
                    logger.info(
                        f"[WsLoop] 发送 init "
                        f"task_id={self._task_id} "
                        f"tools={len(tools_schema)}"
                    )

                # ★ 消息循环
                try:
                    (
                        summary,
                        is_risk_block,
                        is_risk_notified,
                        risk_site_id,
                        sent_step_ids,
                        realtime_trace,
                    ) = await self._message_loop(ws)
                except asyncio.CancelledError:
                    # 用户取消：此处仍在 async with 内、ws 尚未关闭，是唯一能把取消
                    # 语义告知服务端的时机。必须 re-raise，让 task_runner 的
                    # CancelledError 分支继续走"任务取消"收口。
                    await self._notify_cancel(ws)
                    raise

                # 停止 ping 监控
                if not ping_monitor_task.done():
                    ping_monitor_task.cancel()
                    try:
                        await ping_monitor_task
                    except asyncio.CancelledError:
                        pass

        except (ConnectionClosed, ConnectionClosedOK, ConnectionClosedError) as e:
            rcvd = getattr(e, 'rcvd', None)
            logger.warning(
                f"[WsLoop] 连接关闭 "
                f"type={type(e).__name__} "
                f"code={getattr(rcvd, 'code', '?')} "
                f"reason={getattr(rcvd, 'reason', '?')!r} "
                f"task_id={self._task_id}"
            )
        except OSError as e:
            logger.error(
                f"[WsLoop] 网络错误 url={self._server_url} {e}",
                exc_info=True,
            )
        except Exception as e:
            logger.error(
                f"[WsLoop] 未预期异常 {type(e).__name__}: {e}",
                exc_info=True,
            )
        finally:
            if not heartbeat_task.done():
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass

        return (
            summary,
            is_risk_block,
            is_risk_notified,
            risk_site_id,
            sent_step_ids,
            realtime_trace,
        )

    async def run(self) -> dict:
        start_time = time.time()

        try:
            await self._toolkit.init_tools()
        except Exception as e:
            logger.error(
                f"[WsLoop] init_tools 失败: {type(e).__name__}: {e}",
                exc_info=True,
            )
            return self._make_error_result(start_time, f"工具初始化失败: {e}")

        tools_schema = self._toolkit.get_tools_schema()
        ssl_context = self._build_ssl_context(
            self._server_url,
            reject_unauthorized_tls=self._reject_unauthorized_tls,
        )
        session_id = self._build_session_id()

        is_risk_block = False
        is_risk_notified = False
        risk_site_id = ""
        sent_step_ids: set = set()
        realtime_trace: list = []

        attempt = 0

        while True:
            if self._summary_received:
                break

            if attempt > self._max_reconnect_attempts:
                logger.error(
                    f"[WsLoop] 超过最大重连次数 {self._max_reconnect_attempts}，放弃 "
                    f"task_id={self._task_id}"
                )
                break

            if attempt > 0:
                delay = self._calc_reconnect_delay(attempt)
                logger.info(
                    f"[WsLoop] 第 {attempt} 次重连，等待 {delay:.1f}s "
                    f"task_id={self._task_id}"
                )
                await asyncio.sleep(delay)

            try:
                (
                    loop_summary,
                    loop_risk_block,
                    loop_risk_notified,
                    loop_risk_site_id,
                    loop_sent_step_ids,
                    loop_realtime_trace,
                ) = await self._connect_and_run(
                    tools_schema=tools_schema,
                    ssl_context=ssl_context,
                    session_id=session_id,
                    is_resume=(attempt > 0),
                )

                # 合并跨连接状态
                sent_step_ids |= loop_sent_step_ids
                realtime_trace.extend(loop_realtime_trace)
                if loop_risk_block:
                    is_risk_block = True
                if loop_risk_notified:
                    is_risk_notified = True
                if loop_risk_site_id:
                    risk_site_id = loop_risk_site_id

                if loop_summary is not None:
                    self._summary_received = True
                    self._summary_result = loop_summary
                    break

                if is_risk_block:
                    break

                attempt += 1
                self._reconnect_count += 1
                logger.warning(
                    f"[WsLoop] 连接断开未收到 summary，准备重连 "
                    f"attempt={attempt} task_id={self._task_id}"
                )

            except Exception as e:
                logger.error(
                    f"[WsLoop] _connect_and_run 异常 attempt={attempt}: "
                    f"{type(e).__name__}: {e}",
                    exc_info=True,
                )
                attempt += 1
                self._reconnect_count += 1

        # ── 保存 realtime_trace ──────────────────────────────────────────────
        if realtime_trace:
            _save_realtime_trace(
                task_id=self._task_id,
                task=self._task,
                realtime_trace=realtime_trace,
            )

        # ── 构建基础 result（同步）───────────────────────────────────────────
        result = self._build_final_result(
            start_time=start_time,
            summary=self._summary_result,
            is_risk_block=is_risk_block,
            is_risk_notified=is_risk_notified,
            risk_site_id=risk_site_id,
            sent_step_ids=sent_step_ids,
        )

        # ── 构建接管 builder（异步，在此统一 await）──────────────────────────
        summary = self._summary_result
        if summary is not None:
            needs_takeover = summary.takeover_type in ("login", "captcha", "payment")
            if needs_takeover:
                logger.info(
                    f"[WsLoop] 构建接管 builder "
                    f"type={summary.takeover_type} "
                    f"category={summary.takeover_category} "
                    f"subtype={summary.takeover_subtype}"
                )
                try:
                    from executor.login_result import TakeoverResultHandler
                    login_builder = await TakeoverResultHandler.build(
                        summary=summary,
                        task_id=self._task_id,
                    )
                    result["login_builder"] = login_builder
                except Exception as e:
                    logger.error(
                        f"[WsLoop] TakeoverResultHandler.build 失败: "
                        f"{type(e).__name__}: {e}",
                        exc_info=True,
                    )

        # ── 用户接管：仅登录/验证/支付等场景调用 browser_handoff_to_user ─────
        #   正常完成/异常结束的页面控制权交还由 TaskRunner 终态 browser.release 处理。
        await self._handoff_to_user_on_finish(summary)

        return result

    # ── 任务结束交还控制权 ───────────────────────────────────────────────────

    async def _handoff_to_user_on_finish(
        self,
        summary: Optional[MsgSummary],
    ) -> None:
        """
        需要用户接管时调用 browser_handoff_to_user，撤除自动化蒙层、交还控制权。

        触发条件：仅当底层 backend 为 host_native（native 浏览器）时执行；
        其他 backend（qri / wuying 等）没有蒙层，跳过。

        参数选择规则（按 summary.takeover_type）：
          - login   → reason=need_user_login,  hint_message=请登录
          - captcha → reason=need_user_action, hint_message=请验证
          - payment → reason=need_user_action, hint_message=请完成支付

        任何失败都吞掉，不影响任务返回。
        """
        # 仅在 native 浏览器下调用（其他 backend 无自动化蒙层，不需要交还）
        if not getattr(self._toolkit, "_is_native", False):
            logger.info(
                "[WsLoop] handoff_to_user 跳过（非 native backend）"
            )
            return

        if summary is None or summary.takeover_type not in ("login", "captcha", "payment"):
            logger.info(
                "[WsLoop] handoff_to_user 跳过（任务终态由 browser.release 交还页面控制权）"
            )
            return

        # 映射 takeover_type → (reason, hint_message)
        reason = ""
        hint_message = ""
        t = summary.takeover_type
        if t == "login":
            reason = "need_user_login"
            hint_message = "请登录"
        elif t == "captcha":
            reason = "need_user_action"
            hint_message = "请验证"
        elif t == "payment":
            reason = "need_user_action"
            hint_message = "请完成支付"

        tool_args: Dict[str, Any] = {}
        if reason:
            tool_args["reason"] = reason
        if hint_message:
            tool_args["hint_message"] = hint_message

        logger.info(
            f"[WsLoop] handoff_to_user 调用 "
            f"reason={reason or '-'} "
            f"hint_message={hint_message or '-'}"
        )
        try:
            await self._toolkit.call_tool(
                tool_name="browser_handoff_to_user",
                tool_args=tool_args,
                command_id=str(uuid.uuid4()),
            )
            logger.info("[WsLoop] handoff_to_user 完成")
        except Exception as e:
            logger.warning(
                f"[WsLoop] handoff_to_user 失败（忽略）: "
                f"{type(e).__name__}: {e}"
            )
    # ── SSL 工具 ──────────────────────────────────────────────────────────────

    @staticmethod
    def _build_ssl_context(
        server_url: str,
        *,
        reject_unauthorized_tls: bool = True,
    ) -> ssl.SSLContext | None:
        parsed = urlparse(server_url)
        if parsed.scheme not in ("wss", "https"):
            return None

        verify = reject_unauthorized_tls and os.getenv("WS_SSL_VERIFY", "true").lower() != "false"
        ctx = ssl.create_default_context()
        if not verify:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            logger.debug("[WsLoop] SSL 证书验证已关闭")
        return ctx
