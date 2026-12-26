# 消息协议定义
# agent_server/protocol.py

"""
WS 消息协议（双方共用）

方向：C=Client(本地), S=Server(服务端)

C→S:
  init        初始化，携带任务信息和工具列表
  tool_result 工具执行结果（用户取消时复用该通道投递取消哨兵，见 TASK_CANCELLED_MARKER）
  ack         确认收到 summary

S→C:
  tool_call   要求本地执行工具
  summary     任务总结（最后一条）
  error       执行出错
  ping        心跳
"""
import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import json
import uuid
import time

from utils.logging_setup import get_logger

logger = get_logger("protocol")
_WHITE_IMG = (
    "UklGRkwAAABXRUJQVlA4IEAAAACwBQCdASpkAGQA"
    "Pm02mUmkIyKhIKgAgA2JaW7hc+AAY2upvcReWAa6"
    "m9xF5YBrqb3EXlgGngAA/v92IAAAAAAA"
)

# ── 取消哨兵 ──────────────────────────────────────────────────────────────────
# 用户取消任务时，客户端复用 tool_result 通道投递一条哨兵消息，让服务端立刻解除
# 服务端对 error / result 两个字段都做检测，命中其一即可。
CANCEL_SENTINEL_CALL_ID = "__task_cancelled__"
TASK_CANCELLED_MARKER = "__TASK_CANCELLED_BY_USER__"

# ── C → S ────────────────────────────────────────────────────────────────────

@dataclass
class MsgInit:
    type: str = "init"
    task_id: str = ""
    task: str = ""
    url: str = ""
    tools: List[dict] = field(default_factory=list)
    multimodal: bool = True
    tool_call_xml: str = "tool_call"
    args_xml: str = "arguments"
    max_iterations: int = 30               # ← 加这个
    session_id: str = ""       # ★ 新增：用于服务端关联会话/路由
    backend: str = ""          # ★ 新增：任务级 backend 标识（"local"/"wuying"/""）
    # ★ 新增：backend=local 时的子模式（"qri"/"native"/""）
    #   - "native"：客户端通过 Skill IPC 调用宿主 native 浏览器能力
    #   - "qri"（默认）：客户端使用 local_browser_sdk 拉起本地浏览器
    #   - ""：非 local backend 或未指定；服务端按 qri 处理
    backend_mode: str = ""

    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgInit":
        return MsgInit(
            task_id=d.get("task_id", ""),
            task=d.get("task", ""),
            url=d.get("url", ""),
            tools=d.get("tools", []),
            multimodal=d.get("multimodal", True),
            tool_call_xml=d.get("tool_call_xml", "tool_call"),
            args_xml=d.get("args_xml", "arguments"),
            max_iterations=d.get("max_iterations", 30),  # ← 加这个
            session_id=d.get("session_id", ""),
            backend=d.get("backend", ""),
            backend_mode=d.get("backend_mode", ""),
        )

@dataclass
class MsgToolResult:
    """本地发送：工具执行结果"""
    type: str = "tool_result"
    call_id: str = ""        # 对应 tool_call 的 call_id
    result: str = ""         # 工具返回値
    error: Optional[str] = None   # 执行出错时非 None
    # 截图（browser_take_screenshot 时填充）
    screenshot_b64: str = ""
    # 当前页面快照
    page_snapshot: str = ""
    timestamp: float = field(default_factory=time.time)
    # ★ 工具执行完毕后客户端当前活跃的 backend（如 Playwright context id）
    active_backend: str = ""

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgToolResult":
        return MsgToolResult(
            call_id=d.get("call_id", ""),
            result=d.get("result", ""),
            error=d.get("error"),
            screenshot_b64=d.get("screenshot_b64", ""),
            page_snapshot=d.get("page_snapshot", ""),
            active_backend=d.get("active_backend", ""),
        )


@dataclass
class MsgAck:
    """本地发送：确认收到 summary"""
    type: str = "ack"
    task_id: str = ""

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)


# ── S → C ────────────────────────────────────────────────────────────────────

