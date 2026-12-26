"""
TabStabilizer - 启动后 page 指针稳定化（只新建 + select，不关任何 tab）

策略
====
启动 MCP 后：
  1. browser_tab_list 列出所有 tab
  2. 若已有 useful tab（http/https） → select 第一个 useful tab
  3. 否则 → 新建 about:blank → select 它锁定 page 指针

完全不调用 browser_tab_close。Quark 自带 native tab（uccd://、chrome://、
quark 起始页等）保留在后台，由用户/上层调度决定是否切换。
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .mcp_process import ManagedStdioMcpProcess

logger = logging.getLogger(__name__)

# 「有用」tab 的 URL 协议白名单：只有真实网页才算 useful
_USEFUL_URL_PREFIXES = ("http://", "https://")

# ── CDP context 会话不可用的错误特征 ─────────────────────────────────
# 当脚本 attach 到一个已存在的 Chrome，但该 Chrome 里已经没有可写的
# BrowserContext（例：上次任务 keep_browser=True 留守后 context 被释放，
# 或用户 Chrome 抢占了 9200 端口），Playwright MCP 每次调用都会拿到：
#   -32000 "Browser context management is not supported."
# 此错误在 tool 结果字符串里以固定文案出现，我们据此识别并触发上层 fallback。
UNSUPPORTED_CONTEXT_MARKER = "Browser context management is not supported."

class UnsupportedBrowserContextError(RuntimeError):
    """
    attach 到的浏览器实例已无可用 BrowserContext。

    由 tab_stabilizer 抛出，factory 层捕获后应当：
      1. 停掉当前 MCP 子进程
      2. 强杀该 CDP endpoint 上的浏览器进程
      3. 重新 spawn 一个干净的 Chrome，重跑初始化流程
    """


def parse_tabs(tab_list_result: str) -> list[dict]:
    """
    从 browser_tab_list 返回内容中解析每个 tab 的信息。

    典型返回格式：
      - 1: [about:blank] (about:blank)
      - 2: (current) [登录QQ邮箱] (https://mail.qq.com/)

    Returns:
        [{"index": int, "url": str, "is_current": bool, "is_useful": bool}, ...]
    """
    tabs: list[dict] = []
    if not tab_list_result:
        return tabs
    for line in tab_list_result.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        after_dash = stripped[2:].lstrip()
        head = after_dash.split(":", 1)[0].strip()
        if not head.isdigit():
            continue
        idx = int(head)
        is_current = "(current)" in after_dash.lower()
        # URL 在该行最后一对括号内
        url = ""
        left = after_dash.rfind("(")
        right = after_dash.rfind(")")
        if left != -1 and right != -1 and right > left:
            url = after_dash[left + 1: right].strip()
        is_useful = url.lower().startswith(_USEFUL_URL_PREFIXES)
        tabs.append(
            {
                "index": idx,
                "url": url,
                "is_current": is_current,
                "is_useful": is_useful,
            }
        )
    return tabs


async def _safe_list_tabs(
    mcp: "ManagedStdioMcpProcess",
    *,
    attempts: int = 3,
    timeout: float = 15.0,
) -> list[dict]:
    """重试 N 次 browser_tab_list，全部失败返回 []。"""
    import asyncio
    for attempt in range(1, attempts + 1):
        t0 = time.perf_counter()
        try:
            result = await mcp.call_tool("browser_tab_list", {}, timeout=timeout)
            cost = (time.perf_counter() - t0) * 1000
            logger.info(
                "[TabStabilizer] browser_tab_list ok attempt=%s cost=%.0fms tabs=%d",
                attempt, cost, len(parse_tabs(result)),
            )
            return parse_tabs(result)
        except Exception as e:
            cost = (time.perf_counter() - t0) * 1000
            logger.warning(
                "[TabStabilizer] browser_tab_list 失败 attempt=%s cost=%.0fms err=%s: %s",
                attempt, cost, type(e).__name__, e,
            )
            await asyncio.sleep(1.0)
    return []

async def ensure_active_tab(mcp: "ManagedStdioMcpProcess") -> None:
    """
    确保 MCP page 指针稳定，只新建 + select，不关任何 tab。

    流程：
      1. list tabs → 找 useful (http/https) tab
      2. 有 useful → select 第一个 useful tab（保留登录态）
      3. 无 useful → 新建 about:blank → 通过 index 差集定位它 → select
    """
    import asyncio

    # ── Step 1: 列出当前 tab 列表 ───────────────────────────────────
    initial_tabs = await _safe_list_tabs(mcp)
    useful_tabs = [t for t in initial_tabs if t["is_useful"]]
    logger.info(
        "[TabStabilizer] 初始 tab 总数=%d useful=%s",
        len(initial_tabs),
        [(t["index"], t["url"]) for t in useful_tabs],
    )
    # ── Step 2: 已有 useful → 直接 select 第一个（保留登录态）─────
    if useful_tabs:
        target = next(
            (t for t in useful_tabs if t["is_current"]),
            useful_tabs[0],
        )
        if target["is_current"]:
            logger.info(
                "[TabStabilizer] active tab 已是 useful，无需切换 index=%s url=%r",
                target["index"], target["url"],
            )
            return
        try:
            await mcp.call_tool(
                "browser_tab_select",
                {"index": target["index"]},
                timeout=8.0,
            )
            logger.info(
                "[TabStabilizer] 已切换到 useful tab index=%s url=%r",
                target["index"], target["url"],
            )
        except Exception as e:
            logger.warning(
                "[TabStabilizer] 切换 useful tab 失败（继续）: %s: %s",
                type(e).__name__, e,
            )
        return

    # ── Step 3: 无 useful → 新建 about:blank 并 select ──────────────
    logger.warning("[TabStabilizer] 无有用 tab，新建 about:blank 锁定 page 指针")

    # 新建前记下已有 blank 的 index，用于事后定位"新出现的 blank"
    pre_blank_indices = {
        t["index"] for t in initial_tabs
        if t["url"].lower() == "about:blank"
    }

    created = False
    for attempt in range(1, 4):
        t0 = time.perf_counter()
        try:
            new_result = await mcp.call_tool(
                "browser_tab_new", {"url": "about:blank"}, timeout=15.0
            )
            cost = (time.perf_counter() - t0) * 1000
            # ★ 关键探针：MCP 返回 200 但正文是 "Browser context management is
            # not supported." 时，属于 attach 到僵尸 Chrome 场景，必须让上层
            # 走 kill+respawn，否则后续每个 tool 都会以同样理由返回
            if new_result and UNSUPPORTED_CONTEXT_MARKER in new_result:
                logger.error(
                    "[TabStabilizer] 探针命中不可用 context: attempt=%s cost=%.0fms"
                    " preview=%r",
                    attempt, cost, new_result[:100],
                )
                raise UnsupportedBrowserContextError(
                    "attach 的浏览器实例无可用 BrowserContext，需要强杀并重启"
                )
            logger.info(
                "[TabStabilizer] 新建 blank ok attempt=%s cost=%.0fms preview=%r",
                attempt, cost, new_result[:100],
            )
            created = True
            break
        except UnsupportedBrowserContextError:
            # 不重试，直接冒泡给 factory 处理
            raise
        except Exception as e:
            cost = (time.perf_counter() - t0) * 1000
            logger.warning(
                "[TabStabilizer] 新建 blank 失败 attempt=%s cost=%.0fms err=%s: %s",
                attempt, cost, type(e).__name__, e,
            )
            await asyncio.sleep(2.0)
    if not created:
        logger.error("[TabStabilizer] 新建 blank 连续 3 次失败")
        return

    # 通过 index 差集找出新出现的 blank
    post_tabs = await _safe_list_tabs(mcp)
    new_blank = next(
        (
            t for t in post_tabs
            if t["url"].lower() == "about:blank"
            and t["index"] not in pre_blank_indices
        ),
        None,
    )
    # 兜底：差集找不到就取最后一个 about:blank
    if new_blank is None:
        for t in reversed(post_tabs):
            if t["url"].lower() == "about:blank":
                new_blank = t
                break

    if new_blank is None:
        logger.error("[TabStabilizer] 新建后未找到 about:blank tab")
        return

    if new_blank["is_current"]:
        logger.info(
            "[TabStabilizer] 新 blank 已是 active，index=%s",
            new_blank["index"],
        )
        return

    try:
        await mcp.call_tool(
            "browser_tab_select",
            {"index": new_blank["index"]},
            timeout=8.0,
        )
        logger.info(
            "[TabStabilizer] 已激活新 blank tab index=%s",
            new_blank["index"],
        )
    except Exception as e:
        logger.warning(
            "[TabStabilizer] 激活新 blank 失败（继续）: %s: %s",
            type(e).__name__, e,
        )
