"""
page_content_retrieval — 批量页面内容抓取（远程 MCP 版）
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from typing import Any, Optional

from utils.logging_setup import set_log_file, get_logger
from utils.paths import get_run_task_log_file

set_log_file(str(get_run_task_log_file()))
logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# 常量
# ─────────────────────────────────────────────────────────────────────────────

# 远程 MCP tool 名称（服务端 ID 与 get_token 复用同一 MCP Server）
_MCP_SERVER_ID = os.getenv(
    "BROWSER_AGENT_PCR_MCP_ID",
    "6sjqb-khteepgofblxhzfq",
).strip()
_MCP_TOOL_NAME = f"mcp__{_MCP_SERVER_ID}__page_content_retrieval"

# 远程 MCP 单次 RPC 允许的最大等待时间（秒）。远端本身还有 request_timeout，这里给一个
# 兜底的外层超时，防止 SDK 层永久阻塞。
_MCP_CALL_TIMEOUT_SEC = 300.0


# ─────────────────────────────────────────────────────────────────────────────
# 远程响应解析
# ─────────────────────────────────────────────────────────────────────────────
def _unwrap_mcp_payload(raw: Any) -> tuple[Optional[dict], Optional[str]]:
    """
    解析远程 MCP tool 的返回，拿到最内层业务对象 `{task_id, results:[...]}`。

    实测 `qwen_agent_skill_sdk.ctx.mcp.call_tool` 已把 MCP envelope 与 JSON-RPC
    envelope 都剥掉，直接返回 tool 输出的 text（即外层业务 JSON 字符串）：
        raw = '{"code":200,"msg":"success","result":"{\\"task_id\\":...,\\"results\\":[...]}"}'
    这里主路径按此处理，并对以下情况做防御式兼容：
      * raw 已被解析成外层业务 dict `{code, msg, result}`
      * 极少数场景 SDK 未剥壳，raw 是 `{isError, content:[{text}]}`

    Returns:
        (business, None)  —— business 为最内层 dict（含 results 列表）
        (None, error_msg) —— 解析失败，不抛异常
    """
    # ── 主路径：SDK 直接给回 tool 输出字符串
    if isinstance(raw, str):
        try:
            outer = json.loads(raw)
        except json.JSONDecodeError as exc:
            return None, f"外层业务 JSON 解析失败: {exc}"
    elif isinstance(raw, dict):
        # 兼容 1：未剥壳的 MCP envelope
        if "content" in raw or "isError" in raw:
            if raw.get("isError") is True:
                return None, f"MCP 远端返回 isError=true: {str(raw.get('content'))[:200]}"
            content = raw.get("content")
            if not (isinstance(content, list) and content):
                return None, f"MCP 响应缺少 content: keys={list(raw.keys())}"
            first = content[0]
            if not (isinstance(first, dict) and isinstance(first.get("text"), str)):
                return None, "MCP 响应 content[0].text 缺失或非字符串"
            try:
                outer = json.loads(first["text"])
            except json.JSONDecodeError as exc:
                return None, f"外层业务 JSON 解析失败: {exc}"
        else:
            # 兼容 2：SDK 已把外层业务 JSON 解析为 dict
            outer = raw
    else:
        return None, f"MCP 响应类型异常: {type(raw).__name__}"

    if not isinstance(outer, dict):
        return None, f"外层业务 JSON 非 dict: {type(outer).__name__}"

    code = outer.get("code")
    if code != 200:
        return None, f"业务失败 code={code} msg={outer.get('msg', 'unknown')}"

    result_field = outer.get("result")
    if result_field is None:
        return None, "外层业务 JSON 缺少 result 字段"

    # 内层业务 JSON：可能是字符串，也可能已被解析成 dict
    if isinstance(result_field, str):
        try:
            business = json.loads(result_field)
        except json.JSONDecodeError as exc:
            return None, f"内层业务 JSON 解析失败: {exc}"
    elif isinstance(result_field, dict):
        business = result_field
    else:
        return None, f"result 字段类型异常: {type(result_field).__name__}"

    if not isinstance(business, dict):
        return None, f"内层业务对象非 dict: {type(business).__name__}"
    if not isinstance(business.get("results"), list):
        return None, f"业务对象缺少 results 列表: keys={list(business.keys())}"

    return business, None


def _results_to_key_info_map(business: dict) -> dict[str, str]:
    """把业务对象的 results 列表转为 {url: content} 映射。"""
    mapping: dict[str, str] = {}
    for item in business.get("results", []):
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        content = item.get("content")
        if not (isinstance(content, str) and content):
            # 单条 URL 抓取失败：走"获取失败"文案，不影响其他 URL
            error = item.get("error") or item.get("msg") or "未返回 content"
            content = f"获取失败: {error}"
        mapping[url] = content
    return mapping

# ─────────────────────────────────────────────────────────────────────────────
# 远程调用
# ─────────────────────────────────────────────────────────────────────────────

def _fail_all(urls: list[str], err: str) -> dict[str, str]:
    """把整批 URL 统一标记为获取失败。"""
    msg = f"获取失败: {err}"
    return {u: msg for u in urls}


async def call_page_content_retrieval_mcp(
    urls: list[str],
    *,
    task_id: str,
    batch_size: int = 10,
    max_browsers: int = 5,
    browser_timeout_ms: int = 20000,
) -> tuple[dict[str, str], Optional[str]]:
    """
    调用远程 MCP tool 抓取一批 URL 的页面内容。

    本函数不抛异常。返回值：
      * (mapping, None)      —— 至少有服务端业务响应；mapping 中单条 URL 若失败，
                                会以 "获取失败: <原因>" 形式落到对应 value。
      * ({}, batch_error)    —— 整批级别失败（SDK 不可用 / 调用超时 / 调用异常 /
                                响应解析失败），上层可直接把该字符串返回给用户。
    """
    if not urls:
        return {}, None

    # 延迟 import：SDK 只在被 cowork-agent host 拉起时才可用
    try:
        from qwen_agent_skill_sdk import ctx
    except Exception as exc:
        err = f"skill sdk 不可用: {exc}"
        logger.error(f"[PCR] {err}")
        return {}, err

    # 服务端协议要求 urls 是 JSON 字符串
    arguments: dict[str, Any] = {
        "urls": json.dumps(urls, ensure_ascii=False),
        "enable_summary": False,
        "task": "提取页面正文",
        "task_id": task_id,
        "batch_size": batch_size,
        "max_browsers": max_browsers,
        "browser_timeout": browser_timeout_ms,
    }

    logger.info(
        f"[PCR] 调用远程 MCP tool={_MCP_TOOL_NAME!r} "
        f"task_id={task_id} url_count={len(urls)} "
        f"batch_size={batch_size} max_browsers={max_browsers}"
    )
    t0 = time.perf_counter()

    try:
        raw = await asyncio.wait_for(
            asyncio.to_thread(ctx.mcp.call_tool, _MCP_TOOL_NAME, arguments),
            timeout=_MCP_CALL_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        err = f"MCP 调用超时 (>{_MCP_CALL_TIMEOUT_SEC}s)"
        logger.error(f"[PCR] {err} task_id={task_id}")
        return {}, err
    except Exception as exc:
        err = f"MCP 调用异常 {type(exc).__name__}: {exc}"
        logger.error(f"[PCR] {err} tool={_MCP_TOOL_NAME!r} task_id={task_id}")
        return {}, err

    elapsed = time.perf_counter() - t0
    logger.info(f"[PCR] 远程调用返回 task_id={task_id} elapsed={elapsed:.2f}s")
    # logger.info(f"[PCR] 远程调用返回 task_id={task_id} raw={raw!r}")

    business, parse_err = _unwrap_mcp_payload(raw)
    if parse_err or business is None:
        err = parse_err or "响应解析失败"
        logger.error(f"[PCR] 响应解析失败 task_id={task_id}: {err}")
        return {}, err

    mapping = _results_to_key_info_map(business)
    # 服务端明确没返回任何一个 URL 结果 —— 视为整批失败
    if not mapping:
        return {}, "未返回任何 URL 结果"

    # 对未在 results 中出现的 URL，也统一填一条获取失败
    for u in urls:
        mapping.setdefault(u, "获取失败: 未返回该 URL 的结果")

    logger.info(
        f"[PCR] 解析完成 task_id={task_id} 返回 url 数={len(mapping)} / 请求 {len(urls)}"
    )
    return mapping, None


# ─────────────────────────────────────────────────────────────────────────────
# 对外主函数（保持旧签名，供其他脚本 import）
# ─────────────────────────────────────────────────────────────────────────────

async def get_page_content(
    target_urls: list[str],
    task_id: str = "",
    batch_size: int = 10,
    max_browser_num: int = 5,
    browser_timeout_ms: int = 20000,
    **_deprecated: Any,
) -> str:
    """
    批量抓取页面内容 -> JSON `[{"url": "...", "key_info": "..."}, ...]`。

    参数只保留 mcp tool 实际支持的字段；旧签名中的 download_dir /
    need_screenshot / download_timeout_per_url / max_browser_concurrency /
    cdp_url / check_downloadable / task / enable_summary / request_timeout /
    summary_parallel_num 等已废弃，若外部仍以关键字方式传入，由
    ``**_deprecated`` 静默吸收。max_browser_num 映射到远端 max_browsers。
    """
    if _deprecated:
        logger.debug(
            f"get_page_content: 已忽略废弃参数 {sorted(_deprecated.keys())}"
        )
    return await _run_and_serialize(
        target_urls=target_urls,
        task_id=task_id or f"pcr_{uuid.uuid4().hex}",
        batch_size=batch_size,
        max_browsers=max_browser_num,
        browser_timeout_ms=browser_timeout_ms,
    )


async def get_page_content_manual(
    target_urls: list[str],
    task_id: str = "",
    batch_size: int = 10,
    max_browser_num: int = 5,
    browser_timeout_ms: int = 20000,
    **_deprecated: Any,
) -> str:
    """旧版 get_page_content_manual 兼容入口。远程服务自管浏览器。"""
    return await get_page_content(
        target_urls=target_urls,
        task_id=task_id,
        batch_size=batch_size,
        max_browser_num=max_browser_num,
        browser_timeout_ms=browser_timeout_ms,
        **_deprecated,
    )


async def get_page_content_wrapper(
    target_urls: list[str],
    task_id: str = "",
    batch_size: int = 10,
    max_browser_num: int = 5,
    browser_timeout_ms: int = 20000,
    **_deprecated: Any,
) -> str:
    """旧版 wrapper 兼容入口。等价于 get_page_content。"""
    return await get_page_content(
        target_urls=target_urls,
        task_id=task_id,
        batch_size=batch_size,
        max_browser_num=max_browser_num,
        browser_timeout_ms=browser_timeout_ms,
        **_deprecated,
    )



# ─────────────────────────────────────────────────────────────────────────────
# 内部：远程调用 + 结果按输入顺序序列化
# ─────────────────────────────────────────────────────────────────────────────

async def _run_and_serialize(
    target_urls: list[str],
    *,
    task_id: str,
    batch_size: int,
    max_browsers: int,
    browser_timeout_ms: int,
) -> str:
    """
    远程调用 + 结果序列化。

    返回：
      * 有任意可用结果时 —— JSON 数组 `[{"url", "key_info"}, ...]`（保留输入顺序）
      * 整批失败时       —— 单条错误字符串 `"获取失败: <原因>"`
    """
    # 过滤非法 URL
    valid_urls: list[str] = [
        u for u in target_urls if isinstance(u, str) and u.startswith("http")
    ]

    if not valid_urls:
        return "获取失败: 未提供合法的 http/https URL"

    mapping, batch_err = await call_page_content_retrieval_mcp(
        urls=valid_urls,
        task_id=task_id,
        batch_size=batch_size,
        max_browsers=max_browsers,
        browser_timeout_ms=browser_timeout_ms,
    )

    # 整批失败：直接返回纯字符串错误消息
    if batch_err:
        return f"获取失败: {batch_err}"

    output = [
        {"url": url, "key_info": mapping.get(url, "")}
        for url in target_urls
    ]
    return json.dumps(output, ensure_ascii=False, indent=2)


# ─────────────────────────────────────────────────────────────────────────────
# 入口
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="批量抓取页面文本内容")
    parser.add_argument("--urls", required=True, nargs="+", help="目标URL列表")
    parser.add_argument("--batch-size", type=int, default=10, help="服务端每浏览器 URL 数")
    parser.add_argument("--max-browsers", type=int, default=5, help="服务端最大浏览器实例数")
    parser.add_argument("--browser-timeout", type=int, default=20000, help="浏览器超时(ms)")

    args = parser.parse_args()

    task_id = f"pcr_{uuid.uuid4()}"

    async def _run() -> None:
        result = await _run_and_serialize(
            target_urls=args.urls,
            task_id=task_id,
            batch_size=args.batch_size,
            max_browsers=args.max_browsers,
            browser_timeout_ms=args.browser_timeout,
        )
        print(result)

    asyncio.run(_run())

if __name__ == "__main__":
    main()