@dataclass
class MsgToolCall:
    """服务端发送：要求本地执行工具"""
    type: str = "tool_call"
    call_id: str = field(
        default_factory=lambda: str(uuid.uuid4())
    )
    tool_name: str = ""
    tool_args: Dict[str, Any] = field(default_factory=dict)
    # 是否需要返回截图（browser_take_screenshot 时为 True）
    need_screenshot: bool = False
    # 是否需要返回页面快照
    need_snapshot: bool = False
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgToolCall":
        return MsgToolCall(
            call_id=d.get("call_id", ""),
            tool_name=d.get("tool_name", ""),
            tool_args=d.get("tool_args", {}),
            need_screenshot=d.get("need_screenshot", False),
            need_snapshot=d.get("need_snapshot", False),
        )

# 登录类型常量
LOGIN_TYPE_QRCODE = "qrcode"
LOGIN_TYPE_SMS    = "sms"
LOGIN_TYPE_MANUAL = "manual"

# SMS 子阶段常量
SMS_STAGE_NEED_PHONE = "need_phone"
SMS_STAGE_NEED_CODE  = "need_code"


# ── ExecutionTrace 数据结构 ───────────────────────────────────────────────────

@dataclass
class ExecutionTraceSubStep:
    """脚本工具的子步骤摘要"""
    tool_name: str = ""
    detail: str = ""
    result_preview: str = ""

    def to_dict(self) -> dict:
        return {
            "tool_name":      self.tool_name,
            "detail":         self.detail,
            "result_preview": self.result_preview,
        }

    @staticmethod
    def from_dict(d: dict) -> "ExecutionTraceSubStep":
        return ExecutionTraceSubStep(
            tool_name      = d.get("tool_name", ""),
            detail         = d.get("detail", ""),
            result_preview = d.get("result_preview", ""),
        )
@dataclass
class ExecutionTraceStep:
    step_id: int = 0
    tool_name: str = ""
    detail: str = ""
    intent: str = ""               # ★ 新增
    screenshot_url: str = ""
    result_screenshot_b64: str = ""
    is_script: bool = False
    sub_steps: list = field(default_factory=list)
    is_white_screen: bool = False

    def to_dict(self) -> dict:
        return {
            "step_id":               self.step_id,
            "tool_name":             self.tool_name,
            "detail":                self.detail,
            "intent":                self.intent,          # ★ 新增
            "screenshot_url":        self.screenshot_url,
            "result_screenshot_b64": self.result_screenshot_b64,
            "is_script":             self.is_script,
            "is_white_screen":       self.is_white_screen,
            "sub_steps": [
                s.to_dict() if isinstance(s, ExecutionTraceSubStep) else s
                for s in self.sub_steps
            ],
        }

    @staticmethod
    def from_dict(d: dict) -> "ExecutionTraceStep":
        return ExecutionTraceStep(
            step_id               = d.get("step_id", 0),
            tool_name             = d.get("tool_name", ""),
            detail                = d.get("detail", ""),
            intent                = d.get("intent", ""),   # ★ 新增
            screenshot_url        = d.get("screenshot_url", ""),
            result_screenshot_b64 = d.get("result_screenshot_b64", ""),
            is_script             = d.get("is_script", False),
            is_white_screen       = d.get("is_white_screen", False),
            sub_steps = [
                ExecutionTraceSubStep.from_dict(s)
                for s in d.get("sub_steps", [])
                if isinstance(s, dict)
            ],
        )

