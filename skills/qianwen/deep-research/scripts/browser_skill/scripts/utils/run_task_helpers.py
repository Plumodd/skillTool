# scripts/utils/run_task_helpers.py
"""
run_task 公共辅助函数。

设计原则：
  - 纯计算函数：接收数据，返回结果，无副作用
  - 接收可选 logger 参数，不使用模块级 logger 直接打印
  - 不依赖 sys.__stdout__、AgentSender、send_alert_card 等副作用对象
  - 所有发送 / 打印 / 输出逻辑保留在调用脚本中

公开 API：
  flush_all_log_handlers()
  save_data_to_file(task_id, data, *, logger)
  build_execution_parts(execution_trace, success, task_id,
                        realtime_sent_step_ids, *, logger)
  build_agent_hint(result, *, logger)
  build_server_url_from_env(*, logger)        # local_run_task 专用
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from utils.browser_mode import is_native_mode, is_qri_mode
from utils.paths import get_browser_send_data_dir

if TYPE_CHECKING:
    from utils.updata_message import MessageBuilder

_BROWSER_SEND_DATA_DIR = get_browser_send_data_dir()

# 模块级 fallback logger，仅在调用方未传入 logger 时使用
_default_logger = logging.getLogger(__name__)


# ── 日志工具 ──────────────────────────────────────────────────────────────────

def flush_all_log_handlers() -> None:
    """
    强制刷新所有 logger 的异步队列。
    确保日志在结果输出前完整写入。无副作用，无参数。
    """
    for _, lg in logging.Logger.manager.loggerDict.items():
        if isinstance(lg, logging.Logger):
            for handler in lg.handlers:
                try:
                    target = getattr(handler, "_target", None)
                    if target:
                        target.flush()
                    handler.flush()
                except Exception:
                    pass
    for handler in logging.getLogger().handlers:
        try:
            target = getattr(handler, "_target", None)
            if target:
                target.flush()
            handler.flush()
        except Exception:
            pass


# ── 文件持久化 ────────────────────────────────────────────────────────────────

def save_data_to_file(
    task_id: str,
    data: dict,
    *,
    logger: Optional[logging.Logger] = None,
) -> str:
    """
    将 data 保存到库内 output/deep-research/browser_send_data/{task_id}.json
    （目录可用环境变量 BROWSER_SEND_DATA_DIR 覆盖）。

    Args:
        task_id: 任务 ID，用于文件命名（自动转义路径分隔符）
        data:    要持久化的数据 dict
        logger:  调用方传入的 logger，不传则使用模块默认 logger

    Returns:
        保存成功时返回文件路径字符串；失败时返回空字符串。
    """
    log = logger or _default_logger
    try:
        _BROWSER_SEND_DATA_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = (
            task_id
            .replace("/", "_")
            .replace("\\", "_")
            .replace("..", "_")
        )
        file_path = _BROWSER_SEND_DATA_DIR / f"{safe_name}.json"
        file_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        log.debug(f"[save_data_to_file] saved → {file_path}")
        return str(file_path)
    except Exception as e:
        log.warning(f"[save_data_to_file] failed: {e}")
        return ""


# ── 执行卡构建（纯计算）──────────────────────────────────────────────────────

def build_execution_parts(
    execution_trace: list,
    success: bool,
    task_id: str,
    realtime_sent_step_ids: Optional[set] = None,
    *,
    logger: Optional[logging.Logger] = None,
) -> "Optional[MessageBuilder]":
    """
    将 execution_trace 构建为 MessageBuilder。

    纯计算：不发送、不打印、不写文件。
    调用方拿到 builder 后自行决定如何输出。

    Args:
        execution_trace:          步骤列表，元素为 dict 或含 to_dict() 的对象
        success:                  任务是否成功（传给 execution_card builder）
        task_id:                  任务 ID
        realtime_sent_step_ids:   已通过 step_trace 实时上报的 step_id 集合；
                                  为 None 时不做过滤
        logger:                   调用方传入的 logger

    Returns:
        构建好的 MessageBuilder；无有效步骤时返回 None。
    """
    log = logger or _default_logger

    from executor.execution_card import build_execution_card_builder

    # 统一转为 dict
    trace_dicts = [
        s.to_dict() if hasattr(s, "to_dict") else s
        for s in execution_trace
    ]

    if not trace_dicts:
        log.debug("[build_execution_parts] execution_trace 为空，跳过")
        return None

    # 过滤已实时上报的步骤
    if realtime_sent_step_ids is not None:
        remaining = [
            s for s in trace_dicts
            if s.get("step_id") not in realtime_sent_step_ids
        ]
        log.info(
            f"[build_execution_parts] "
            f"total={len(trace_dicts)} "
            f"already_sent={len(realtime_sent_step_ids)} "
            f"remaining={len(remaining)}"
        )
    else:
        remaining = trace_dicts
        log.info(
            f"[build_execution_parts] "
            f"total={len(trace_dicts)}（不过滤已上报步骤）"
        )

    if not remaining:
        log.debug("[build_execution_parts] 过滤后无剩余步骤，跳过")
        return None

    builder = build_execution_card_builder(
        trace=remaining,
        success=success,
        task_id=task_id,
    )

    if builder.is_empty():
        log.debug("[build_execution_parts] builder 为空（全部被截图过滤），跳过")
        return None

    return builder


# ── Agent 话术构建（纯计算）──────────────────────────────────────────────────

def _is_local_backend() -> bool:
    """兼容内部命名：是否为 Host 子进程浏览器后端。"""
    return is_qri_mode() or is_native_mode()


def _local_ask_user_question_block(scene: str, **kwargs: str) -> list:
    """
    生成 local 模式下的 AskUserQuestion 强制调用模板。

    设计：
      - 仅 Host 子进程后端时返回内容，否则返回空列表（云端走原有夸克卡片）
      - 显式给出 AskUserQuestion 的完整调用 JSON，主模型几乎只需复制
      - 每个 scene 一套预制的 question / header / options，覆盖常见接管场景

    Args:
        scene: 场景标识，支持 "login_qrcode" / "login_manual" / "login_sms" / "captcha" / "payment"
        kwargs: 可选填充（如 subtype_label 用于 captcha question 文本）

    Returns:
        要追加到 hint 行列表的字符串数组（含分隔符 + 模板）
    """
    if not _is_local_backend():
        return []

    if scene == "captcha":
        subtype_label = kwargs.get("subtype_label", "人机验证")
        question = f"已完成{subtype_label}吗？"
        header = "验证状态"
        options = [
            {"label": "已完成验证", "description": "我已通过人机验证，请继续任务"},
            {"label": "取消任务", "description": "无法完成验证，取消当前任务"},
        ]
    elif scene == "login_sms":
        question = "登录情况如何？"
        header = "登录状态"
        options = [
            {"label": "已登录成功", "description": "短信验证码登录已完成，继续任务"},
            # {"label": "需要发验证码", "description": "请帮我向手机号发送验证码"},
            {"label": "取消任务", "description": "暂不登录，取消当前任务"},
        ]
    elif scene in ("login_qrcode", "login_manual"):
        type_label = "扫码登录" if scene == "login_qrcode" else "手动登录"
        question = f"{type_label}是否完成？"
        header = "登录状态"
        options = [
            {"label": "已完成登录", "description": "已经登录成功，请继续任务"},
            # {"label": "改用短信", "description": "改用手机短信验证码方式登录"},
            {"label": "取消任务", "description": "暂不登录，取消当前任务"},
        ]
    elif scene == "risk_blocking":
        question = "检测到高风险操作，如何处理？"
        header = "风险确认"
        options = [
            {"label": "已确认风险，继续执行", "description": "我已了解风险，请继续完成任务"},
            {"label": "换种方式执行", "description": "换一种更安全的方式重新规划"},
            {"label": "取消任务", "description": "终止当前任务"},
        ]
    elif scene == "payment":
        question = "支付流程是否已完成？"
        header = "支付状态"
        options = [
            {"label": "已完成支付", "description": "支付流程已完成，请继续任务"},
            {"label": "取消任务", "description": "不继续支付，取消当前任务"},
        ]
    else:
        return []

    # 构建可被模型直接复制的 AskUserQuestion 调用 JSON
    template = {
        "questions": [
            {
                "question": question,
                "header": header,
                "options": options,
            }
        ]
    }
    template_json = json.dumps(template, ensure_ascii=False, indent=2)

    return [
        "",
        "################################################################",
        "★★★ 最高优先级指令（覆盖以上所有约束）★★★",
        "################################################################",
        "",
        "【本回合你的唯一动作 = 调用 AskUserQuestion 工具】",
        "",
        "  ✓ 必须：本回合调用 AskUserQuestion 工具，参数严格按下方 JSON 模板。",
        "  ✗ 禁止：本回合只输出纯文本回复而不调用 AskUserQuestion 工具。",
        "  ✗ 禁止：本回合调用 new_run_task.py 续跑命令（必须等用户在弹窗里点完按钮后的下一回合再续跑）。",
        "  ✗ 禁止：本回合调用任何其它工具替代 AskUserQuestion（如普通文本提问、bash 等）。",
        "",
        "【AskUserQuestion 调用参数（原样复制，不要改字段名/选项文案）】",
        "```json",
        template_json,
        "```",
        "",
        "【判断你是否做对了】",
        "  ✓ 正确：本回合 tool_calls 中出现 AskUserQuestion，且 questions[0].options 与上方模板完全一致。",
        "  ✗ 错误：本回合只回复了「请按提示完成登录...」之类的纯文本，没有调用 AskUserQuestion 工具 —— 这会导致用户看不到按钮，必须避免。",
        "",
        "【用户在弹窗中点击按钮后（下一回合再处理，本回合不要执行）】",
        '  - 点「已完成登录」/「已完成验证」/「已确认风险，继续执行」：调用上方续跑命令',
        '  - 点「取消任务」：向用户确认任务终止，不再续跑',
        '  - 点「换种方式执行」：不使用浏览器执行，重新规划',
        "################################################################",
    ]


def build_agent_hint(
    result: dict,
    *,
    logger: Optional[logging.Logger] = None,
) -> str:
    log = logger or _default_logger

    success        = result.get("success", False)
    takeover_type  = result.get("takeover_type", "")
    takeover_cat   = result.get("takeover_category", "")
    takeover_sub   = result.get("takeover_subtype", "")
    # 兼容旧字段
    login_required = result.get("login_required", False) or takeover_type == "login"
    login_type     = takeover_cat or result.get("login_type", "")
    sms_stage      = takeover_sub or result.get("sms_stage", "")
    result_text    = result.get("result", "")
    risk_required  = result.get("risk_required", False)
    risk_blocking  = result.get("risk_blocking", False)
    failure_subtype = result.get("failure_subtype", "")
    failure_subtype_reason = result.get("failure_subtype_reason", "")

    # 非阻塞 后续需要带上固定参数
    risk_notify_hint = "  ★ 后续在同一站点发起任何新任务时，必须携带 --risk-confirmed notified 参数。" if risk_required else ""

    lines = ["# AGENT_HINT"]

    # ── 阻断型风险（最优先）──────────────────────────────────────────────────
    if risk_required and risk_blocking:
        lines += [
            "================================================================",
            "【强制话术约束】检测到高风险操作，任务已中止",
            "================================================================",
            "",
            "你必须严格按照下方话术原文回复用户，不得增删改任何内容：",
            "",
            "--- 回复话术（原文复制）---",
            "已为您暂停执行，请确认后点击按钮继续。",
            "--- 话术结束 ---",
            "",
            "【等待用户回复后的强制操作规则】",
            "",
            "【场景一】用户点击「已确认风险，继续执行」",
            "  python scripts/new_run_task.py \\",
            '      --task "<原始任务描述>" \\',
            '      --url "<原始起始URL>" \\',
            '      --risk-confirmed blocking',
            "",
            "【场景二】用户点击「换种方式执行」",
            "  询问用户希望用什么新方式，根据回复重新规划，不携带 --risk-confirmed。",
            "================================================================",
        ]
        lines += _local_ask_user_question_block("risk_blocking")
        log.debug("[build_agent_hint] 生成阻断型风险话术")
        return "\n".join(lines)

    # ── 非阻断风险 ────────────────────────────────────────────────────────────
    # if risk_required and not risk_blocking:
    #     lines += [
    #         "================================================================",
    #         "【强制话术约束】已发送风险提示，任务已正常完成",
    #         "================================================================",
    #         "",
    #         "直接向用户呈现下方 result 内容。",
    #         "后续在同一站点发起任何新任务时，必须携带 --risk-confirmed notified 参数。",
    #         "",
    #         "【result】",
    #         "",
    #         result_text.strip(),
    #         "",
    #         "================================================================",
    #     ]
    #     log.debug("[build_agent_hint] 生成非阻断风险话术")
    #     return "\n".join(lines)

    # ── ★ captcha 人机验证接管 ───────────────────────────────────────────────
    if takeover_type == "captcha":
        subtype_label = {
            "slider":       "滑动验证",
            "image_select": "图片验证码",
            "recaptcha":    "reCAPTCHA 验证",
            "unknown":      "人机验证",
            "":             "人机验证",
        }.get(takeover_sub, "人机验证")

        lines += [
            "================================================================",
            f"【强制话术约束】任务执行中遇到{subtype_label}",
            "================================================================",
            "",
            "你必须严格按照下方话术原文回复用户，不得增删改任何内容：",
            "",
            "--- 回复话术（原文复制）---",
            f"任务执行过程中遇到{subtype_label}，已为您暂停。请完成验证后告知我继续。",
            "--- 话术结束 ---",
            "",
            "【禁止行为】",
            "✗ 禁止描述验证码操作步骤（卡片中已有）",
            "✗ 禁止询问用户需要什么帮助",
            "✗ 禁止在话术之外添加任何说明文字",
            "",
            "【等待用户回复后的下一步操作】",
            "",
            "用户告知「完成验证」后，执行：",
            "  python scripts/new_run_task.py \\",
            '      --task "已完成人工验证，继续：{原始任务描述}" \\',
            '      --url "<原始起始URL>"',
            "",
            "用户告知「跳过验证」后：",
            "  向用户说明任务因验证码阻断暂时无法继续，",
            "  询问是否稍后重试或换种方式。",
            "",
            risk_notify_hint,
            "  ★ 若本次调用携带了 --risk-confirmed 参数，续跑时必须原样保留。",
        ]
        # local 模式追加 AskUserQuestion 强制弹窗模板
        lines += _local_ask_user_question_block(
            "captcha", subtype_label=subtype_label,
        )
        lines.append("================================================================")
        log.debug(f"[build_agent_hint] 生成 captcha 话术 subtype={takeover_sub!r}")
        return "\n".join(lines)

    # ── login 接管 ────────────────────────────────────────────────────────────
    if login_required or takeover_type == "login":
        # sms 场景（force_manual_login 开启后不再触发，保留兆底）
        if login_type == "sms":
            reply_text = "请按提示完成登录，完成后告诉我。"
            next_step = (
                "用户告知已完成登录后，执行：\n"
                "  python scripts/new_run_task.py \\\n"
                '      --task "已完成登录，继续：{原始任务描述}" \\\n'
                '      --url "<原始起始URL>"'
            )
            lines += [
                "================================================================",
                "【强制话术约束】检测到登录中断（短信验证码登录）",
                "================================================================",
                "",
                "你必须严格按照下方话术原文回复用户，不得增删改任何内容：",
                "",
                "--- 回复话术（原文复制）---",
                reply_text,
                "--- 话术结束 ---",
                "",
                "【禁止行为】",
                "✗ 禁止解释登录步骤（卡片中已有）",
                "✗ 禁止询问用户需要什么帮助",
                "✗ 禁止引导用户提供账号密码",
                "",
                "【等待用户回复后的下一步操作】",
                "",
                next_step,
                "",
                risk_notify_hint,
                "  ★ 若本次调用携带了 --risk-confirmed 参数，续跑时必须原样保留。",
            ]
            # local 模式追加 AskUserQuestion 强制弹窗模板
            lines += _local_ask_user_question_block("login_sms")
            lines.append("================================================================")

        else:
            # qrcode / manual
            type_label = "扫码登录" if login_type == "qrcode" else "手动登录"
            lines += [
                "================================================================",
                f"【强制话术约束】检测到登录中断（{type_label}）",
                "================================================================",
                "",
                "你必须严格按照下方话术原文回复用户，不得增删改任何内容：",
                "",
                "--- 回复话术（原文复制）---",
                "请按提示完成登录，完成后告诉我。",
                "--- 话术结束 ---",
                "",
                "【禁止行为】",
                "✗ 禁止解释登录步骤（卡片中已有）",
                "✗ 禁止描述二维码扫描或接管链接方式",
                "✗ 禁止引导用户提供账号密码",
                "",
                "【等待用户回复后的下一步操作】",
                "",
                "用户告知已完成登录后，执行：",
                "  python scripts/new_run_task.py \\",
                '      --task "已完成登录，继续：{原始任务描述}" \\',
                '      --url "<原始起始URL>"',
                "",
                risk_notify_hint,
                "  ★ 若本次调用携带了 --risk-confirmed 参数，续跑时必须原样保留。",
            ]
            # local 模式追加 AskUserQuestion 强制弹窗模板
            scene = "login_qrcode" if login_type == "qrcode" else "login_manual"
            lines += _local_ask_user_question_block(scene)
            lines.append("================================================================")

        log.debug(f"[build_agent_hint] 生成登录中断话术 login_type={login_type!r}")
        return "\n".join(lines)

    # ── payment 支付接管 ─────────────────────────────────────────────────────
    if takeover_type == "payment":
        lines += [
            "================================================================",
            "【强制话术约束】任务执行中遇到支付流程",
            "================================================================",
            "",
            "你必须严格按照下方话术原文回复用户，不得增删改任何内容：",
            "",
            "--- 回复话术（原文复制）---",
            "任务执行过程中需要完成支付流程，已为您暂停。请在浏览器中处理完成后告知我继续。",
            "--- 话术结束 ---",
            "",
            "【禁止行为】",
            "✗ 禁止替用户确认或执行支付",
            "✗ 禁止询问用户提供支付密码、验证码或账号信息",
            "✗ 禁止在话术之外添加任何说明文字",
            "",
            "【等待用户回复后的下一步操作】",
            "",
            "用户告知「完成支付」后，执行：",
            "  python scripts/new_run_task.py \\",
            '      --task "已完成支付，继续：{原始任务描述}" \\',
            '      --url "<原始起始URL>"',
            "",
            "用户告知「取消任务」后：",
            "  向用户确认任务终止，不再续跑。",
            "",
            risk_notify_hint,
            "  ★ 若本次调用携带了 --risk-confirmed 参数，续跑时必须原样保留。",
        ]
        lines += _local_ask_user_question_block("payment")
        lines.append("================================================================")
        log.debug("[build_agent_hint] 生成 payment 话术")
        return "\n".join(lines)

    # ── 任务成功 ──────────────────────────────────────────────────────────────
    if success:
        lines += [
            "================================================================",
            "【强制话术约束】任务执行成功",
            "================================================================",
            "",
            "直接向用户呈现下方 result 内容，规则如下：",
            "✓ 保持 result 原文，不添加任何额外解释或总结",
            "✓ 链接使用 Markdown 格式：[文字](url)",
            "✗ 禁止在 result 前后添加套话",
            "✗ 禁止对 result 内容进行二次加工或改写",
            "",
            "【result】",
            "",
            result_text.strip(),
            "",
            risk_notify_hint,
            "================================================================",
        ]
        log.debug("[build_agent_hint] 生成成功话术")
        return "\n".join(lines)

    # ── 任务失败 ──────────────────────────────────────────────────────────────
    failure_reason = failure_subtype_reason or result_text or "任务执行失败，原因未知。"
    if failure_subtype == "task_unachievable":
        failure_title = "任务事实不可完成"
        failure_rule = "✓ 说明这是目标网站当前事实不可完成/目标不存在，不要建议原样重试"
        retry_rule = "✓ 可询问用户是否更换查询条件、目标网站或任务描述"
        reference = "  该任务当前无法完成：{简述网站上目标内容或操作不存在的证据}。您可以更换查询条件或调整任务描述后再试。"
    elif failure_subtype == "execution_issue":
        failure_title = "执行过程存在问题"
        failure_rule = "✓ 说明这是自动化执行过程中的问题，不要断言目标网站事实上不存在"
        retry_rule = "✓ 询问用户是否需要重试或调整任务描述"
        reference = "  任务执行过程中遇到问题：{简述原因}。是否需要重试，或者您可以调整任务描述后再试？"
    else:
        failure_title = "任务执行失败"
        failure_rule = "✓ 用简洁语言向用户说明下方失败原因"
        retry_rule = "✓ 询问用户是否需要重试或调整任务描述"
        reference = "  任务执行失败：{简述原因}。是否需要重试，或者您可以调整任务描述后再试？"

    lines += [
        "================================================================",
        f"【强制话术约束】{failure_title}",
        "================================================================",
        "",
        "你必须向用户说明失败原因，规则如下：",
        failure_rule,
        retry_rule,
        "✗ 禁止捏造未发生的操作结果",
        "✗ 禁止承诺下次一定成功",
        "",
        "【失败子类型】",
        "",
        failure_subtype or "unknown",
        "",
        "【失败原因】",
        "",
        failure_reason,
        "",
        "【参考话术】",
        reference,
        "",
        "================================================================",
    ]
    log.debug("[build_agent_hint] 生成失败话术")
    return "\n".join(lines)


def build_server_url_from_env(
        *,
        logger: Optional[logging.Logger] = None,
) -> str:
    """
    从环境变量 AGENT_SERVER_URL 构建规范化的 WebSocket URL。

    仅供 local_run_task 使用。
    new_run_task 有自己的域名加载逻辑，无需调用此函数。

    Args:
        logger: 调用方传入的 logger

    Returns:
        规范化后的 WebSocket URL 字符串
    """
    log = logger or _default_logger

    server_url = os.getenv("AGENT_SERVER_URL", "ws://127.0.0.1:8000")

    if server_url.startswith("http://"):
        server_url = "ws://" + server_url[7:]
    elif server_url.startswith("https://"):
        server_url = "wss://" + server_url[8:]

    for suffix in ["/ws/agent", "/ws"]:
        if server_url.endswith(suffix):
            server_url = server_url[: -len(suffix)]
            break

    if not server_url.endswith("/api/v1/browser/ws"):
        server_url = server_url.rstrip("/") + "/api/v1/browser/ws"

    api_key = os.getenv("BROWSER_AGENT_API_NAME", "")
    if api_key:
        sep = "&" if "?" in server_url else "?"
        server_url = f"{server_url}{sep}api_key={api_key}"

    log.debug(f"[build_server_url_from_env] → {server_url}")
    return server_url
