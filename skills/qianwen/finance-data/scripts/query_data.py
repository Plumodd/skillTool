"""行情/基本面/工商信息取数脚本（JSON 接口）。

用法:
    python3 query_data.py "<自然语言查询>"

结果文件由脚本下载到库内 output/finance-data/query-json/，返回体补充
final_deliverable_local_path；禁止自行下载返回体中的 URL。
"""
from __future__ import annotations

import json, os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

from qwen_agent_skill_sdk import ctx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _libpath import output_dir  # noqa: E402

_DOWNLOAD_TIMEOUT = 120
_DOWNLOAD_RETRIES = 3
_POLL_TIMEOUT = 600                  # 与 SKILL.md 声明的远程 API 超时保持一致
_POLL_INTERVAL_BASE = 2              # 轮询初始间隔（秒），指数退避起点
_POLL_INTERVAL_MAX = 30              # 轮询间隔上限（秒），指数退避封顶

# Windows 下 stdout 默认编码为本地 ANSI 代码页（如 cp936），输出含 emoji/特殊
# 符号的 JSON 会抛 UnicodeEncodeError，这里统一切到 UTF-8。
for _stream in (sys.stdout, sys.stderr):
    try: _stream.reconfigure(encoding="utf-8")
    except Exception: pass

# ── 中间过程上报（ui.status_hit 完整快照接口）─────────────────────────────
_ACT_SEEN: set = set()
_ACT_LINES: list = []


def _report_lines_from(reports):
    """把远程返回的 reports 归一化成可读文本行，兼容 str / dict / 其它类型。"""
    out = []
    for r in reports or []:
        if isinstance(r, str):
            s = r.strip()
        elif isinstance(r, dict):
            s = str(r.get("message") or r.get("text") or r.get("summary")
                    or r.get("content") or r.get("step") or "").strip()
            if not s:
                s = json.dumps(r, ensure_ascii=False)
        else:
            s = str(r).strip()
        if s:
            out.append(s)
    return out


def _report(summary, reports=None, extra_lines=None, is_end=False):
    """向前端上报中间过程完整快照。上报失败静默降级，绝不影响主流程。"""
    changed = False
    for s in (_report_lines_from(reports) + list(extra_lines or [])):
        if s and s not in _ACT_SEEN:
            _ACT_SEEN.add(s); _ACT_LINES.append(s); changed = True
    if not changed and not is_end:
        return
    snapshot = _ACT_LINES[-100:] or [summary or "处理中"]
    try:
        ctx.call_tool("ui.status_hit", {
            "summary": summary or "",
            "lines": snapshot,
            "isEnd": is_end,
        })
    except Exception as e:
        sys.stderr.write(f"[report] ui.status_hit failed: {e}\n"); sys.stderr.flush()


def _normalize(resp):
    cur = resp
    for _ in range(4):
        if isinstance(cur, str):
            try: cur = json.loads(cur); continue
            except Exception: return cur
        if isinstance(cur, dict):
            if any(k in cur for k in ("task_id", "status", "items", "error")):
                return cur
            for key in ("data", "result"):
                if key in cur: cur = cur[key]; break
            else: return cur
            continue
        return cur
    return cur


def _via_urllib(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "finance-data-skill"})
    with urllib.request.urlopen(req, timeout=_DOWNLOAD_TIMEOUT) as resp, open(path, "wb") as f:
        shutil.copyfileobj(resp, f)


def _via_curl(url, path):
    exe = "curl.exe" if os.name == "nt" else "curl"
    proc = subprocess.run(
        [exe, "-sSL", "--max-time", str(_DOWNLOAD_TIMEOUT), "-o", path, url],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=_DOWNLOAD_TIMEOUT + 30,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()[:200]
        raise RuntimeError(f"curl exit {proc.returncode}: {err}")


def _download(url):
    """把 OSS URL 下载到库内输出目录的临时 JSON 文件，返回本地路径。"""
    out_dir = output_dir("query-json")
    out_dir.mkdir(parents=True, exist_ok=True)
    fd, path = tempfile.mkstemp(prefix="finance_data_", suffix=".json", dir=out_dir)
    os.close(fd)
    last_err = None
    for attempt in range(1, _DOWNLOAD_RETRIES + 1):
        for fetch in (_via_urllib, _via_curl):
            try:
                fetch(url, path)
                if os.path.getsize(path) > 0:
                    return path
                raise RuntimeError("downloaded file is empty")
            except Exception as e:
                last_err = e
                sys.stderr.write(f"[download] attempt {attempt} via {fetch.__name__} failed: "
                                 f"{type(e).__name__}: {e}\n"); sys.stderr.flush()
        if attempt < _DOWNLOAD_RETRIES:
            time.sleep(2 * attempt)
    try: os.remove(path)
    except Exception: pass
    raise last_err


def _localize(node):
    """递归查找返回体中所有 final_deliverable_json，下载后就地补充本地路径。"""
    if isinstance(node, dict):
        url = node.get("final_deliverable_json")
        if isinstance(url, str) and url.startswith("http"):
            try:
                node["final_deliverable_local_path"] = _download(url)
            except Exception as e:
                node["final_deliverable_download_error"] = str(e)
        for v in node.values():
            _localize(v)
    elif isinstance(node, list):
        for v in node:
            _localize(v)
    return node


def submit(query):
    resp = ctx.mcp.call_tool(
        "mcp__wrfbsma-tq2jwx1ldeiqpa__submit_task",
        {"query": query},
    )
    task_id = _normalize(resp)["task_id"]
    _report("正在查询数据", extra_lines=["已提交查询任务，正在等待结果"])
    return task_id


def poll(task_id):
    start = time.time()
    interval = _POLL_INTERVAL_BASE
    while True:
        if time.time() - start > _POLL_TIMEOUT:
            _report("查询超时", is_end=True)
            raise RuntimeError("timeout")
        time.sleep(interval)
        sys.stderr.write(f"[poll] task_id={task_id} interval={interval}s\n"); sys.stderr.flush()
        body = _normalize(ctx.mcp.call_tool(
            "mcp__wrfbsma-tq2jwx1ldeiqpa__get_result", {"task_id": task_id}))
        reports = body.get("reports", [])
        status = body.get("status")
        if status == "completed":
            _report("查询完成", reports=reports, is_end=True)
            return body
        if status == "failed":
            _report("查询失败", reports=reports, is_end=True)
            raise RuntimeError(body.get("error", "failed"))
        _report("正在处理，请稍候", reports=reports)
        interval = min(interval * 2, _POLL_INTERVAL_MAX)


def main():
    query = ctx.args
    if not query:
        sys.stderr.write("usage: query_data.py <query>\n"); sys.exit(1)
    if isinstance(query, (list, tuple)) and len(query) > 1:
        sys.stderr.write("usage: query_data.py <query>  (only one query per call)\n"); sys.exit(1)
    print(json.dumps(_localize(poll(submit(query))), ensure_ascii=False))


if __name__ == "__main__":
    main()
