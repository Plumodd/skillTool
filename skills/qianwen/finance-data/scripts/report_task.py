"""研报/龙虎榜解读/板块分析三类长报告的统一调用脚本。

用法:
    python3 report_task.py <kind> "<自然语言查询>"
    kind: hotlist（龙虎榜解读）| report（个股深度研究）| sector（板块分析）

三类后端为不同 MCP 服务，端点配置集中在 ENDPOINTS 表；报告 MD 由脚本下载到
库内 output/finance-data/<kind>/，返回体补充 final_deliverable_md_local_path。
"""
from __future__ import annotations

import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

from qwen_agent_skill_sdk import ctx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _libpath import output_dir  # noqa: E402

_DOWNLOAD_TIMEOUT = 120
_DOWNLOAD_RETRIES = 3
_POLL_TIMEOUT = 1200                 # 与 SKILL.md 声明的远程 API 超时保持一致
_TITLE_MAXLEN = 60

ENDPOINTS = {
    "hotlist": {
        "submit": "mcp__c5uk06dwsvaqp-ncqoslzg__submit_task",
        "result": "mcp__c5uk06dwsvaqp-ncqoslzg__get_result",
        "dir": "finance-hotlist",
        "stem": "龙虎榜解读报告",
        "ua": "finance-hotlist-skill",
    },
    "report": {
        "submit": "mcp__fj4ckzxxs4u5gms8wrxbmw__submit_task",
        "result": "mcp__fj4ckzxxs4u5gms8wrxbmw__get_result",
        "dir": "finance-report",
        "stem": "股票深度研究报告",
        "ua": "finance-report-skill",
    },
    "sector": {
        "submit": "mcp__yjo5hp7tqvymia8jvirk7w__submit_task",
        "result": "mcp__yjo5hp7tqvymia8jvirk7w__get_result",
        "dir": "finance-sector",
        "stem": "板块分析研究报告",
        "ua": "finance-sector-skill",
    },
}

for _stream in (sys.stdout, sys.stderr):
    try: _stream.reconfigure(encoding="utf-8")
    except Exception: pass

_ACT_SEEN: set = set()
_ACT_LINES: list = []


def _report_lines_from(reports):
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


def _via_urllib(url, path, ua):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=_DOWNLOAD_TIMEOUT) as resp, open(path, "wb") as f:
        shutil.copyfileobj(resp, f)


def _via_curl(url, path):
    exe = "curl.exe" if os.name == "nt" else "curl"
    proc = subprocess.run(
        [exe, "-sSL", "--fail", "--max-time", str(_DOWNLOAD_TIMEOUT), "-o", path, url],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=_DOWNLOAD_TIMEOUT + 30,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()[:200]
        raise RuntimeError(f"curl exit {proc.returncode}: {err}")


def _sanitize(text):
    text = re.sub(r"[*`~\[\]()#>]", "", text)
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text)
    text = re.sub(r"\s+", " ", text).strip(" ._-")
    return text[:_TITLE_MAXLEN].strip(" ._-")


def _stem_from_md(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            for _ in range(40):
                line = f.readline()
                if not line:
                    break
                m = re.match(r"\s{0,3}#\s+(.+)", line)
                if m:
                    return _sanitize(m.group(1))
    except Exception as e:
        sys.stderr.write(f"[name] read title failed: {e}\n"); sys.stderr.flush()
    return ""


def _target_path(tmp_path, out_dir, query, stem):
    q = " ".join(query) if isinstance(query, (list, tuple)) else str(query or "")
    base = _stem_from_md(tmp_path) or _sanitize(q) or stem
    return os.path.join(out_dir, base + ".md")


def _download(url, query, cfg):
    out_dir = str(output_dir(cfg["dir"]))
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".downloading_", suffix=".md", dir=out_dir)
    os.close(fd)
    last_err = None
    for attempt in range(1, _DOWNLOAD_RETRIES + 1):
        for fetch in (_via_urllib, _via_curl):
            try:
                fetch(url, tmp, cfg["ua"]) if fetch is _via_urllib else fetch(url, tmp)
                if os.path.getsize(tmp) == 0:
                    raise RuntimeError("downloaded file is empty")
                path = _target_path(tmp, out_dir, query, cfg["stem"])
                os.replace(tmp, path)
                return path
            except Exception as e:
                last_err = e
                sys.stderr.write(f"[download] attempt {attempt} via {fetch.__name__} failed: "
                                 f"{type(e).__name__}: {e}\n"); sys.stderr.flush()
        if attempt < _DOWNLOAD_RETRIES:
            time.sleep(2 * attempt)
    try: os.remove(tmp)
    except Exception: pass
    raise last_err


def _localize(node, query, cfg):
    if isinstance(node, dict):
        md = node.get("final_deliverable_md")
        if isinstance(md, str) and md.startswith("http"):
            try:
                node["final_deliverable_md_local_path"] = _download(md, query, cfg)
            except Exception as e:
                node["final_deliverable_md_download_error"] = str(e)
        elif isinstance(md, str) and md and os.path.exists(md):
            node["final_deliverable_md_local_path"] = os.path.abspath(md)
        for v in node.values():
            _localize(v, query, cfg)
    elif isinstance(node, list):
        for v in node:
            _localize(v, query, cfg)
    return node


def submit(cfg, query):
    resp = ctx.mcp.call_tool(cfg["submit"], {"query": query})
    task_id = _normalize(resp)["task_id"]
    _report("正在生成报告", extra_lines=["已提交报告任务，正在等待结果"])
    return task_id


def poll(cfg, task_id):
    start = time.time()
    while True:
        if time.time() - start > _POLL_TIMEOUT:
            _report("报告生成超时", is_end=True)
            raise RuntimeError("timeout")
        time.sleep(15)
        sys.stderr.write(f"[poll] task_id={task_id}\n"); sys.stderr.flush()
        body = _normalize(ctx.mcp.call_tool(cfg["result"], {"task_id": task_id}))
        reports = body.get("reports", [])
        status = body.get("status")
        if status == "completed":
            _report("报告生成完成", reports=reports, is_end=True)
            return body
        if status == "failed":
            _report("报告生成失败", reports=reports, is_end=True)
            raise RuntimeError(body.get("error", "failed"))
        _report("正在生成报告，请稍候", reports=reports)


def main():
    argv = sys.argv[1:]
    kind = argv[0] if argv else ""
    if kind not in ENDPOINTS:
        sys.stderr.write("usage: report_task.py <hotlist|report|sector> <query>\n"); sys.exit(1)
    cfg = ENDPOINTS[kind]
    query = ctx.args if ctx.args else (argv[1] if len(argv) > 1 else "")
    if not query:
        sys.stderr.write("usage: report_task.py <kind> <query>\n"); sys.exit(1)
    _report_kind = {"hotlist": "龙虎榜解读", "report": "深度研究", "sector": "板块分析"}[kind]
    print(json.dumps(_localize(poll(cfg, submit(cfg, query)), query, cfg), ensure_ascii=False))


if __name__ == "__main__":
    main()
