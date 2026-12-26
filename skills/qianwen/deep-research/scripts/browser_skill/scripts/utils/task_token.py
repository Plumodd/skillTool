#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
task_token — 通过 MCP get_token 接口签发一次性 JWT Task Token。

用于 browser-agent v3 鉴权链路：
  1. 客户端用 task_id 调用 `browser-agent-v3鉴权` MCP Server 的 get_token 工具。
  2. 服务端返回与 task_id 绑定的一次性 JWT Token（TTL 7200s）。
  3. 客户端建立 WebSocket 时携带 `Authorization: Bearer <token>`。
  4. 服务端校验签名 + exp + 与 init/resume 首包的 task_id 一致后放行。

调用方式：
    from utils.task_token import fetch_task_token
    token = await fetch_task_token(task_id)

依赖：
    脚本由 cowork-agent host（BashTool / ProcessTool）拉起时，会通过
    PYTHONPATH 注入 qwen_agent_skill_sdk，并配好 IPC endpoint。
    SKILL.md frontmatter 的 allowed-tools 必须包含
    `mcp__6sjqb-khteepgofblxhzfq__get_token`，否则 host 会拒发。
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from utils.logging_setup import get_logger

logger = get_logger(__name__)

# ── 常量 ─────────────────────────────────────────────────────────────────────

# browser-agent-v3鉴权 MCP Server ID（预发网关）
_MCP_SERVER_ID = os.getenv(
    "BROWSER_AGENT_TOKEN_MCP_ID",
    "6sjqb-khteepgofblxhzfq",
).strip()

_MCP_TOOL_NAME = f"mcp__{_MCP_SERVER_ID}__get_token"


# ── 内部工具 ─────────────────────────────────────────────────────────────────

def _mask_token(token: str) -> str:
    """脱敏日志用：只保留前 12 位和长度信息。"""
    if not token:
        return "<empty>"
    if len(token) <= 12:
        return f"{token[:4]}***"
    return f"{token[:12]}...(len={len(token)})"


def _redact_sensitive(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if any(token in key_lower for token in (
                "authorization",
                "token",
                "cookie",
                "sign",
                "kps",
                "vcode",
            )):
                redacted[str(key)] = "<redacted>"
            else:
                redacted[str(key)] = _redact_sensitive(item)
        return redacted
    if isinstance(value, list):
        return [_redact_sensitive(item) for item in value]
    if isinstance(value, str):
        text = re.sub(
            r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,'\"}]+",
            r"\1<redacted>",
            value,
        )
        return re.sub(
            r"(?i)(token\s*[\"']?\s*[:=]\s*[\"']?)[^,'\"}\s]+",
            r"\1<redacted>",
            text,
        )
    return value


def _parse_get_token_response(raw: Any) -> str:
    """解析 get_token 的嵌套响应，取出 token 字符串。

    响应结构（外层已由 SDK 剥掉 jsonrpc envelope）：
        - 若外层含 content: [{type:"text", text:"<json>"}]，进第一层
        - <json> = {"code":200,"msg":"success","result":"<内层 json>"}
        - 内层再 parse：{"token":"<TASK_TOKEN>","task_id":...,"expires_at":...,"ttl":...}

    实际不同网关 wrap 层数不同，这里做宽松解析：
        - str → json.loads 尝试
        - dict + content 数组 → 取 content[0].text
        - dict + code/result → 走业务外层
        - dict + token → 直接返回
    """
    node: Any = raw

    # 至多解 5 层，防止意外死循环
    for _ in range(5):
        if isinstance(node, str):
            stripped = node.strip()
            if not stripped:
                raise RuntimeError("get_token 返回空字符串")
            try:
                node = json.loads(stripped)
                continue
            except json.JSONDecodeError as e:
                raise RuntimeError(f"get_token 返回内容非 JSON: {stripped[:200]}") from e

        if not isinstance(node, dict):
            raise RuntimeError(f"get_token 返回结构无法识别: {type(node).__name__}")

        # 直接命中 token
        token = node.get("token")
        if isinstance(token, str) and token:
            return token

        # MCP tool 标准返回：content: [{type:"text", text: "<...>"}]
        content = node.get("content")
        if isinstance(content, list) and content:
            first = content[0]
            if isinstance(first, dict) and isinstance(first.get("text"), str):
                node = first["text"]
                continue

        # 业务外层：{"code":200,"msg":"success","result":<...>}
        if "code" in node:
            code = node.get("code")
            if code != 200:
                msg = node.get("msg", "unknown")
                raise RuntimeError(f"get_token 业务失败 code={code} msg={msg}")
            if "result" in node:
                node = node["result"]
                continue

        # 单层 wrap：{"data":<...>} 或 {"result":<...>}
        for wrap_key in ("data", "result"):
            sub = node.get(wrap_key)
            if sub is not None:
                node = sub
                break
        else:
            # 找不到已知字段
            raise RuntimeError(
                f"get_token 返回中未找到 token 字段: keys={list(node.keys())}"
            )

    raise RuntimeError("get_token 响应嵌套层级过深，解析放弃")


# ── 对外 API ─────────────────────────────────────────────────────────────────

async def fetch_task_token(task_id: str) -> str:
    """通过 MCP get_token 接口签发与 task_id 绑定的一次性 JWT Task Token。

    Args:
        task_id: 任务 ID，必须与后续 WebSocket init/resume 首包中的 task_id 一致，
                 否则服务端会以 1008 关闭连接。

    Returns:
        JWT Task Token 字符串（不含 "Bearer " 前缀），直接拼到
        Authorization 头即可：`Authorization: Bearer <token>`。

    Raises:
        RuntimeError: MCP 调用失败、返回结构无法解析、业务 code != 200 等。
        TimeoutError: SDK 层 RPC 超时（默认 60s）。
    """
    if not task_id or not isinstance(task_id, str):
        raise ValueError(f"fetch_task_token: task_id 非法: {task_id!r}")

    # 延迟 import：SDK 依赖 host 注入的 QWEN_SKILL_ROOT / IPC endpoint，
    # 模块顶部 import 会在纯脚本测试时失败。真正调用时才 import。
    try:
        from qwen_agent_skill_sdk import ctx
    except Exception as e:
        raise RuntimeError(
            f"qwen_agent_skill_sdk 不可用（脚本可能未通过 cowork-agent host 拉起）: {e}"
        ) from e

    logger.info(
        f"[TaskToken] 请求签发 tool={_MCP_TOOL_NAME!r} task_id={task_id}"
    )

    # ctx.mcp.call_tool 是同步阻塞（内部走 socket RPC，60s 超时），
    # 放到线程池避免阻塞事件循环。
    try:
        raw = await asyncio.to_thread(
            ctx.mcp.call_tool,
            _MCP_TOOL_NAME,
            {"task_id": task_id},
        )
    except Exception as e:
        logger.error(
            f"[TaskToken] MCP 调用失败 tool={_MCP_TOOL_NAME!r} "
            f"task_id={task_id}: {type(e).__name__}: {e}"
        )
        raise

    try:
        token = _parse_get_token_response(raw)
    except Exception as e:
        snippet = str(_redact_sensitive(raw))[:500]
        logger.error(
            f"[TaskToken] 解析响应失败 task_id={task_id}: "
            f"{type(e).__name__}: {e} raw={snippet}"
        )
        raise

    logger.info(
        f"[TaskToken] 签发成功 task_id={task_id} token={_mask_token(token)}"
    )
    return token


__all__ = ["fetch_task_token"]
