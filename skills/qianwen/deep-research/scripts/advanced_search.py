"""
Search Skill — 异步提交 + 轮询

将搜索查询提交到远程 API 异步执行，轮询任务状态直到完成。

网关调用走 host 注入的 SDK（qwen_agent_skill_sdk.ctx.mcp.call_tool），

用法:
    python3 script.py "<query>"
"""

import json
import sys
import time
from typing import Any, Optional

from qwen_agent_skill_sdk import ctx

# ═══════════════════════════════════════════════════════════════════════════════
# MCP 工具名（走 host 内置 one_search MCP server）
# ═══════════════════════════════════════════════════════════════════════════════

SUBMIT_TOOL = "mcp__1ra0zewwrwqea7otwqe45g__submit_task"
RESULT_TOOL = "mcp__1ra0zewwrwqea7otwqe45g__get_result"


# 轮询配置
POLL_INTERVAL = 15       # 轮询间隔（秒）
POLL_TIMEOUT = 300       # 总超时（秒）
MAX_RETRY = 5            # 单次轮询失败最大重试次数


# ═══════════════════════════════════════════════════════════════════════════════
# 进度上报（走 host 注册的 ui.status_hit IPC tool，替代老链路的 claw_channel.report_steps）
# ═══════════════════════════════════════════════════════════════════════════════

def _report_steps(reports, is_end: bool = False) -> None:
    """把远程任务返回的 reports 进度条目推给 app UI（ui.status_hit）。

    对齐 deep-research script.py 里 `report_steps(reports)` 的语义，底层走 skill IPC
    的 `ctx.invoke('ui.status_hit', {...})`。

    ui.status_hit 契约：入参是 dict，含 summary/lines/isEnd 字段，lines 为非空
    list[str]，每条 >=1 字符，单次最多 20 条。故这里做规整：
      - 非字符串条目序列化成字符串
      - 过滤空串
    进度上报是 best-effort 观测面，失败只打 stderr、绝不阻断主流程。

    Args:
        reports: 远程任务返回的进度条目列表。
        is_end: 可选布尔值；仅 True 表示结束当前 statusHint，
            省略或 False 均继续保持活动。最后一次结束上报时才传 True。
    """
    if not reports and not is_end:
        return

    lines = []
    for r in reports or []:
        if isinstance(r, str):
            s = r.strip()
        elif isinstance(r, (int, float, bool)):
            s = str(r)
        else:
            s = json.dumps(r, ensure_ascii=False)
        if s:
            lines.append(s)
    if not lines:
        if not is_end:
            return
        # 结束上报即使没有增量条目，也要发一次 isEnd 关闭 statusHint
        lines = ["搜索完成"]

    try:
        ctx.invoke("ui.status_hit", {
            "summary": "正在搜索",
            "lines": lines,
            "isEnd": is_end,
        })
    except Exception as e:
        print(f"[进度上报] ui.status_hit 失败: {e}", file=sys.stderr)


def _normalize(resp: Any) -> Any:
    """把 MCP 响应剥到最内层业务对象（剥掉 code/data/result 信封 + JSON 字符串）。"""
    cur = resp
    for _ in range(4):  # 最多剥 4 层，防意外循环
        if isinstance(cur, str):
            try:
                cur = json.loads(cur)
                continue
            except (ValueError, TypeError):
                return cur
        if isinstance(cur, dict):
            # 命中业务字段就停
            if any(k in cur for k in ("task_id", "status", "result_data", "items", "error")):
                return cur
            # 否则继续剥外层信封
            for key in ("data", "result"):
                if key in cur:
                    cur = cur[key]
                    break
            else:
                return cur
            continue
        return cur
    return cur


# ═══════════════════════════════════════════════════════════════════════════════
# 异步提交 + 轮询
# ═══════════════════════════════════════════════════════════════════════════════

