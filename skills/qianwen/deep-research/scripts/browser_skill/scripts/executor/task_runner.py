# scripts/executor/task_runner.py
"""
TaskRunner - 浏览器任务执行引擎

职责：
  - 定义 TaskRunnerConfig 参数容器
  - 提供 make_arg_parser() 供 CLI 入口复用
  - run() 执行完整任务流程，SDK 以 async context manager 形式注入

设计原则：
  - 唯一差异注入点：sdk_cm_factory
  - 所有副作用集中在 _print_result_impl()
  - 纯计算委托给 utils/run_task_helpers
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import datetime
import logging
import os
import sys
import time
import traceback
import uuid
from dataclasses import dataclass, field
from typing import AsyncContextManager, Callable, Optional

from utils.run_task_helpers import (
    build_agent_hint,
    build_execution_parts,
    flush_all_log_handlers,
    save_data_to_file,
)


# ── 参数容器 ──────────────────────────────────────────────────────────────────

@dataclass
class TaskRunnerConfig:
    """
    任务执行参数容器。

    由 CLI 入口从 argparse.Namespace 构建后传入 run()。
    """
    task: str
    url: str
    max_iterations: int = 0  # 0 → 读配置文件默认值
    gui_mode: bool = True
    risk_confirmed: str = ""  # "" | "blocking" | "notified"
    multimodal: bool = True
    show_execution: bool = True
    task_id: str = ""  # 空则自动生成
    task_brief: str = ""  # 任务简短描述（2-10 字），仅 native 模式下用作浏览器标签组名称；空则不设置


# ── 共用 argparse ─────────────────────────────────────────────────────────────

def make_arg_parser(description: str = "浏览器任务执行器") -> argparse.ArgumentParser:
    """
    返回两个 CLI 入口共用的 ArgumentParser。

    CLI 入口可在拿到 parser 后继续 add_argument() 追加自有参数。
    """
    parser = argparse.ArgumentParser(
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    # ── 必填 ──────────────────────────────────────────────────────────────
    parser.add_argument(
        "--task",
        required=True,
        help="任务描述文本",
    )
    parser.add_argument(
        "--url",
        required=True,
        help="任务起始 URL",
    )
    # ── 执行控制 ──────────────────────────────────────────────────────────
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=0,
        help="最大迭代次数（0 则读配置文件默认值）",
    )
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="禁用 GUI 模式（不使用坐标点击等扩展工具）",
    )
    parser.add_argument(
        "--risk-confirmed",
        choices=["blocking", "notified"],
        default="",
        dest="risk_confirmed",
        help=(
            "风险确认状态（由框架传入，勿手动拼接到 --task）：\n"
            "  blocking  操作类风险，用户已点击「确认风险，继续执行」\n"
            "  notified  读取类风险，本会话已发送过非阻断风险提示"
        ),
    )
    # ── 输出控制 ──────────────────────────────────────────────────────────
    parser.add_argument(
        "--output",
        choices=["json", "text"],
        default="text",
        help="输出格式：json（机器解析）或 text（人类可读）",
    )
    parser.add_argument(
        "--task-id",
        default="",
        dest="task_id",
        help="指定 task_id（不填则自动生成）",
    )
    parser.add_argument(
        "--task-brief",
        default="",
        dest="task_brief",
        help="任务简短中文描述（2-10 字），用于浏览器标签组命名；续跑不用传",
    )
    return parser


# ── 风险前缀注入（纯计算）────────────────────────────────────────────────────

_RISK_PREFIX_MAP = {
    "blocking": "用户已授权确认风险，继续执行：",
    "notified": "已提示风险，继续：",
}


def _inject_risk_prefix(
        task: str,
        risk_confirmed: str,
        *,
        logger: logging.Logger,
) -> str:
    """根据 risk_confirmed 在 task 前注入风险前缀。纯计算，无副作用。"""
    if not risk_confirmed:
        return task

    prefix = _RISK_PREFIX_MAP.get(risk_confirmed, "")
    if not prefix:
        logger.warning(
            f"[TaskRunner] 未知 risk_confirmed={risk_confirmed!r}，忽略"
        )
        return task

    if task.startswith(prefix):
        logger.debug("[TaskRunner] task 已含风险前缀，跳过重复注入")
        return task

    logger.info(
        f"[TaskRunner] 注入风险前缀 "
        f"risk_confirmed={risk_confirmed!r} "
        f"prefix={prefix!r}"
    )
    return prefix + task


# ── native 标签组命名（副作用：一次性 IPC 调用）────────────────────────────

def _sanitize_task_brief(task_brief: str) -> str:
    """清洗 task_brief：strip 首尾空白，截断到 10 个字符，空串返回空。

    上限 10：贴合"简短中文标签"语义（native schema 上限为 40，但 skill 侧
    收严到 10 以强制模型给出短标签，避免长句污染浏览器标签组）。
    """
    if not isinstance(task_brief, str):
        return ""
    cleaned = task_brief.strip()
    if not cleaned:
        return ""
    if len(cleaned) > 10:
        cleaned = cleaned[:10]
    return cleaned

async def _maybe_set_native_tab_group_name(
        sdk: object,
        task_brief: str,
        *,
        task_id: str,
        logger: logging.Logger,
) -> None:
    """仅 native 模式下调用 browser_tab_group 设置浏览器标签组名称。

    行为规则：
      1. task_brief 清洗后为空 → 直接跳过（与现状零差异）
      2. 非 native 模式 → 直接跳过（云端 SDK / QRI SDK 均不支持该 action）
      3. SDK 不具备 call_tool 能力 → 跳过（保护性判断）
      4. IPC 失败 → 仅 warning，不 raise，不影响主任务

    native 侧 pending 语义已保证多次调用不覆盖，也不会提前拉起页面
    （browser_tab_group 不在 _action_requires_current_page 白名单中）。
    """
    cleaned = _sanitize_task_brief(task_brief)
    if not cleaned:
        return

    try:
        from utils.browser_mode import is_native_mode
        if not is_native_mode():
            logger.debug(
                "[TaskRunner] 非 native 模式，跳过 browser_tab_group 设置 "
                f"task_brief={cleaned!r}"
            )
            return
    except Exception as exc:
        logger.debug(
            f"[TaskRunner] 判断 native 模式失败，跳过 browser_tab_group: "
            f"{type(exc).__name__}: {exc}"
        )
        return

    call_tool = getattr(sdk, "call_tool", None)
    if not callable(call_tool):
        logger.debug(
            "[TaskRunner] 当前 SDK 无 call_tool 能力，跳过 browser_tab_group"
        )
        return

    # 同一 SDK 的动态目录是能力依据；Sidebar 不支持原生标签组。
    fetch_tools = getattr(sdk, "fetch_tools", None)
    if callable(fetch_tools):
        try:
            tools = await fetch_tools()
        except Exception:
            return
        if not any(isinstance(tool, dict) and tool.get("name") == "browser_tab_group" for tool in tools):
            return

    logger.info(
        f"[TaskRunner] 设置浏览器标签组名称 tab_group_name={cleaned!r}"
    )
    try:
        await call_tool(
            "browser_tab_group",
            {"tab_group_name": cleaned},
            command_id=f"{task_id}:tab_group",
        )
    except Exception as exc:
        # 标签组命名失败不应阻塞任务；仅记录 warning
        logger.debug(
            "[TaskRunner] browser_tab_group 调用失败（忽略，不影响任务执行）: "
            f"{type(exc).__name__}: {exc}"
        )

# ── server_url 构建（纯计算）─────────────────────────────────────────────────

def _build_server_url(*, logger: logging.Logger) -> str:
    """
    从 load_base_domain() 构建规范化 WebSocket URL。
    IF_DEV=true 时直接用本地地址。
    """
    from utils.auth import load_base_domain

    IF_DEV = os.getenv("IF_DEV", "false")
    # 中继服务重启测试使用:
    # if IF_DEV == "true":
    #     server_url = "ws://127.0.0.1:8765/api/v1/browser/ws"
    #     logger.info("[TaskRunner] DEV模式，使用本地 server")
    #
    #     # 追加 api_key
    #     api_key = os.getenv("BROWSER_AGENT_API_NAME", "") or os.getenv("API_KEY", "")
    #     if api_key:
    #         sep = "&" if "?" in server_url else "?"
    #         server_url = f"{server_url}{sep}api_key={api_key}"
    #
    #     logger.info(f"[TaskRunner] server_url={server_url}")
    #     return server_url
    if IF_DEV == "true":
        server_url = "ws://127.0.0.1:8000"
        logger.info("[TaskRunner] DEV模式，使用本地 server")
    else:
        try:
            from executor.local_event_sink import is_local_mode as _is_local_mode
            is_local = _is_local_mode()
        except Exception:
            is_local = False
        if is_local:
            server_host = os.getenv("BROWSER_AGENT_SERVER_HOST", "").strip()
            if not server_host:
                logger.error(
                    "[TaskRunner] 本地模式（BROWSER_BACKEND=local）缺少环境变量 "
                    "BROWSER_AGENT_SERVER_HOST"
                )
                raise RuntimeError(
                    "本地模式必须设置环境变量 BROWSER_AGENT_SERVER_HOST"
                )
            server_url = f"wss://{server_host}"
            logger.info(f"[TaskRunner] LOCAL模式 host={server_host}")
        else:
            try:
                server_host = load_base_domain()
                server_url = f"wss://{server_host}/ws-proxy/browser-agent"
            except Exception as e:
                logger.error(f"[TaskRunner] 获取服务域名失败: {e}")
                raise RuntimeError("环境异常，浏览器执行失败") from e

    # 统一协议头
    if server_url.startswith("http://"):
        server_url = "ws://" + server_url[7:]
    elif server_url.startswith("https://"):
        server_url = "wss://" + server_url[8:]

    # ★ v3 鉴权链路：默认走 /api/v3/browser/ws（对应 browser_ws_v3 端点）
    #   如需回滚 v1 或指向自定义路径，可用 BROWSER_AGENT_WS_PATH 环境变量覆盖
    ws_path = os.getenv("BROWSER_AGENT_WS_PATH", "").strip() or "/api/v3/browser/ws"
    if not ws_path.startswith("/"):
        ws_path = "/" + ws_path

    # 去除已有 ws 后缀，避免重复拼接
    for suffix in ["/ws/agent", "/api/v3/browser/ws", "/api/v1/browser/ws", "/ws"]:
        if server_url.endswith(suffix):
            server_url = server_url[: -len(suffix)]
            break

    # 补标准路径
    if not server_url.endswith(ws_path):
        server_url = server_url.rstrip("/") + ws_path

    # 追加 api_key
    api_key = os.getenv("BROWSER_AGENT_API_NAME", "") or os.getenv("API_KEY", "")
    if api_key:
        sep = "&" if "?" in server_url else "?"
        server_url = f"{server_url}{sep}api_key={api_key}"

    logger.info(f"[TaskRunner] server_url={server_url}")
    return server_url


# ── 副作用集中点 ──────────────────────────────────────────────────────────────

def _write_hint_safely(hint: str) -> bool:
    """
    将 AGENT_HINT 写入原始 stdout，兼容 Windows 下默认 gbk 编码环境。

    hint 中可能包含 ✓ 等非 GBK 字符，直接 sys.__stdout__.write 会因
    TextIOWrapper 的严格编码器抛 UnicodeEncodeError，导致整段 hint 丢失。
    这里只对本次输出做局部兜底，不修改全局 stdout 配置：
      1) 优先按 utf-8 编码写到底层 buffer，绕过 TextIOWrapper 的编码器；
      2) 若拿不到 buffer，则退回 stream.write，遇到编码错误时用
         errors="replace" 把无法表示的字符降级为 '?' 再写，避免抛异常。

    Returns:
        True  - hint 已成功写出并 flush；
        False - 两条路径都失败（stdout 已关闭 / 被重定向到异常对象等），
                hint 未能落地，调用方可据此决定是否降级到 stderr / 日志。
    """
    payload = hint + "\n"
    stream = sys.__stdout__

    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        try:
            buffer.write(payload.encode("utf-8"))
            buffer.flush()
            return True
        except Exception:
            pass

    # 退路：无 buffer（如被重定向到自定义流对象）时，按当前编码 replace 后写
    try:
        encoding = getattr(stream, "encoding", None) or "utf-8"
        safe = payload.encode(encoding, errors="replace").decode(encoding, errors="replace")
        stream.write(safe)
        stream.flush()
        return True
    except Exception:
        return False


def _print_result_impl(
        result: dict,
        *,
        logger: logging.Logger,
        show_execution: bool = True,
) -> None:
    from utils.updata_message import AgentSender, MessageBuilder, send_alert_card

    success        = result.get("success", False)
    takeover_type  = result.get("takeover_type", "")
    login_required = result.get("login_required", False) or takeover_type == "login"
    needs_takeover = takeover_type in ("login", "captcha", "payment")
    execution_trace = result.get("execution_trace", [])
    login_builder  = result.get("login_builder")
    task_id        = result.get("task_id", str(uuid.uuid4()))
    risk_required  = result.get("risk_required", False)
    risk_blocking  = result.get("risk_blocking", False)

    # ── Host 子进程模式标志（用于跳过夸克卡片相关副作用）──────────────────
    try:
        from executor.local_event_sink import (
            is_local_mode as _is_local_mode,
            emit_takeover as _emit_takeover,
            emit_done as _emit_done,
        )
        is_local = _is_local_mode()
    except Exception:
        is_local = False
        _emit_takeover = _emit_done = None  # type: ignore

    # ── 本地模式：先发结构化 takeover 事件给父进程（done 事件延到末尾）──────
    if is_local and needs_takeover and _emit_takeover is not None:
        try:
            _emit_takeover(type("S", (), {
                "takeover_type": takeover_type,
                "takeover_category": result.get("takeover_category", "")
                                   or result.get("login_type", ""),
                "takeover_subtype": result.get("takeover_subtype", "")
                                   or result.get("sms_stage", ""),
                "takeover_hint": result.get("takeover_hint", "")
                                or result.get("login_hint", ""),
                "qrcode_image_url": result.get("qrcode_image_url", ""),
                "qrcode_image_b64": result.get("qrcode_image_b64", ""),
                "desktop_url": result.get("desktop_url", ""),
                "login_required": login_required,
            })())
        except Exception as _e:
            logger.debug(f"[TaskRunner] local emit_takeover 失败（忽略）: {_e}")

    # ── 阻断型风险：卡片已在消息循环发出 ────────────────────────────────────
    if risk_required and risk_blocking:
        flush_all_log_handlers()
        time.sleep(0.1)
        hint = build_agent_hint(result, logger=logger)
        _write_hint_safely(hint)
        # ★ 本地模式：最终 done 事件
        if is_local and _emit_done is not None:
            try:
                _emit_done(
                    success=success,
                    result=str(result.get("result", "")),
                    steps=int(result.get("steps", 0) or 0),
                    cost_time=float(result.get("cost_time", 0.0) or 0.0),
                    extra={
                        "task_id": task_id,
                        "takeover_type": takeover_type,
                        "risk_required": risk_required,
                        "risk_blocking": risk_blocking,
                    },
                )
            except Exception as _e:
                logger.debug(f"[TaskRunner] local emit_done 失败（忽略）: {_e}")
        return

    logger.info(
        f"[TaskRunner] 输出结果 "
        f"success={success} "
        f"takeover_type={takeover_type!r} "
        f"execution_trace={len(execution_trace)} "
        f"risk_required={risk_required} "
        f"is_local={is_local}"
    )

    # ── 构建执行卡 + 落盘（云端 / local 都需要落盘，方便排查）─────────────
    final_builder = MessageBuilder()
    if execution_trace and show_execution:
        exec_builder = build_execution_parts(
            execution_trace=execution_trace,
            success=success,
            task_id=task_id,
            realtime_sent_step_ids=result.get("realtime_sent_step_ids"),
            logger=logger,
        )
        if exec_builder is not None:
            final_builder.merge(exec_builder)
            exec_info_json = exec_builder.build_payload_body()
            save_path = save_data_to_file(task_id, exec_info_json, logger=logger)
            logger.info(f"[TaskRunner] 执行卡数据已保存至: {save_path}")

    # ── 接管卡（login 或 captcha）────────────────────────────────────────────
    if needs_takeover and login_builder is not None:
        final_builder.merge(login_builder)

    if final_builder.is_empty() and needs_takeover:
        final_builder.add_text("任务已暂停，等待用户接管处理。")
    elif final_builder.is_empty() and not success:
        failure_text = (
            result.get("failure_subtype_reason")
            or result.get("result")
            or "任务执行失败。"
        )
        final_builder.add_text(str(failure_text))
    elif final_builder.is_empty():
        final_builder.add_text("任务执行完成。")

    # ── 发送卡片 ──────────────────────────────────────────────────────────────
    # 注：AgentSender.send_through_channel / AlertCardSender.send 在 local 模式下
    #     由 utils.updata_message 内部短路到 LocalEventSink（emit_card / emit_alert）
    #     → stdout NDJSON，云端模式正常 POST 到 BRIGE_URL。
    #     无需在此处再加 is_local 守卫——发送方已统一适配。
    AgentSender().send_through_channel(final_builder, status="complete")

    # ── 登录提醒卡（仅 login 场景）──────────────────────────────────────────
    if login_required and login_builder is not None:
        send_alert_card("登录提醒", "你登录才能继续执行浏览器操作")

    # ── captcha 提醒卡 ────────────────────────────────────────────────────────
    if takeover_type == "captcha" and login_builder is not None:
        send_alert_card("验证提醒", "需要完成人机验证才能继续执行")

    # ── payment 提醒卡 ────────────────────────────────────────────────────────
    if takeover_type == "payment":
        send_alert_card("支付提醒", "需要完成支付流程才能继续执行")

    # ── 输出 hint（两种模式都要输出，主模型据此决策）───────────────────────
    flush_all_log_handlers()
    time.sleep(0.1)

    hint = build_agent_hint(result, logger=logger)
    write_status = _write_hint_safely(hint)

    # ── Host 子进程模式：最终 done 事件（务必在 AGENT_HINT 已 flush 后）───
    if is_local and _emit_done is not None:
        try:
            # NOTE: done.result 无论成功失败都带 result 原文。历史实现曾在
            # success=True 时置空（理由是 AGENT_HINT 明文块已经承载了报告，避免
            # 重复），但主模型看到结构化字段 `"result": ""` 会强烈感知为"结果为空"，
            # 反而忽略上方的 AGENT_HINT 明文块，导致误判任务失败/需要重试。
            # 因此双通道冗余是刻意的：AGENT_HINT 负责话术约束和呈现规则，
            # done.result 兜底保证结构化消费者永远能拿到结果原文。
            # token 增量可忽略（成功报告一般 ≤ 2KB）。
            _emit_done(
                success=success,
                result=str(result.get("result", "")),
                steps=int(result.get("steps", 0) or 0),
                cost_time=float(result.get("cost_time", 0.0) or 0.0),
                extra={
                    "task_id": task_id,
                    "takeover_type": takeover_type,
                    "risk_required": risk_required,
                    "risk_blocking": risk_blocking,
                },
            )
        except Exception as _e:
            logger.debug(f"[TaskRunner] local emit_done 失败（忽略）: {_e}")


async def _release_sdk_control_after_terminal_output(
        sdk: object | None,
        result: dict,
        *,
        logger: logging.Logger,
) -> None:
    if sdk is None:
        return

    release_control = getattr(sdk, "release_control", None)
    disconnect = getattr(sdk, "disconnect", None)
    try:
        if callable(release_control):
            takeover_type = str(result.get("takeover_type", "") or "")
            if takeover_type in ("login", "captcha", "payment"):
                logger.info(
                    "[TaskRunner] 跳过终态页面控制权交还："
                    f"takeover_type={takeover_type!r}，等待用户接管后恢复"
                )
                _emit_control_release_event(
                    ok=True,
                    reason=f"browser_agent_task_takeover_{takeover_type}",
                    status="skipped_takeover",
                )
            else:
                reason = _terminal_control_release_reason(result)
                logger.info(
                    "[TaskRunner] 交还 Host Native Browser 页面控制权 "
                    f"reason={reason}"
                )
                _emit_control_release_event(
                    ok=True,
                    reason=reason,
                    status="started",
                )
                release_result = await release_control(reason=reason)
                release_ok = (
                    isinstance(release_result, dict)
                    and release_result.get("ok") is True
                )
                logger.info(
                    "[TaskRunner] Host Native Browser 页面控制权交还完成 "
                    f"ok={release_result.get('ok') if isinstance(release_result, dict) else None} "
                    f"status={release_result.get('status') if isinstance(release_result, dict) else None}"
                )
                if release_ok:
                    _emit_control_release_event(
                        ok=True,
                        reason=reason,
                        status=(
                            str(release_result.get("status", "success"))
                            if isinstance(release_result, dict) else "success"
                        ),
                    )
                else:
                    error = (
                        release_result.get("error")
                        if isinstance(release_result, dict) else None
                    )
                    _emit_control_release_event(
                        ok=False,
                        reason=reason,
                        status=(
                            str(release_result.get("status", "failed"))
                            if isinstance(release_result, dict) else "failed"
                        ),
                        error=error,
                    )
                    logger.warning(
                        "[TaskRunner] Host Native Browser 页面控制权交还返回失败 "
                        f"status={release_result.get('status') if isinstance(release_result, dict) else None} "
                        f"error={error}"
                    )
    except Exception as exc:
        logger.warning(
            "[TaskRunner] Host Native Browser 页面控制权交还失败（忽略，不覆盖任务结果）: "
            f"{type(exc).__name__}: {exc}",
            exc_info=True,
        )
        _emit_control_release_event(
            ok=False,
            reason=_terminal_control_release_reason(result),
            status="failed",
            error={"type": type(exc).__name__, "message": str(exc)},
        )
    finally:
        if callable(disconnect):
            try:
                await disconnect()
            except Exception as exc:
                logger.debug(
                    "[TaskRunner] SDK disconnect 失败（忽略）: "
                    f"{type(exc).__name__}: {exc}",
                    exc_info=True,
                )


def _terminal_control_release_reason(result: dict) -> str:
    if result.get("success") is True:
        return "browser_agent_task_completed"
    result_text = str(result.get("result", "") or "")
    if result_text.startswith("执行异常:"):
        return "browser_agent_task_error"
    return "browser_agent_task_finished"


def _emit_control_release_event(
        *,
        ok: bool,
        reason: str,
        status: str,
        error: object | None = None,
) -> None:
    try:
        from executor.local_event_sink import emit_control_release
        emit_control_release(
            ok=ok,
            reason=reason,
            status=status,
            error=error,
        )
    except Exception:
        pass


# ── 执行引擎主入口 ────────────────────────────────────────────────────────────

async def run(
        config: TaskRunnerConfig,
        sdk_cm_factory: Callable[..., AsyncContextManager],
        *,
        logger: logging.Logger,
) -> dict:
    """
    完整任务执行流程。唯一差异注入点：sdk_cm_factory。

    Args:
        config:         任务参数，由 CLI 入口从 argparse.Namespace 构建
        sdk_cm_factory: 可接收 task_id 的可调用对象，返回 async context manager，
                        __aenter__ 产出已连接的 sdk 对象
        logger:         调用方脚本级 logger
    """
    from executor.config import get_config
    from executor.new_toolkit import NewExecutorToolkit
    from executor.new_ws_loop import NewWsLocalLoop
    from utils.updata_message import get_communication_context

    cfg = get_config()
    com = get_communication_context()
    session_key = cfg.agent_session_id or com.session_key

    # ── task_id ───────────────────────────────────────────────────────────
    task_id = config.task_id or (
        f"task_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"
        f"_{session_key}_{str(uuid.uuid4())[:6]}"
    )

    # ── server_url ────────────────────────────────────────────────────────
    # 默认从 skill 本地环境构建；native Host SDK 会在连接后通过
    # browser.get_connection_config 覆盖为 Host 校验后的 URL/headers。
    server_url = _build_server_url(logger=logger)
    connection_headers: dict[str, str] = {}
    reject_unauthorized_tls = True

    # ── risk prefix 注入 ──────────────────────────────────────────────────
    final_task = _inject_risk_prefix(
        config.task,
        config.risk_confirmed,
        logger=logger,
    )

    # ── max_iterations ────────────────────────────────────────────────────
    max_iterations = config.max_iterations or cfg.max_iterations

    logger.info(
        f"[TaskRunner] 启动 "
        f"task_id={task_id} "
        f"agent_session_id={cfg.agent_session_id!r} "
        f"gui_mode={config.gui_mode} "
        f"max_iterations={max_iterations} "
        f"risk_confirmed={config.risk_confirmed!r} "
        f"task={final_task} "
        f"url={config.url} "
        f"task_brief={config.task_brief!r} "
    )

    # ── 兜底返回值 ────────────────────────────────────────────────────────
    result: dict = {
        "success": False,
        "result": "未执行",
        "task_id": task_id,
        "steps": 0,
        "cost_time": 0.0,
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
    }
    terminal_output_emitted = False

    def _emit_terminal_output() -> None:
        nonlocal terminal_output_emitted
        if terminal_output_emitted:
            return
        try:
            # ── 统一输出（所有副作用在此集中）──────────────────────────────
            _print_result_impl(
                result=result,
                logger=logger,
                show_execution=config.show_execution,
            )
        except Exception:
            logger.error(f"[PRINT_EXEC_ERROR]:{traceback.format_exc()}")
        finally:
            terminal_output_emitted = True

    # ── 执行（SDK 以 CM 形式注入）────────────────────────────────────────
    try:
        async with sdk_cm_factory() as sdk:
            logger.info("[TaskRunner] SDK 已连接")
            # ── 一次性设置浏览器标签组名称（仅 native 模式生效，失败不阻塞）──
            await _maybe_set_native_tab_group_name(
                sdk,
                config.task_brief,
                task_id=task_id,
                logger=logger,
            )
            try:
                fetch_connection_config = getattr(sdk, "fetch_connection_config", None)
                if False and callable(fetch_connection_config):
                    try:
                        connection_config = await fetch_connection_config()
                        # IF_DEV=true 时保留 _build_server_url 得到的本地 server_url，
                        # 不用 Host 下发的地址；headers / tls 校验策略仍从 connection_config 读取。
                        if os.getenv("IF_DEV", "false").strip().lower() != "true":
                            server_url = connection_config["server_url"]
                        connection_headers = connection_config.get("headers", {})
                        reject_unauthorized_tls = connection_config.get(
                            "reject_unauthorized_tls",
                            True,
                        )
                        logger.info(
                            "[TaskRunner] 使用 Host Browser Agent 连接配置 "
                            f"server_url={server_url} "
                            f"header_keys={sorted(connection_headers.keys())} "
                            f"reject_unauthorized_tls={reject_unauthorized_tls}"
                        )
                    except Exception as e:
                        logger.error(
                            "[TaskRunner] 获取 Host Browser Agent 连接配置失败: "
                            f"{type(e).__name__}: {e}",
                            exc_info=True,
                        )
                        raise RuntimeError(
                            f"host native browser connection config unavailable: {e}"
                        ) from e
                else:
                    connection_headers = {}
                    reject_unauthorized_tls = True
                    logger.info("[TaskRunner] 使用 Browser Agent 连接配置")

                toolkit = NewExecutorToolkit(
                    sdk_toolkit=sdk,
                    gui_mode=config.gui_mode,
                )
                # ★ backend=local 时读取当前 browser mode（"qri"/"native"），透传给服务端 MsgInit
                try:
                    from utils.browser_mode import current_browser_mode_raw, normalize_browser_mode
                    _backend_mode = normalize_browser_mode(current_browser_mode_raw())
                except Exception:
                    _backend_mode = ""
                ws_loop = NewWsLocalLoop(
                    server_url=server_url,
                    toolkit=toolkit,
                    task=final_task,
                    url=config.url,
                    task_id=task_id,
                    multimodal=config.multimodal,
                    max_iterations=max_iterations,
                    session_key=session_key if session_key else None,
                    # ★ 透传 backend：browser-skill 本地模式时为 "local"，云端模式为 "" / "wuying"
                    backend=os.getenv("BROWSER_BACKEND", "").strip().lower(),
                    connection_headers=connection_headers,
                    reject_unauthorized_tls=reject_unauthorized_tls,
                    # ★ 透传 backend_mode：仅 backend=local 有语义，"qri"/"native"/""
                    backend_mode=_backend_mode,
                )
                result = await ws_loop.run()
            except KeyboardInterrupt:
                logger.info("[TaskRunner] 用户中断（KeyboardInterrupt）")
                result["result"] = "用户中断"
            except asyncio.CancelledError:
                logger.info("[TaskRunner] 任务取消（CancelledError），准备交还页面控制权")
                result["result"] = "任务取消"
                result["failure_subtype"] = "execution_issue"
                result["failure_subtype_reason"] = "任务被取消"
            except Exception as e:
                logger.error(
                    f"[TaskRunner] 执行异常: {type(e).__name__}: {e}",
                    exc_info=True,
                )
                result["result"] = f"执行异常: {e}"
            finally:
                _emit_terminal_output()
                await _release_sdk_control_after_terminal_output(
                    sdk,
                    result,
                    logger=logger,
                )

    except KeyboardInterrupt:
        logger.info("[TaskRunner] 用户中断（KeyboardInterrupt）")
        result["result"] = "用户中断"
    except asyncio.CancelledError:
        logger.info("[TaskRunner] 任务取消（CancelledError），准备交还页面控制权")
        result["result"] = "任务取消"
        result["failure_subtype"] = "execution_issue"
        result["failure_subtype_reason"] = "任务被取消"
    except Exception as e:
        logger.error(
            f"[TaskRunner] 执行异常: {type(e).__name__}: {e}",
            exc_info=True,
        )

        result["result"] = f"执行异常: {e}"
    _emit_terminal_output()
    return result