@dataclass
class MsgSummary:
    type: str = "summary"
    task_id: str = ""
    success: bool = False
    result: str = ""
    steps: int = 0
    cost_time: float = 0.0
    # ── 兼容旧字段（保留赋值，新代码读 takeover_* 字段）──
    login_required: bool = False
    login_type: str = ""
    login_hint: str = ""
    qrcode_image_b64: str = ""
    qrcode_image_url: str = ""
    sms_stage: str = ""
    desktop_url: str = ""
    # ── ★ 新增接管字段 ──────────────────────────────────
    takeover_type: str = ""       # "login" | "captcha" | ""
    takeover_category: str = ""   # "qrcode" | "sms" | "manual" | ""
    takeover_subtype: str = ""    # "need_phone" | "need_code" | "slider" | "image_select" | "recaptcha" | "unknown"
    takeover_hint: str = ""       # 服务端 LLM 生成文案，空时客户端走兜底
    # ── ★ 新增失败分类字段（仅普通失败时使用）──────────────
    failure_subtype: str = ""          # "task_unachievable" | "execution_issue" | "client_cancelled" | ""
    failure_subtype_reason: str = ""   # 服务端判定失败子类型的依据
    # ────────────────────────────────────────────────────
    execution_trace: list = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        data = dict(self.__dict__)
        data["execution_trace"] = [
            s.to_dict() if isinstance(s, ExecutionTraceStep) else s
            for s in self.execution_trace
        ]
        return json.dumps(data, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgSummary":
        fields = MsgSummary.__dataclass_fields__
        obj = MsgSummary(**{k: d[k] for k in fields if k in d})
        obj.execution_trace = [
            ExecutionTraceStep.from_dict(s)
            if isinstance(s, dict) else s
            for s in d.get("execution_trace", [])
        ]
        return obj

# ── S→C：请求获取桌面连接（manual 类型）─────────────────────────────────────
# scripts/executor/protocol.py
# 修改 MsgGetDesktopUrl，新增 target_id 字段

@dataclass
class MsgGetDesktopUrl:
    type: str = "get_desktop_url"
    call_id: str = field(
        default_factory=lambda: str(uuid.uuid4())
    )
    target_id: str = ""          # ← 新增
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgGetDesktopUrl":
        return MsgGetDesktopUrl(
            call_id=d.get("call_id", ""),
            target_id=d.get("target_id", ""),   # ← 新增
        )


# ── C→S：返回桌面连接结果 ────────────────────────────────────────────────────
@dataclass
class MsgDesktopUrlResult:
    type: str = "desktop_url_result"
    call_id: str = ""
    desktop_url: str = ""
    backend: str = ""
    target_id: str = ""          # ← 新增
    error: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgDesktopUrlResult":
        return MsgDesktopUrlResult(
            call_id=d.get("call_id", ""),
            desktop_url=d.get("desktop_url", ""),
            backend=d.get("backend", ""),
            target_id=d.get("target_id", ""),   # ← 新增
            error=d.get("error"),
        )

@dataclass
class MsgError:
    """服务端发送：执行出错"""
    type: str = "error"
    message: str = ""
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)