def submit(query: str) -> str:
    """提交异步搜索任务，返回 task_id（最多重试3次）"""

    payload = {
        "query": query,
        "storage": "oss",
        "output_filename": "search_result",
        "args": {
            "work_version": "v2",
            "max_turns": 4
        }
    }

    for attempt in range(3):
        try:
            print(
                f"[搜索] 提交异步任务: {SUBMIT_TOOL} (attempt {attempt+1}/3)", file=sys.stderr)
            body = ctx.mcp.call_tool(SUBMIT_TOOL, payload)
            result = _normalize(body)
            if not isinstance(result, dict):
                raise RuntimeError(f"提交任务返回非 dict: {str(body)[:500]}")
            task_id = result.get("task_id")
            if not task_id:
                raise RuntimeError(f"提交任务未返回 task_id: {str(body)[:500]}")
            print(f"[搜索] 任务已提交, task_id={task_id}", file=sys.stderr)
            _report_steps([f"搜索任务已提交, task_id={task_id}"])
            return task_id
        except Exception as e:
            print(f"[搜索] 提交任务失败 (attempt {attempt+1}/3): {e}", file=sys.stderr)
            if attempt == 2:
                raise
            time.sleep(3)


def poll(task_id: str) -> dict:
    """轮询任务状态，返回完成后的结果 dict"""

    start_time = time.time()
    poll_count = 0

    while True:
        elapsed = time.time() - start_time
        if elapsed > POLL_TIMEOUT:
            raise RuntimeError(f"任务超时: task_id={task_id}, 已等待 {elapsed:.0f}s")

        time.sleep(POLL_INTERVAL)
        poll_count += 1

        # 单次查询（带重试）；不传 offset，每次全量拉取 reports
        args: dict = {"task_id": task_id}

        result = None
        for retry_count in range(MAX_RETRY):
            try:
                body = ctx.mcp.call_tool(RESULT_TOOL, args)
                parsed = _normalize(body)
                if not isinstance(parsed, dict):
                    raise RuntimeError(f"查询返回非 dict: {str(body)[:500]}")
                result = parsed
                break
            except json.JSONDecodeError:
                print(
                    f"[搜索] 查询返回非 JSON (重试 {retry_count + 1}/{MAX_RETRY})", file=sys.stderr)
            except Exception as e:
                print(
                    f"[搜索] 查询失败: {e} (重试 {retry_count + 1}/{MAX_RETRY})", file=sys.stderr)

            if retry_count < MAX_RETRY - 1:
                time.sleep(2)

        if result is None:
            raise RuntimeError(f"查询失败（重试耗尽）: task_id={task_id}")

        status = result.get("status")
        print(
            f"[搜索] 查询 [{poll_count}] status={status}, elapsed={elapsed:.0f}s", file=sys.stderr)

        # ── 进度上报：把远程返回的 reports 通过 ui.status_hit 推给 app UI ──
        # 任务进入 completed 终态时最后一次上报带 isEnd=True，结束当前 statusHint
        reports = result.get("reports")
        is_end = status == "completed"
        if reports or is_end:
            _report_steps(reports, is_end=is_end)

        if status == "completed":
            cost = time.time() - start_time
            print(
                f"[搜索] 完成, task_id={task_id}, 耗时={cost:.1f}s", file=sys.stderr)
            _report_steps([f"搜索完成, 耗时={cost:.1f}s"], is_end=True)
            return result

        elif status == "failed":
            error = result.get("error", "未知错误")
            _report_steps([f"搜索失败: {error}"], is_end=True)
            raise RuntimeError(f"[搜索] 任务失败: task_id={task_id}, error={error}")

        elif status in ("pending", "running"):
            continue

        else:
            print(f"[搜索] 未知状态: {status}", file=sys.stderr)
            continue


# ═══════════════════════════════════════════════════════════════════════════════
# 命令行入口
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    query = ctx.args
    if not query:
        print(f'用法: python3 script.py "<query>"', file=sys.stderr)
        sys.exit(1)

    try:
        print(f"=== 搜索: {query[:200]} ===", file=sys.stderr)
        _report_steps([f"开始搜索: {query[:100]}"])
        print(f"[搜索] 提交任务...", file=sys.stderr)
        task_id = submit(query)
        print(f"[搜索] task_id={task_id}，开始查询...", file=sys.stderr)
        result = poll(task_id)
        print(json.dumps(result, ensure_ascii=False))
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        _report_steps([f"搜索出错: {e}"], is_end=True)
        sys.exit(1)


if __name__ == "__main__":
    main()