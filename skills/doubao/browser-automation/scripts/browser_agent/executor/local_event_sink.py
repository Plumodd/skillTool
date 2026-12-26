"""
LocalEventSink - Host 子进程浏览器场景的事件输出

设计：当 BROWSER_BACKEND=qri/native 时（兼容旧值 local，browser-skill 作为 cowork-agent 的子进程），
不再走夸克 BRIGE_URL POST，而是往 stdout 写 NDJSON 事件，
让父进程（cowork-agent）通过 child.stdout 流式解析并转发给前端。

事件类型（每行一个 JSON）：
- {"type":"card","status":"processing|complete","new_group":bool,
   "parts":[{"content":"...","meta_data":{...}}, ...]}     ← 通用卡片
- {"type":"step","step_id":N,"tool_name":"...","detail":"...",
   "intent":"...","screenshot_b64":"...","screenshot_url":"...",
   "is_white_screen":bool}                                  ← MsgStepTrace
- {"type":"takeover","takeover_type":"login|captcha|payment",
   "takeover_category":"...","takeover_subtype":"...",
   "takeover_hint":"...","qrcode_image_url":"...",
   "qrcode_image_b64":"...","desktop_url":""}              ← 接管事件
- {"type":"risk","site_id":"...","task_type":"...",
   "blocking":bool,"risk_hint":"..."}                       ← 风险事件
- {"type":"alert","title":"...","subtitle":"...",
   "task_status":"..."}                                     ← 提醒卡
- {"type":"done","success":bool,"result":"...","steps":N,
   "cost_time":N.NN}                                        ← 任务结束
- {"type":"control_release","ok":bool,"reason":"...",
   "status":"...","error":{...}}                             ← 页面控制权交还失败/状态事件

所有事件统一带 "_source":"browser-skill" 字段，供 UI 解析时区分 / 防误判
（其他工具的 stdout 偶然产生 JSON 行不会被误识别为本 skill 的事件）。
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional, TYPE_CHECKING

from utils.browser_mode import is_native_mode, is_qri_mode
from utils.logging_setup import get_logger

if TYPE_CHECKING:
    from utils.updata_message import MessageBuilder
    from executor.protocol import (
        MsgSummary, MsgRiskWarning, MsgStepTrace,
    )

logger = get_logger(__name__)

_BACKEND_ENV = "BROWSER_BACKEND"

# stdout 写锁，避免多线程交错
_write_lock = threading.Lock()
_event_log_lock = threading.Lock()

# 事件来源标识：UI 侧靠这个字段过滤本 skill 的事件，避免其他 stdout 行被误判
_SOURCE_TAG = "browser-skill"
_STDOUT_EVENTS_LOG_NAME = "stdout_events.jsonl"

# ── ui.status_hit 状态快照 ──────────────────────────────────────────────
# 每个 task_id 独立维护：
#   - _ui_step_seq: 展示序号计数，跟 apps/desktop 的 BrowserSkillStepsCard 里
#     `idx + 1` 语义对齐（后端 step_id 可能不连续，递增计数器更贴近前端体感）。
#   - _ui_status_lines: statusHint 的 lines 完整快照。ui.status_hit 契约要求
#     调用方每次提交完整快照（非 delta），host 兜底仅保留尾部 100 行，此处
#     同样按尾部 100 行本地裁剪，避免长任务内存膨胀。
_ui_seq_lock = threading.Lock()
_ui_step_seq: dict[str, int] = {}
_ui_status_lines: dict[str, list[str]] = {}
# 记录每个 task_id 最近一次追加的语义指纹（tool_name + intent）及其连续出现次数，
# 用于相邻去重：同一 fingerprint 最多保留 2 次连续追加，第 3 次起跳过，
# 避免 statusHint 被服务端重发 / 同 intent 连触发塞爆。
_ui_last_fingerprint: dict[str, str] = {}
_ui_last_fingerprint_count: dict[str, int] = {}
_UI_STATUS_MAX_LINES = 100
_UI_STATUS_MAX_ADJACENT_REPEAT = 2

def is_local_mode() -> bool:
    """兼容 API：检查当前是否由 Host 子进程接收 stdout 事件。"""
    return is_native_mode() or is_qri_mode()

# ── 事件抑制开关 ────────────────────────────────────────────────────────
# 默认 "0" 不抑制，保持 browser-skill 原行为；调用方（如某些 skill 的 run.py）
# 可在启动前设置 = "1" 关掉对应事件，减少 stdout 体积、避免被父进程截断误判。
_SUPPRESS_CARD_ENV = "BROWSER_SKILL_SUPPRESS_CARD"
_SUPPRESS_STEP_ENV = "BROWSER_SKILL_SUPPRESS_STEP"

def _is_card_suppressed() -> bool:
    return os.getenv(_SUPPRESS_CARD_ENV, "0").strip() == "1"

def _is_step_suppressed() -> bool:
    return os.getenv(_SUPPRESS_STEP_ENV, "0").strip() == "1"

def _skill_root() -> Path:
    root = os.getenv("QWEN_SKILL_ROOT", "").strip()
    if root:
        return Path(root)
    from utils.paths import get_var_dir
    return get_var_dir()

def _append_stdout_event_log(line: str) -> None:
    try:
        log_dir = _skill_root() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        with _event_log_lock:
            with (log_dir / _STDOUT_EVENTS_LOG_NAME).open("a", encoding="utf-8") as fp:
                fp.write(line + "\n")
    except Exception as exc:
        logger.warning("[LocalEventSink] stdout event log 写入失败（忽略）: %s", exc)

def _write_event(event: dict) -> None:
    """
    往 stdout 写一行 JSON。

    用 sys.__stdout__ 直写，绕过 RotatingStreamToFile 的日志重定向（这是 new_run_task._setup
    设的，会把 stdout 全部转储到日志文件）——事件必须能被父进程读到。

    统一注入 _source 字段（UI 侧解析校验，防止误判其他 stdout JSON 行）。
    """
    try:
        event.setdefault("_source", _SOURCE_TAG)
        line = json.dumps(event, ensure_ascii=False)
        with _write_lock:
            _append_stdout_event_log(line)
            sys.__stdout__.write(line + "\n")
            sys.__stdout__.flush()
    except Exception as exc:
        logger.warning("[LocalEventSink] write 失败（忽略）: %s", exc)

# ── 对外接口 ────────────────────────────────────────────────────────────

def emit_card(
    builder: "MessageBuilder",
    *,
    status: str = "processing",
    new_group: bool = True,
) -> None:
    """从 MessageBuilder 构建 card 事件

    若调用方设置了 `BROWSER_SKILL_SUPPRESS_CARD=1`，直接 no-op。
    """
    # ⚠️ 临时短路：为减少耗时，暂时禁用 card 事件下发。
    # 下方原实现代码保留不删，恢复时删掉本 return 即可。
    return
    if _is_card_suppressed():
        return
    try:
        parts = builder.build_parts()
    except Exception as exc:
        logger.warning("[LocalEventSink] build_parts 失败（忽略）: %s", exc)
        parts = []
    _write_event({
        "type": "card",
        "status": status,
        "new_group": new_group,
        "parts": parts,
        "timestamp": int(time.time() * 1000),
    })


def emit_step(step: Any, task_id: str) -> None:
    """从 ExecutionTraceStep 构建 step 事件

    若调用方设置了 `BROWSER_SKILL_SUPPRESS_STEP=1`，直接 no-op。

    ★ local 模式下不需要截图/白屏字段：UI 已通过其它通道获取（或本就不展示），
      这些字段（尤其是 `screenshot_b64`，单帧可达 100KB+）会快速塞满父进程 BashTool
      的 stdout 30K 截断阈值，导致 LLM 误判脚本退出。

    ★ 同步向主 agent UI 推送一条 `ui.update`（走 skill IPC → 顶层"💭 思考"泡泡），
      文本格式跟 apps/desktop BrowserSkillStepsCard 的展示对齐：
        `{序号}. 执行 {tool_name} · {intent}`（intent 可选）
      IPC 调用后台线程 fire-and-forget，失败静默降级，不阻塞主循环。
      无活动 prompt 时 host 侧 no-op，skill 不判断。
    """
    if _is_step_suppressed():
        return
    step_dict = step.to_dict() if hasattr(step, "to_dict") else dict(step)
    _write_event({
        "type": "step",
        "task_id": task_id,
        "step_id": step_dict.get("step_id", 0),
        "tool_name": step_dict.get("tool_name", ""),
        "detail": step_dict.get("detail", ""),
        "intent": step_dict.get("intent", ""),
        # ── local 模式不需要：截图 URL / base64 截图 / 白屏标记 ──
        # "screenshot_url": step_dict.get("screenshot_url", ""),
        # "screenshot_b64": step_dict.get("result_screenshot_b64", ""),
        # "is_white_screen": step_dict.get("is_white_screen", False),
        "is_script": step_dict.get("is_script", False),
        "timestamp": int(time.time() * 1000),
    })
    _push_ui_update(
        task_id=task_id,
        tool_name=step_dict.get("tool_name", ""),
        intent=step_dict.get("intent", ""),
    )

def _push_ui_update(task_id: str, tool_name: str, intent: str) -> None:
    """按前端展示格式向主 agent UI 推一条 live 进度提示。

    走 skill IPC 的 `ui.status_hit`（详见 report_new.md §5 与 packages/
    agent-capabilities/src/skills/skillIpcTools 中 statusHint 通道说明）—— 纯
    live 通道，不进 LLM 上下文；同一 skillName 在同一 prompt 内只维护一个
    活动 statusHint，调用方每次提交完整快照，前端按 id/revision 原位替换。

    实现要点：
      - 单个 task_id 维护本地 lines 完整快照，尾部裁剪 100 行；
      - 追加当前 step 的一条 `{seq}. 执行 {tool_name} · {intent}` 后整体推送；
      - summary 使用最后一条 line，作为紧凑摘要；
      - 中间步骤 isEnd=False；结束由 `emit_status_hit_end` 单独收口；
      - 相邻语义去重：`tool_name + intent` 与上一次完全一致时跳过，
        与卡片链路 `sent_intents` 语义对齐，避免服务端重发 / 同 intent 连触发
        让 statusHint 塞满重复行。

    调用是同步阻塞的（Python skill sdk `_rpc` 通过 Unix socket 请求 host），但
    handler 只做一次 `emitToSession` push，无 I/O，实际耗时几毫秒；对比同函数
    里已有的 `_write_event(sys.__stdout__.write)` 也是同步阻塞 I/O，此处不再
    单独起线程避免不必要的复杂度。

    任何失败（sdk 不存在、host 不支持、非官方 skill 被拒等）一律静默：本函数
    纯粹是 UI 增强，失败不能影响业务 step 事件。
    """
    if not tool_name and not intent:
        return
    fingerprint = f"{tool_name}|{intent}"
    with _ui_seq_lock:
        if _ui_last_fingerprint.get(task_id) == fingerprint:
            count = _ui_last_fingerprint_count.get(task_id, 0) + 1
            if count > _UI_STATUS_MAX_ADJACENT_REPEAT:
                # 已达连续重复上限，跳过本次追加与推送
                return
            _ui_last_fingerprint_count[task_id] = count
        else:
            _ui_last_fingerprint[task_id] = fingerprint
            _ui_last_fingerprint_count[task_id] = 1
        seq = _ui_step_seq.get(task_id, 0) + 1
        _ui_step_seq[task_id] = seq
        text = f"{seq}. 执行 {tool_name}"
        if intent:
            text = f"{text} · {intent}"
        lines = _ui_status_lines.setdefault(task_id, [])
        lines.append(text)
        # ui.status_hit host 侧兜底裁剪尾部 100 行，此处同步裁剪本地快照
        if len(lines) > _UI_STATUS_MAX_LINES:
            del lines[: len(lines) - _UI_STATUS_MAX_LINES]
        snapshot_lines = list(lines)
    try:
        from qwen_agent_skill_sdk import ctx  # type: ignore
        # ui.status_hit 契约：summary 可选字符串（此处固定为空，前端不展示摘要行），
        # lines 必填非空字符串数组，isEnd 可选布尔（仅 True 才结束当前 statusHint）。
        ctx.call_tool("ui.status_hit", {
            "summary": "",
            "lines": snapshot_lines,
            "isEnd": False,
        })
    except Exception as exc:
        logger.debug("[LocalEventSink] ui.status_hit 失败（忽略）: %s", exc)


def emit_status_hit_end(task_id: str, fallback_line: str = "任务已结束") -> None:
    """收尾时结束当前 task_id 的 statusHint（isEnd=True）。

    ui.status_hit 契约要求：结束帧必须携带完整快照 + isEnd=True。前端会依据
    该帧把执行卡片切到终态，同一 statusHint 后续迟到帧会被 host 忽略。
    summary 固定为空字符串（与 `_push_ui_update` 对齐，前端不展示摘要行）；
    没有历史 lines 时以 `fallback_line` 兜底一条，保证 lines 数组非空（契约必填）。
    """
    with _ui_seq_lock:
        lines = list(_ui_status_lines.get(task_id) or [])
        _ui_status_lines.pop(task_id, None)
        _ui_step_seq.pop(task_id, None)
        _ui_last_fingerprint.pop(task_id, None)
        _ui_last_fingerprint_count.pop(task_id, None)
    if not lines:
        lines = [fallback_line or "任务已结束"]
    try:
        from qwen_agent_skill_sdk import ctx  # type: ignore
        ctx.call_tool("ui.status_hit", {
            "summary": "",
            "lines": lines,
            "isEnd": True,
        })
    except Exception as exc:
        logger.debug("[LocalEventSink] ui.status_hit end 失败（忽略）: %s", exc)


def emit_takeover(summary: Any) -> None:
    """从 MsgSummary 构建 takeover 事件

    ★ local 模式下不需要二维码/桌面接管字段：本地浏览器场景用户直接在桌面浏览器
      完成登录/验证，无需通过事件传 qrcode/desktop URL。这些字段（尤其 b64 二维码）
      会增加 stdout 体积，对 local 场景毫无价值。
    """
    _write_event({
        "type": "takeover",
        "takeover_type": getattr(summary, "takeover_type", ""),
        "takeover_category": getattr(summary, "takeover_category", ""),
        "takeover_subtype": getattr(summary, "takeover_subtype", ""),
        "takeover_hint": getattr(summary, "takeover_hint", ""),
        # ── local 模式不需要：二维码（URL/b64）、远程桌面接管 URL ──
        # "qrcode_image_url": getattr(summary, "qrcode_image_url", ""),
        # "qrcode_image_b64": getattr(summary, "qrcode_image_b64", ""),
        # "desktop_url": getattr(summary, "desktop_url", ""),
        "login_required": getattr(summary, "login_required", False),
        "timestamp": int(time.time() * 1000),
    })


def emit_risk(risk: Any) -> None:
    """从 MsgRiskWarning 构建 risk 事件"""
    _write_event({
        "type": "risk",
        "site_id": getattr(risk, "site_id", ""),
        "task_type": getattr(risk, "task_type", ""),
        "blocking": getattr(risk, "blocking", True),
        "risk_hint": getattr(risk, "risk_hint", ""),
        "timestamp": int(time.time() * 1000),
    })


def emit_alert(
    title: str,
    subtitle: str = "",
    task_status: str = "processing",
) -> None:
    """提醒卡事件"""
    _write_event({
        "type": "alert",
        "title": title,
        "subtitle": subtitle,
        "task_status": task_status,
        "timestamp": int(time.time() * 1000),
    })


def emit_done(
    success: bool,
    result: str,
    *,
    steps: int = 0,
    cost_time: float = 0.0,
    extra: Optional[dict] = None,
) -> None:
    """任务结束事件

    同时对所有活跃 task 的 statusHint 做 isEnd=True 收尾（每个 skill 生命周期
    通常只跑一个 task，这里做防御式全量关闭，避免残留 statusHint 长期挂着）。
    """
    # 先结束所有活跃 statusHint，再写 done 事件（顺序不影响正确性，但语义上
    # statusHint 属于任务过程状态，应先于 done 事件收口）。
    fallback_line = "任务已完成" if success else "任务已结束"
    with _ui_seq_lock:
        active_task_ids = list(_ui_status_lines.keys())
    for task_id in active_task_ids:
        emit_status_hit_end(task_id, fallback_line=fallback_line)

    event = {
        "type": "done",
        "success": success,
        "result": result,
        "steps": steps,
        "cost_time": cost_time,
        "timestamp": int(time.time() * 1000),
    }
    if extra:
        event.update(extra)
    _write_event(event)


def emit_control_release(
    *,
    ok: bool,
    reason: str,
    status: str,
    error: Any = None,
) -> None:
    """页面控制权交还状态事件。"""
    event = {
        "type": "control_release",
        "ok": ok,
        "reason": reason,
        "status": status,
        "timestamp": int(time.time() * 1000),
    }
    if error is not None:
        event["error"] = error
    _write_event(event)


def emit_error(message: str, **kwargs: Any) -> None:
    """错误事件（同时也是 done 事件的特例）"""
    emit_done(False, message, extra=kwargs or None)
