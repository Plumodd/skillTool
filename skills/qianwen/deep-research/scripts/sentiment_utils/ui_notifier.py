"""
ui_notifier - 舆情技能专用的 UI 进度上报

设计目标：
  舆情采集模块复用 browser_skill 运行时目录里的
  NewWsLocalLoop，但希望在工具调用入口按舆情自己的文案上报 UI 进度。
  为了不污染 browser_skill 运行时（未来可能替换成软链/subtree/共用包），
  把上报逻辑独立放在本模块，run_social.py 里通过猴子补丁挂载到
  NewWsLocalLoop._handle_tool_call。

当前仅覆盖 browser_navigate：
  文案：`{seq}. 正在浏览网页 {url}`
  序号：按 task_id 独立计数（同一任务内递增）

通道：
  走 qwen_agent_skill_sdk.ctx.call_tool("ui.status_hit", {...})
  —— statusHint 完整快照通道，不进 LLM 上下文；同一 skillName 在同一 prompt 内
  只维护一个活动 statusHint，调用方每次提交完整快照，前端按 id/revision 原位替换。
  失败一律静默：本模块纯粹是 UI 增强，不能影响业务流程。

契约要点（详见 report_new.md §5）：
  - summary 可选字符串（此处固定为空，前端不展示摘要行）
  - lines 必填非空字符串数组，服务端仅持久化尾部 100 行，此处同步本地裁剪
  - isEnd 可选布尔，仅 True 才结束当前 statusHint（此处仅推进度，由 emit_status_hit_end 收口）
  - 每次提交都是完整快照，不是 delta
"""

from __future__ import annotations

import logging
import threading
from typing import Any

logger = logging.getLogger(__name__)

# 按 task_id 隔离的状态：
#   _step_seq: 递增序号，跟前端展示序号语义对齐
#   _status_lines: statusHint 的 lines 完整快照，尾部 100 行本地裁剪
#   _last_fingerprint / _last_fingerprint_count: 相邻语义去重，
#     同 fingerprint 最多保留 2 次连续追加，第 3 次起跳过
_seq_lock = threading.Lock()
_step_seq: dict[str, int] = {}
_status_lines: dict[str, list[str]] = {}
_last_fingerprint: dict[str, str] = {}
_last_fingerprint_count: dict[str, int] = {}
# 舆情场景通常步骤较少（一次任务几十步以内），且前端只需要展示最近的进度，
# 注意：host 侧独立兜底裁剪尾部 100 行，此处更严格的裁剪是主动收敛。
_STATUS_MAX_LINES = 60
_STATUS_MAX_ADJACENT_REPEAT = 2


def _push_status_hit(task_id: str, fingerprint: str, text: str) -> None:
    """通用 statusHint 推送：追加一条 text 到 task_id 的完整快照并整体上报。

    fingerprint 用于相邻去重（`{tool_name}|{key}` 之类的语义指纹），传空串
    表示不做去重（每次都追加）。
    """
    with _seq_lock:
        if fingerprint and _last_fingerprint.get(task_id) == fingerprint:
            count = _last_fingerprint_count.get(task_id, 0) + 1
            if count > _STATUS_MAX_ADJACENT_REPEAT:
                return
            _last_fingerprint_count[task_id] = count
        else:
            _last_fingerprint[task_id] = fingerprint
            _last_fingerprint_count[task_id] = 1
        seq = _step_seq.get(task_id, 0) + 1
        _step_seq[task_id] = seq
        line = f"{seq}. {text}" if not text.startswith(f"{seq}.") else text
        lines = _status_lines.setdefault(task_id, [])
        lines.append(line)
        if len(lines) > _STATUS_MAX_LINES:
            del lines[: len(lines) - _STATUS_MAX_LINES]
        snapshot_lines = list(lines)
    try:
        from qwen_agent_skill_sdk import ctx  # type: ignore
        ctx.call_tool("ui.status_hit", {
            "summary": "",
            "lines": snapshot_lines,
            "isEnd": False,
        })
    except Exception as exc:
        logger.debug("[ui_notifier] ui.status_hit 失败（忽略）: %s", exc)


def emit_status_hit_end(task_id: str, fallback_line: str = "任务已结束") -> None:
    """收尾时结束当前 task_id 的 statusHint（isEnd=True）。

    契约要求结束帧携带完整快照；summary 固定空串，lines 空时以 fallback_line 兜底。
    同步清理本地状态，避免残留。
    """
    with _seq_lock:
        lines = list(_status_lines.get(task_id) or [])
        _status_lines.pop(task_id, None)
        _step_seq.pop(task_id, None)
        _last_fingerprint.pop(task_id, None)
        _last_fingerprint_count.pop(task_id, None)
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
        logger.debug("[ui_notifier] ui.status_hit end 失败（忽略）: %s", exc)


def push_navigate_update(task_id: str, url: str) -> None:
    """收到 browser_navigate 指令时向主 agent UI 推一条进度提示。

    以 `browser_navigate|{url}` 作为语义指纹做相邻去重，避免同一 URL 连触发
    塞满 statusHint。
    """
    if not url:
        return
    fingerprint = f"browser_navigate|{url}"
    _push_status_hit(task_id, fingerprint, f"正在浏览网页 {url}")

def maybe_notify_tool_call(task_id: str, tool_name: str, tool_args: dict) -> None:
    """在工具调用入口按 tool_name 分派上报动作。

    当前只处理 browser_navigate；后续要覆盖其他工具（如 browser_crawl_and_extract）
    只需在这里加分支，run.py 无需再改。
    """
    if tool_name == "browser_navigate":
        url = ""
        try:
            url = str((tool_args or {}).get("url", "")).strip()
        except Exception:
            url = ""
        if url:
            push_navigate_update(task_id, url)