class WsToolBridge:
    """
    服务端通过 WS 调用本地工具的桥接器。
    发送 tool_call → 等待 tool_result → 返回结果。
    """

    def __init__(self, ws: "WebSocket", timeout: float = 120.0):
        self._ws = ws
        self._timeout = timeout
        self._pending: Dict[str, asyncio.Future] = {}
        self._latest_page: str = ""   # 最新页面快照缓存，供 Skill 使用

    def feed_result(self, msg: MsgToolResult) -> None:
        """由 WS 消息循环调用，分发结果给等待的 Future"""
        fut = self._pending.get(msg.call_id)
        if fut and not fut.done():
            if msg.error:
                fut.set_exception(
                    RuntimeError(f"本地工具错误: {msg.error}")
                )
            else:
                fut.set_result(msg)

    async def call(
        self,
        tool_name: str,
        tool_args: Dict[str, Any],
        need_screenshot: bool = False,
        need_snapshot: bool = False,
    ) -> MsgToolResult:
        """发送 tool_call，等待并返回 MsgToolResult"""
        call_id = str(uuid.uuid4())
        msg = MsgToolCall(
            call_id=call_id,
            tool_name=tool_name,
            tool_args=tool_args,
            need_screenshot=need_screenshot,
            need_snapshot=need_snapshot,
        )
        fut: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending[call_id] = fut

        try:
            await self._ws.send_text(msg.to_json())
            logger.debug(
                f"[Bridge] → {tool_name} call_id={call_id[:8]}"
            )
            result: MsgToolResult = await asyncio.wait_for(
                asyncio.shield(fut), timeout=self._timeout
            )
            # 更新页面缓存
            if result.page_snapshot:
                self._latest_page = result.page_snapshot

            logger.debug(
                f"[Bridge] ← {tool_name} "
                f"result_len={len(result.result)} "
                f"snapshot_len={len(result.page_snapshot)}"
            )
            return result
        except asyncio.TimeoutError:
            raise TimeoutError(
                f"工具 '{tool_name}' 超时 {self._timeout}s"
            )
        finally:
            self._pending.pop(call_id, None)

    async def take_screenshot(self) -> tuple[str, str]:
        """
        截图并返回 (screenshot_b64, page_snapshot)
        """
        result = await self.call(
            "browser_take_screenshot",
            {},
            need_screenshot=True,
            need_snapshot=True,
        )
        return result.screenshot_b64 or _WHITE_IMG, result.page_snapshot or ""

    async def navigate(self, url: str) -> str:
        """导航到 URL，返回页面快照"""
        result = await self.call(
            "browser_navigate",
            {"url": url},
            need_snapshot=True,
        )
        return result.page_snapshot or result.result

    async def browser_snapshot(self) -> str:
        """获取当前页面快照（fallback 用）"""
        result = await self.call(
            "browser_snapshot", {}, need_snapshot=True
        )
        if result.page_snapshot:
            self._latest_page = result.page_snapshot
        return result.page_snapshot or result.result


@dataclass
class MsgRiskWarning:
    """
    服务端 → 客户端：风险提示

    blocking=True  操作类任务，服务端在此消息后直接结束，不再发 summary
                   客户端构建风险卡片 + 模板话术后结束消息循环
    blocking=False 信息获取类任务，服务端继续跑 agent loop
                   客户端构建提示卡片后继续监听消息
    """
    type: str = "risk_warning"
    site_id: str = ""        # 风险站点标识，如 "xiaohongshu"
    task_type: str = ""      # "action" | "info"
    blocking: bool = True    # True=打断执行 False=不打断
    risk_hint: str = ""      # 风险提示文案，由服务端生成，客户端用于构建卡片
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgRiskWarning":
        return MsgRiskWarning(
            site_id=d.get("site_id", ""),
            task_type=d.get("task_type", ""),
            blocking=d.get("blocking", True),
            risk_hint=d.get("risk_hint", ""),
        )

@dataclass
class MsgStepTrace:
    """
    服务端 → 客户端：单步执行轨迹（实时推送）
    """
    type: str = "step_trace"
    task_id: str = ""
    step: ExecutionTraceStep = field(default_factory=ExecutionTraceStep)
    timestamp: float = field(default_factory=time.time)

    @staticmethod
    def from_dict(d: dict) -> "MsgStepTrace":
        return MsgStepTrace(
            task_id=d.get("task_id", ""),
            step=(
                ExecutionTraceStep.from_dict(d["step"])
                if isinstance(d.get("step"), dict)
                else ExecutionTraceStep()
            ),
        )



@dataclass
class MsgResume:
    """客户端重连后发送，请求恢复已有任务会话"""
    type: str = "resume"
    task_id: str = ""          # 要恢复的任务 ID
    last_step: int = 0         # 客户端已收到的最后一个 step_id（用于断点续传）
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgResume":
        return MsgResume(
            task_id=d.get("task_id", ""),
            last_step=d.get("last_step", 0),
        )

@dataclass
class MsgResumeAck:
    """服务端响应 resume 请求"""
    type: str = "resume_ack"
    task_id: str = ""
    accepted: bool = False     # True=任务仍在运行可恢复，False=任务已结束或不存在
    reason: str = ""           # rejected 时的原因
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "MsgResumeAck":
        return MsgResumeAck(
            task_id=d.get("task_id", ""),
            accepted=d.get("accepted", False),
            reason=d.get("reason", ""),
        )
