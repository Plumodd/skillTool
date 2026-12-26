"""
Multimodal Research Skill — MCP 版（异步提交 + 轮询；两步：super-wide 搜索 + 报告生成）

原实现用 aiohttp 直连 pre 网关，本版改为经 cowork-agent 的 skill IPC 调用 MCP 工具：
  - super_wide_search : mcp__6eskku-yrpad95s0enuqua__submit_task / __get_result
  - report            : mcp__jorak9--sxam1k3lzbhemg__submit_task / __get_result

流程：super-wide 搜索拿到一组 CDN 字段 → 喂给 report 生成图文报告 → 交付物
（html/pdf/excel）本地化到 ./<app_id>/<任务名>/，并把 HTML 内嵌远程图片/图表脚本/
样式一并下载到 assets/，改写为相对路径，使报告可离线打开。

用法（cowork-agent 会把 query 作为 argv[1] 注入，SDK 以 ctx.args 暴露）:
    python3 script.py "<query>"

说明：
  - 不再依赖 aiohttp / asyncio / requests；MCP 调用走注入的 qwen_agent_skill_sdk，
    CDN 文件下载改用标准库 urllib。
  - ctx.mcp.call_tool 是阻塞式单次 RPC（host 侧每次调用有超时上限），因此“等任务
    完成”的轮询在本脚本里循环 get_result 实现，而非指望单次调用阻塞到完成。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from qwen_agent_skill_sdk import ctx
from collections import Counter

# ═══════════════════════════════════════════════════════════════════════════════
# MCP 工具名 + 业务配置
# ═══════════════════════════════════════════════════════════════════════════════

# 这 4 个必须与 SKILL.md 的 allowed-tools 完全一致，否则报 tool_not_allowed
SEARCH_SUBMIT = "mcp__6eskku-yrpad95s0enuqua__submit_task"
SEARCH_RESULT = "mcp__6eskku-yrpad95s0enuqua__get_result"
REPORT_SUBMIT = "mcp__jorak9--sxam1k3lzbhemg__submit_task"
REPORT_RESULT = "mcp__jorak9--sxam1k3lzbhemg__get_result"

# 存储模式：oss=产物直接返回 CDN 链接（本地调用默认）。业务方标识 app_id 决定落地目录。
STORAGE_MODE = os.getenv("DEEP_RESEARCH_STORAGE", "oss")
APP_ID = os.getenv("DEEP_RESEARCH_APP_ID", "search")
VERSION = os.getenv("DEEP_RESEARCH_VERSION", "v3")

# 轮询配置
POLL_INTERVAL = int(os.getenv("DEEP_RESEARCH_POLL_INTERVAL", "15"))
POLL_TIMEOUT_SEARCH = int(os.getenv("DEEP_RESEARCH_POLL_TIMEOUT_SEARCH", "1800"))
POLL_TIMEOUT_REPORT = int(os.getenv("DEEP_RESEARCH_POLL_TIMEOUT_REPORT", "900"))
MAX_RETRY = 5


# ═══════════════════════════════════════════════════════════════════════════════
# 进度上报（走 host 注册的 ui.status_hit IPC tool，与 deep-research.py 的 _report_steps 一致）
# ═══════════════════════════════════════════════════════════════════════════════

def _report_steps(reports, is_end: bool = False) -> None:
    """把远程任务返回的 reports 进度条目**全量**推给 app UI（ui.status_hit）。

    与 deep-research.py 的 _report_steps 对齐：底层走 skill IPC 的
    `ctx.call_tool('ui.status_hit', {...})`，**一次性全量上报**当前所有进度条目，
    不再像旧版 ui.update 那样按 20 条分片增量推送。
    进度上报是 best-effort 观测面，失败只打 stderr、绝不阻断主流程。

    Args:
        reports: 远程任务返回的进度条目列表。
        is_end: 仅 True 表示结束当前 statusHint；省略/False 表示继续保持活动。
            任务进入终态（completed）时最后一次上报传 True。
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

    # 全量上报：一次性把当前所有进度条目发给 status_hit（不分片）
    try:
        ctx.call_tool("ui.status_hit", {
            "summary": "正在搜索",
            "lines": lines,
            "isEnd": is_end,
        })
    except Exception as e:
        print(f"[进度上报] ui.status_hit 失败: {e}", file=sys.stderr)

def _download(url: str, timeout: int = 60) -> bytes:
    """同步下载 CDN 资源（带超时 + 失败重试，标准库 urllib 实现）"""
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            print(f"[下载] 失败 (attempt {attempt+1}/3): {url} {e}", file=sys.stderr)
            if attempt == 2:
                raise
            time.sleep(3)


def _normalize_img_ids(content: bytes) -> bytes:
    """清洗 addition_info：把各 search_pic_query 内局部递增、跨 query 重复的整数图片 id
    归一化为全局唯一字符串 id（按出现先后顺序 @@IMG_1@@、@@IMG_2@@ …）。

    结构：[ {"sub_agent_result": [ {"imgs": [ {"id": int, ...}, ... ]}, ... ]}, ... ]
    解析失败或结构不符时降级为原样返回，仅告警、不阻断主流程。
    """
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"[清洗] addition_info 非合法 JSON，跳过图片 id 归一化: {e}", file=sys.stderr)
        return content

    if not isinstance(data, list):
        print("[清洗] addition_info 顶层非数组，跳过图片 id 归一化", file=sys.stderr)
        return content

    counter = 0
    for item in data:
        if not isinstance(item, dict):
            continue
        for sub in item.get("sub_agent_result", []) or []:
            if not isinstance(sub, dict):
                continue
            for img in sub.get("imgs", []) or []:
                if not isinstance(img, dict):
                    continue
                counter += 1
                img["id"] = "@@IMG_{}@@".format(counter)

    print(f"[清洗] 已为 {counter} 张图片写入全局 id（@@IMG_1@@..@@IMG_{counter}@@）", file=sys.stderr)
    return json.dumps(data, ensure_ascii=False).encode("utf-8")

# ═══════════════════════════════════════════════════════════════════════════════
# MCP 调用 + 返回解析（异步提交 + 轮询）
# ═══════════════════════════════════════════════════════════════════════════════

def _call(name: str, args: dict) -> str:
    """调用 MCP 工具，返回原始字符串（带轻量重试，容忍偶发 IPC 抖动）。"""
    last = None
    for attempt in range(MAX_RETRY):
        try:
            return ctx.mcp.call_tool(name, args)
        except Exception as e:  # noqa: BLE001 — IPC/工具错误统一重试
            last = e
            print(f"[MCP] 调用 {name} 失败 (第{attempt + 1}/{MAX_RETRY}次): {e}",
                  file=sys.stderr)
            time.sleep(2)
    raise RuntimeError(f"MCP 调用失败 {name}: {last}")


def _as_dict(resp: object) -> dict:
    """把 call_tool 的返回（通常是 JSON 字符串，可能多层 data/result/content 包装）
    收敛成任务态 dict：逐层剥壳，命中含 task_id|status|error 的 dict 即返回。"""
    cur = resp
    for _ in range(6):
        if isinstance(cur, str):
            try:
                cur = json.loads(cur)
                continue
            except Exception:
                return {"_raw": cur}
        if isinstance(cur, dict):
            if any(k in cur for k in ("task_id", "status", "error")):
                return cur
            nxt = None
            for k in ("data", "result", "content"):
                if k in cur:
                    nxt = cur[k]
                    break
            if nxt is None:
                return cur
            cur = nxt
            continue
        if isinstance(cur, list) and cur:
            cur = cur[0]  # MCP content 数组，取首个元素
            continue
        break
    return cur if isinstance(cur, dict) else {"_raw": cur}


def _find_field(obj: object, key: str):
    """在（可能多层嵌套、含 JSON 字符串）的结构里深度查找 key 的首个非空值。"""
    if isinstance(obj, str):
        t = obj.lstrip()
        if t[:1] in "{[":
            try:
                obj = json.loads(obj)
            except Exception:
                return None
        else:
            return None
    if isinstance(obj, dict):
        v = obj.get(key)
        if v not in (None, ""):
            return v
        for vv in obj.values():
            r = _find_field(vv, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for it in obj:
            r = _find_field(it, key)
            if r is not None:
                return r
    return None


def _deep_parse(obj: object) -> object:
    """递归把“看起来是 JSON 的字符串值”解析开，便于统一遍历下载交付物。
    HTML / URL / 普通路径不以 { 或 [ 开头，不会被误解析。"""
    if isinstance(obj, str):
        if obj.lstrip()[:1] in "{[":
            try:
                return _deep_parse(json.loads(obj))
            except Exception:
                return obj
        return obj
    if isinstance(obj, dict):
        return {k: _deep_parse(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deep_parse(v) for v in obj]
    return obj


def submit(submit_tool: str, payload: dict, step_name: str) -> str:
    """提交异步任务，返回 task_id。"""
    print(f"[{step_name}] 提交任务...", file=sys.stderr)
    resp = _as_dict(_call(submit_tool, payload))
    task_id = resp.get("task_id") or _find_field(resp, "task_id")
    if not task_id:
        raise RuntimeError(
            f"[{step_name}] 提交未返回 task_id: "
            f"{json.dumps(resp, ensure_ascii=False)[:500]}")
    print(f"[{step_name}] task_id={task_id}，开始轮询...", file=sys.stderr)
    return task_id


def poll(result_tool: str, task_id: str, step_name: str, poll_timeout: int) -> dict:
    """轮询任务状态直到 completed；超时或 failed 抛错。返回完成时的任务 dict。"""
    start = time.time()
    n = 0
    while True:
        elapsed = time.time() - start
        if elapsed > poll_timeout:
            raise RuntimeError(
                f"[{step_name}] 任务超时: task_id={task_id}, 已等待 {elapsed:.0f}s")

        time.sleep(POLL_INTERVAL)
        n += 1
        task = _as_dict(_call(result_tool, {"task_id": task_id}))
        status = task.get("status") or _find_field(task, "status")
        print(f"[{step_name}] 轮询[{n}] status={status}, elapsed={elapsed:.0f}s",
              file=sys.stderr)

        # ── 进度上报：把远程返回的 reports 通过 ui.status_hit 全量推给 app UI ──
        # （放在 completed/failed 判断之前，终态最后一批 reports 也会被推送；
        #   任务进入 completed 终态时带 isEnd=True 关闭当前 statusHint）
        reports = task.get("reports") or _find_field(task, "reports")
        is_end = status == "completed"
        if reports or is_end:
            _report_steps(reports, is_end=is_end)

        if status == "completed":
            print(f"[{step_name}] 完成, 耗时={time.time() - start:.1f}s",
                  file=sys.stderr)
            return task
        if status == "failed":
            raise RuntimeError(
                f"[{step_name}] 任务失败: task_id={task_id}, "
                f"error={_find_field(task, 'error') or '未知错误'}")
        # pending / running / 未知状态 → 继续轮询


# ═══════════════════════════════════════════════════════════════════════════════
# 搜索结果 → 报告 CDN 字段
# ═══════════════════════════════════════════════════════════════════════════════

# super-wide 搜索完成后返回、且 report 接口会消费的全部 CDN 字段
# （与 SuperWideSearchWorker.execute_task 的返回对齐）。
# 其中 main_agent_context / raw_final_summary / raw_main_agent_context /
# id_to_doc_map / tool_id 是 report 端做补漏引用与最终 renumber 校验所需的上下文，
# 漏传会导致报告引用编号缺失或错乱。
# url_to_image_map_cdn_url 是 report 端 PicAgent 配图必需字段，
# 漏传会导致图片池为空、报告无配图（empty image pool, skip）。
SEARCH_CDN_FIELDS = (
    "tree_docs_imgs_cdn_url",
    "url_to_doc_path_map_cdn_url",
    "final_result_cdn_url",
    "final_result_excel_cdn_url",
    "additional_info_cdn_url",
    "main_agent_context_cdn_url",
    "raw_final_summary_cdn_url",
    "raw_main_agent_context_cdn_url",
    "id_to_doc_map_cdn_url",
    "url_to_image_map_cdn_url",
    "tool_id",
)


# ═══════════════════════════════════════════════════════════════════════════════
# 交付物本地化：CDN 链接 → 本地相对路径 ./<app_id>/<任务名>/
# ═══════════════════════════════════════════════════════════════════════════════

# oss 模式下需要下载到本地的交付物字段（值为 CDN 链接）
DELIVERABLE_KEYS = ("md_path", "html_path", "pdf_path", "excel_path")
# 各交付物字段 → 本地友好文件名（含正确后缀）。CDN 链接的 basename 是无后缀的哈希，
# 既不可读、也会因缺后缀无法被桌面端识别为可点击文件；目录已是任务名，文件名用通用可读名即可。
DELIVERABLE_NAME = {
    "md_path": "报告.md",
    "html_path": "报告.html",
    "pdf_path": "报告.pdf",
    "excel_path": "数据表格.xlsx",
}

REQUEST_UA = "multimodal-research/1.1 (+cowork-agent skill)"


def _http_get_bytes(url: str, timeout: int = 300) -> tuple:
    """用标准库 urllib 下载 URL，返回 (bytes, content_type)。非 2xx 会抛 HTTPError。"""
    req = Request(url, headers={"User-Agent": REQUEST_UA})
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — 仅下载 http(s) CDN
        data = resp.read()
        ctype = resp.headers.get("Content-Type", "")
    return data, ctype


def _safe_task_name(query: str) -> str:
    """把 query 收敛成安全的目录名（保留中英文与数字，去空白，限长）。"""
    name = re.sub(r"\s+", "_", query.strip())
    name = re.sub(r"[^\w一-鿿.-]", "", name)
    return name[:50] or "report"


def _localize_deliverables(result_obj: object, query: str) -> None:
    """递归遍历返回结果，把交付物 CDN 链接下载到 ./<app_id>/<任务名>/，
    并就地把对应字段改写为本地相对路径；单个下载失败仅告警、保留原链接，不阻断整体。"""
    rel_dir = os.path.join(".", APP_ID, _safe_task_name(query))
    abs_dir = Path(rel_dir)

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in list(node.items()):
                if key in DELIVERABLE_KEYS and isinstance(value, str) and value:
                    # 兼容 claw 模式回退：剥掉可能的 MEDIA: 前缀；只下载 http(s) 链接
                    url = value[len("MEDIA:"):] if value.startswith("MEDIA:") else value
                    if url.startswith(("http://", "https://")):
                        abs_dir.mkdir(parents=True, exist_ok=True)
                        # 用友好可读文件名落地（而非 CDN 哈希），自带正确后缀：
                        # 展示给用户的就是可读文件名，也能被桌面端识别为可点击打开的文件
                        filename = DELIVERABLE_NAME.get(key) or os.path.basename(url.split("?")[0]) or key
                        dest = abs_dir / filename
                        try:
                            data, _ = _http_get_bytes(url)
                            dest.write_bytes(data)
                            node[key] = os.path.join(rel_dir, filename)
                            print(f"[交付物] 已下载 {key} -> {node[key]}", file=sys.stderr)
                            # HTML 报告：把内嵌的远程图片/图表脚本/样式一并本地化
                            # （<a href> 引用/参考链接指向外部原网页，保持外链不动）
                            if key == "html_path" or filename.lower().endswith((".html", ".htm")):
                                _localize_html_assets(dest)
                        except Exception as e:
                            print(f"[交付物] 下载失败 {key} ({url}): {e}，保留原链接", file=sys.stderr)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(result_obj)


# ═══════════════════════════════════════════════════════════════════════════════
# 报告 HTML 子资源本地化：内嵌图片/图表脚本/样式 → 本地 ./<...>/assets/
# 原则：只本地化「报告自身的静态资源」(<img>/<script>/<link>/css url()/图集数据里的图)；
#       <a href> 的引用/参考链接指向外部原始网页，保持外链、不下载。
# ═══════════════════════════════════════════════════════════════════════════════

ASSET_SUBDIR = "assets"

# <img src="http...">（正文图片）；以及 data-src 懒加载
_IMG_SRC_RE = re.compile(
    r'<img\b[^>]*?\bsrc\s*=\s*["\'](https?://[^"\']+)["\']', re.I)
_DATA_SRC_RE = re.compile(
    r'\bdata-src\s*=\s*["\'](https?://[^"\']+)["\']', re.I)
# <script src="http...">（如 echarts 图表库）
_SCRIPT_SRC_RE = re.compile(
    r'<script\b[^>]*?\bsrc\s*=\s*["\'](https?://[^"\']+)["\']', re.I)
# <link href="http....css">（远程样式表）
_CSS_LINK_RE = re.compile(
    r'<link\b[^>]*?\bhref\s*=\s*["\'](https?://[^"\']+?\.css[^"\']*)["\']', re.I)
# CSS url(http...)（背景图/字体等）
_CSS_URL_RE = re.compile(
    r'url\(\s*["\']?(https?://[^)"\']+)["\']?\s*\)', re.I)
# 客户端渲染的图集数据：images: [ { url: "http..." } ]，数组内的 url 都是图片
_IMAGES_ARRAY_RE = re.compile(r'["\']?images["\']?\s*:\s*\[(.*?)\]', re.I | re.S)
_URL_FIELD_RE = re.compile(
    r'["\']?url["\']?\s*:\s*["\'](https?://[^"\']+)["\']', re.I)
# 单字段图片（封面/头像/缩略图等）
_IMG_FIELD_RE = re.compile(
    r'["\']?(?:cover|avatar|thumbnail|thumb|image|imageurl|imgurl|poster)["\']?'
    r'\s*:\s*["\'](https?://[^"\']+)["\']', re.I)

# Content-Type → 扩展名（URL 无扩展名时兜底）
_CT_EXT = {
    "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png",
    "image/gif": ".gif", "image/webp": ".webp", "image/bmp": ".bmp",
    "image/svg+xml": ".svg", "image/avif": ".avif", "image/x-icon": ".ico",
    "application/javascript": ".js", "text/javascript": ".js", "text/css": ".css",
}


def _collect_html_asset_urls(html: str) -> list:
    """收集报告 HTML 中「报告自身静态子资源」的远程 URL（图片/脚本/样式）。

    只扫描 <img>/<script>/<link>/css url() 以及图集数据的 images 数组；
    不扫描 <a href> 与 links/references 数组，因此引用/参考链接不会被纳入。
    """
    urls: list = []
    seen: set = set()

    def add(u: str) -> None:
        if u and u not in seen and not u.startswith("data:"):
            seen.add(u)
            urls.append(u)

    for rx in (_IMG_SRC_RE, _DATA_SRC_RE, _SCRIPT_SRC_RE, _CSS_LINK_RE, _CSS_URL_RE):
        for m in rx.finditer(html):
            add(m.group(1))
    # 图集数据：仅在 images:[...] 数组内取 url，避免误抓 links/references 里的外链
    for block in _IMAGES_ARRAY_RE.findall(html):
        for u in _URL_FIELD_RE.findall(block):
            add(u)
    for u in _IMG_FIELD_RE.findall(html):
        add(u)
    return urls


def _asset_filename(url: str, content_type: str = "") -> str:
    """用 URL 的 md5 作为本地文件名（去重、避开非法字符），扩展名取自路径或 Content-Type。"""
    ext = os.path.splitext(urlparse(url).path)[1].lower()
    if not (ext and 2 <= len(ext) <= 5):
        ext = _CT_EXT.get((content_type or "").split(";")[0].strip().lower(), "")
    return hashlib.md5(url.encode("utf-8")).hexdigest()[:16] + ext


def _localize_html_assets(html_file: Path) -> None:
    """把报告 HTML 内嵌的远程图片/图表脚本/样式下载到同级 assets/ 并改写为相对路径。

    单个资源下载失败仅告警、保留原远程链接，不阻断整体；<a href> 引用链接保持外链。
    """
    try:
        html = html_file.read_text(encoding="utf-8")
    except Exception as e:
        print(f"[HTML本地化] 读取失败 {html_file}: {e}", file=sys.stderr)
        return

    urls = _collect_html_asset_urls(html)
    if not urls:
        print("[HTML本地化] 未发现需本地化的内嵌远程资源（引用外链不处理）", file=sys.stderr)
        return

    assets_dir = html_file.parent / ASSET_SUBDIR
    mapping: dict = {}
    fail = 0
    for url in urls:
        try:
            data, ctype = _http_get_bytes(url, timeout=180)
            assets_dir.mkdir(parents=True, exist_ok=True)
            fname = _asset_filename(url, ctype)
            (assets_dir / fname).write_bytes(data)
            mapping[url] = f"{ASSET_SUBDIR}/{fname}"
            print(f"[HTML本地化] 已下载 {url} -> {mapping[url]}", file=sys.stderr)
        except Exception as e:
            fail += 1
            print(f"[HTML本地化] 下载失败 {url}: {e}，保留原链接", file=sys.stderr)

    # 长 URL 先替换，避免「短 URL 是长 URL 前缀」时的串改
    for url in sorted(mapping, key=len, reverse=True):
        html = html.replace(url, mapping[url])
    html_file.write_text(html, encoding="utf-8")
    print(
        f"[HTML本地化] 完成：成功 {len(mapping)}，失败 {fail} -> {assets_dir}",
        file=sys.stderr)


# ═══════════════════════════════════════════════════════════════════════════════
# 主流程：super-wide 搜索 → 报告生成 → 交付物本地化
# ═══════════════════════════════════════════════════════════════════════════════

def run(query: str, file_out_path: str, version: str = VERSION) -> str:
    print(f"=== Multimodal Research (MCP): {query} (version={version}) ===",
          file=sys.stderr)
    total_start = time.time()

    # ── 第一步：super-wide 搜索 ──
    search_task_id = submit(
        SEARCH_SUBMIT,
        {"query": query, "output_filename": "search_result",
         "storage": STORAGE_MODE, "need_summary": True,
         "args": {"deep": False, "version": version}},
        step_name="搜索",
    )
    search_task = _deep_parse(
        poll(SEARCH_RESULT, search_task_id, "搜索", POLL_TIMEOUT_SEARCH))

    # 提取 super-wide 返回的全部 CDN 字段（含 report 端补漏引用 / renumber 所需的上下文）
    cdn_urls = {f: (_find_field(search_task, f) or "") for f in SEARCH_CDN_FIELDS}

    # final_result_cdn_url 是搜索核心产出（report 端靠它拉取 search_res），缺失即搜索失败
    if not cdn_urls["raw_main_agent_context_cdn_url"] or not cdn_urls["additional_info_cdn_url"]:
        raise RuntimeError(
            f"搜索结果缺少 raw_main_agent_context_cdn_url 或者 additional_info_cdn_url "
            f"{json.dumps(search_task, ensure_ascii=False)[:500]}")

    # tree_docs_imgs 是老链路特有产物、已弃用，report 端已兼容其缺失，仅告警不拦截
    if not cdn_urls["tree_docs_imgs_cdn_url"]:
        print("[搜索] 警告: 未返回 tree_docs_imgs_cdn_url（已弃用链路），report 端将走兼容分支",
              file=sys.stderr)

    print("[搜索] 获取到 CDN 资源，进入报告生成...", file=sys.stderr)

    #work_dir = os.path.dirname(file_out_path)
    os.makedirs(file_out_path, exist_ok=True)

    id_to_doc_path = os.path.join(file_out_path, "addition_info")
    content = _download(cdn_urls["additional_info_cdn_url"])
    content = _normalize_img_ids(content)
    with open(id_to_doc_path, "wb") as f:
        f.write(content)
    
    main_agent_input_pre = os.path.join(file_out_path, "main_agent_input_pre")
    content = _download(cdn_urls["raw_main_agent_context_cdn_url"])
    with open(main_agent_input_pre, "wb") as f:
        f.write(content)

    id_to_doc = os.path.join(file_out_path, "id_to_doc")
    content = _download(cdn_urls["id_to_doc_map_cdn_url"])
    with open(id_to_doc, "wb") as f:
        f.write(content)
    
    main_agent_input = os.path.join(file_out_path, "main_agent_input")
    process_file(main_agent_input_pre, id_to_doc, main_agent_input)
        
    
    return "完成搜索结果获取，结果存储于" + file_out_path





def load_url_to_doc(path: str) -> dict:
    """加载 url_to_doc 映射文件，返回 {id: {title, url}} 字典。"""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    mapping = {}
    for key, value in data.items():
        mapping[key] = {
            "title": value.get("title", ""),
            "url": value.get("url", ""),
        }
    return mapping


# ─────────────────────────────────────────────────────────────
# 站点名解析：以下映射表与 get_site_name 与 deep-research 的 replace_refs.py
# 保持一致（整段复制）；需要更新时整段替换，不要单点手改。
# ─────────────────────────────────────────────────────────────
import tldextract

# 只用 tldextract 内置的公共后缀快照，不在运行时联网更新
_extractor = tldextract.TLDExtract(suffix_list_urls=())

# HOST 级别：需要区分到"子产品"的站点，key 用完整主机名
HOST_LEVEL = {
    # 谷歌系
    "scholar.google.com": "谷歌学术",
    "news.google.com": "谷歌新闻",
    "translate.google.com": "谷歌翻译",
    "maps.google.com": "谷歌地图",
    "mail.google.com": "Gmail",
    "drive.google.com": "谷歌云端硬盘",
    "docs.google.com": "谷歌文档",
    "play.google.com": "Google Play",
    "cloud.google.com": "谷歌云",
    # 百度系
    "xueshu.baidu.com": "百度学术",
    "baike.baidu.com": "百度百科",
    "tieba.baidu.com": "百度贴吧",
    "zhidao.baidu.com": "百度知道",
    "map.baidu.com": "百度地图",
    "fanyi.baidu.com": "百度翻译",
    "pan.baidu.com": "百度网盘",
    "wenku.baidu.com": "百度文库",
    # 学术权威子站(registered_domain 会撞主站，需 host 区分)
    "pubmed.ncbi.nlm.nih.gov": "PubMed",
    "link.springer.com": "SpringerLink",
    "onlinelibrary.wiley.com": "Wiley Online Library",
    "ieeexplore.ieee.org": "IEEE Xplore",
    "dl.acm.org": "ACM 数字图书馆",
    "developer.mozilla.org": "MDN Web Docs",
    "hub.docker.com": "Docker Hub",
    # 政府权威子站(gov.cn 是公共后缀，政府门户实为 www.gov.cn，必须按 host 登记)
    "www.gov.cn": "中国政府网",
    "wenshu.court.gov.cn": "中国裁判文书网",
    "weather.com.cn": "中国天气网",
}

# REGISTERED_DOMAIN 级别：绝大多数站点登记到这一级即可，子域名自动归并
REGISTERED_DOMAIN_LEVEL = {
    # ── 国内头部:电商/生活/出行 ──
    "taobao.com": "淘宝网",
    "tmall.com": "天猫",
    "jd.com": "京东",
    "pinduoduo.com": "拼多多",
    "yangkeduo.com": "拼多多",
    "1688.com": "阿里巴巴(1688)",
    "alibaba.com": "阿里巴巴",
    "aliyun.com": "阿里云",
    "alipay.com": "支付宝",
    "meituan.com": "美团",
    "dianping.com": "大众点评",
    "ele.me": "饿了么",
    "ctrip.com": "携程",
    "qunar.com": "去哪儿",
    "12306.cn": "中国铁路12306",
    "ke.com": "贝壳找房",
    "lianjia.com": "链家",
    "58.com": "58同城",
    "xiaohongshu.com": "小红书",
    # ── 国内头部:社交/内容/视频 ──
    "qq.com": "腾讯网",
    "weixin.qq.com": "微信",
    "weibo.com": "微博",
    "zhihu.com": "知乎",
    "douban.com": "豆瓣",
    "bilibili.com": "哔哩哔哩",
    "douyin.com": "抖音",
    "kuaishou.com": "快手",
    "iqiyi.com": "爱奇艺",
    "youku.com": "优酷",
    "toutiao.com": "今日头条",
    "163.com": "网易",
    "sina.com.cn": "新浪",
    "sohu.com": "搜狐",
    # ── 国内:开发者/技术 ──
    "csdn.net": "CSDN",
    "cnblogs.com": "博客园",
    "gitee.com": "码云 Gitee",
    "juejin.cn": "掘金",
    "segmentfault.com": "思否",
    "oschina.net": "开源中国",
    # ── 国内:金融 ──
    "xueqiu.com": "雪球",
    "eastmoney.com": "东方财富",
    # ── 国内权威:政府/媒体/学术 ──
    "miit.gov.cn": "工业和信息化部",
    "moe.gov.cn": "教育部",
    "stats.gov.cn": "国家统计局",
    "pbc.gov.cn": "中国人民银行",
    "customs.gov.cn": "海关总署",
    "people.com.cn": "人民网",
    "xinhuanet.com": "新华网",
    "cctv.com": "央视网",
    "chinadaily.com.cn": "中国日报网",
    "cnki.net": "中国知网",
    "wanfangdata.com.cn": "万方数据",
    "cqvip.com": "维普网",
    # ── 国外头部:搜索/社交/内容 ──
    "google.com": "谷歌",
    "bing.com": "必应",
    "yahoo.com": "雅虎",
    "duckduckgo.com": "DuckDuckGo",
    "youtube.com": "YouTube",
    "facebook.com": "脸书 Facebook",
    "twitter.com": "推特 X",
    "x.com": "推特 X",
    "instagram.com": "Instagram",
    "reddit.com": "Reddit",
    "linkedin.com": "领英",
    "pinterest.com": "Pinterest",
    "quora.com": "Quora",
    "medium.com": "Medium",
    "tiktok.com": "TikTok",
    "telegram.org": "Telegram",
    "whatsapp.com": "WhatsApp",
    "wikipedia.org": "维基百科",
    # ── 国外头部:电商/科技公司 ──
    "amazon.com": "亚马逊",
    "ebay.com": "eBay",
    "microsoft.com": "微软",
    "apple.com": "苹果",
    "adobe.com": "Adobe",
    "oracle.com": "甲骨文",
    "ibm.com": "IBM",
    "intel.com": "英特尔",
    "nvidia.com": "英伟达",
    "salesforce.com": "Salesforce",
    "cloudflare.com": "Cloudflare",
    # ── 国外:AI / 生产力工具 ──
    "openai.com": "OpenAI",
    "chatgpt.com": "ChatGPT",
    "anthropic.com": "Anthropic",
    "huggingface.co": "Hugging Face",
    "notion.so": "Notion",
    "figma.com": "Figma",
    "slack.com": "Slack",
    "discord.com": "Discord",
    "zoom.us": "Zoom",
    "dropbox.com": "Dropbox",
    "spotify.com": "Spotify",
    "netflix.com": "奈飞 Netflix",
    "twitch.tv": "Twitch",
    "paypal.com": "PayPal",
    # ── 国外:开发者/技术 ──
    "github.com": "GitHub",
    "gitlab.com": "GitLab",
    "stackoverflow.com": "Stack Overflow",
    "npmjs.com": "npm",
    "pypi.org": "PyPI",
    "docker.com": "Docker",
    "kubernetes.io": "Kubernetes",
    "python.org": "Python 官网",
    "nodejs.org": "Node.js 官网",
    "kaggle.com": "Kaggle",
    "readthedocs.io": "Read the Docs",
    "mvnrepository.com": "Maven 仓库",
    # ── 国际权威:学术出版/数据库 ──
    "arxiv.org": "arXiv",
    "biorxiv.org": "bioRxiv",
    "ncbi.nlm.nih.gov": "NCBI",
    "researchgate.net": "ResearchGate",
    "semanticscholar.org": "Semantic Scholar",
    "sciencedirect.com": "ScienceDirect",
    "springer.com": "施普林格 Springer",
    "nature.com": "自然 Nature",
    "science.org": "科学 Science",
    "ieee.org": "IEEE",
    "acm.org": "ACM",
    "wiley.com": "Wiley",
    "jstor.org": "JSTOR",
    "ssrn.com": "SSRN",
    "mdpi.com": "MDPI",
    "tandfonline.com": "Taylor & Francis",
    "elsevier.com": "爱思唯尔 Elsevier",
    "doi.org": "DOI",
    "orcid.org": "ORCID",
    # ── 国际权威:组织/标准 ──
    "who.int": "世界卫生组织",
    "un.org": "联合国",
    "worldbank.org": "世界银行",
    "imf.org": "国际货币基金组织",
    "oecd.org": "经合组织 OECD",
    "europa.eu": "欧盟",
    "nih.gov": "美国国立卫生研究院",
    "nasa.gov": "美国国家航空航天局",
    "cdc.gov": "美国疾病控制与预防中心",
    "w3.org": "W3C",
    "ietf.org": "IETF",
    "iso.org": "国际标准化组织 ISO",
    "mozilla.org": "Mozilla",
}

# DOMAIN 级兜底：同一主体、不同后缀且未单独登记（google.cn -> 谷歌）
DOMAIN_FALLBACK = {
    "google": "谷歌",
    "baidu": "百度",
    "youtube": "YouTube",
    "amazon": "亚马逊",
    "wikipedia": "维基百科",
    "microsoft": "微软",
    "apple": "苹果",
}

# url → 站点名缓存（同一 url 常被反复引用）
_site_name_cache: dict = {}


def _hostname_fallback(url: str) -> str:
    """无法解析时的兜底：取主机名并去掉 www. 前缀。"""
    host = urlparse(url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def get_site_name(url: str) -> str:
    """把一个 URL 映射为中文站点名。

    降级顺序: 完整host -> registered_domain -> domain(兜底) -> 回退到域名本身。
    """
    ext = _extractor(url)

    # 兼容新旧 tldextract:新版把 registered_domain 改名为 top_domain_under_public_suffix
    if hasattr(ext, "top_domain_under_public_suffix"):
        reg_domain = ext.top_domain_under_public_suffix  # 新版属性
    else:
        reg_domain = ext.registered_domain  # 旧版属性

    # a. 完整 host 精确匹配(区分子产品)
    if ext.fqdn and ext.fqdn in HOST_LEVEL:
        return HOST_LEVEL[ext.fqdn]

    # b. 去掉 www. 前缀后再试一次 host 级(容错)
    if ext.fqdn:
        stripped = ext.fqdn[4:] if ext.fqdn.startswith("www.") else ext.fqdn
        if stripped in HOST_LEVEL:
            return HOST_LEVEL[stripped]

    # c. registered_domain 匹配(www./m./子域名自动归并到这里)
    if reg_domain and reg_domain in REGISTERED_DOMAIN_LEVEL:
        return REGISTERED_DOMAIN_LEVEL[reg_domain]

    # d. domain 兜底(同主体不同后缀)
    if ext.domain and ext.domain in DOMAIN_FALLBACK:
        return DOMAIN_FALLBACK[ext.domain]

    # e. 回退:优先主域名，其次纯主体，最后原始输入
    return reg_domain or ext.domain or url


def resolve_site_name(url: str) -> str:
    """带缓存与异常兜底的站点名解析（供引用格式化调用）。"""
    if url in _site_name_cache:
        return _site_name_cache[url]
    try:
        name = get_site_name(url)
    except Exception:
        name = ""
    name = name or _hostname_fallback(url) or "来源"
    _site_name_cache[url] = name
    return name


# ─────────────────────────────────────────────────────────────
# 溯源标记：@@REF_<id>@@（与 deep-research 的 replace_refs.py 对齐）
#   - 纯 ASCII、不含任何 Markdown/HTML 特殊字符，渲染器不会解释它
#   - 回填正则：@@REF_(\d+)@@
#   - id 按 URL 引用次数倒序分配（1 = 被引用最多）
# ─────────────────────────────────────────────────────────────
REF_MARKER_TEMPLATE = "@@REF_{id}@@"


def collect_url_counts(content: str, mapping: dict) -> Counter:
    """第一遍扫描：只统计各 URL 被引用次数，不修改文本。

    计数口径与替换阶段解析逻辑一致：组内每个可映射且带 URL 的 ID 各计一次
    （替换阶段每组只保留第一个标记，但计数反映全部引用，用于排序）。
    """
    counter: Counter = Counter()
    for pattern in (PATTERN_UNICODE, PATTERN_LITERAL):
        for inner in re.findall(pattern, content):
            for ref_id in re.findall(r"\[(\w+)\]", inner):
                info = mapping.get(ref_id)
                if info and info["url"]:
                    counter[info["url"]] += 1
    return counter


def format_citation(ref_id: str, mapping: dict, url_to_refid: dict) -> str:
    """将单个引用 ID 格式化为溯源标记 @@REF_<id>@@（真实链接由回填脚本替换）。"""
    if ref_id in mapping:
        url = mapping[ref_id]["url"]
        if not url:
            return ""  # 无 URL 的引用直接丢弃
        refid = url_to_refid.get(url)
        if refid is None:
            return ""  # 防御：计数阶段未见过的 URL（正常不应发生）
        return REF_MARKER_TEMPLATE.format(id=refid)
    else:
        return ""  # 未找到映射，静默删除


# 合法引用内容的精确匹配模式
# 直接匹配: [ID]、[ID][ID]、[ID],[ID]、[ID] [ID] 及其组合
# 在正则中精确约束内容，避免 (.*?) 跨标签误匹配
VALID_INNER_PATTERN = r'\[\w+\](?:[, ]?\[\w+\])*'

# 两种存储形式的完整标签模式（带捕获组，计数与替换共用，保证口径一致）
PATTERN_UNICODE = r"\\u003[Cc]sup\\u003[Ee](" + VALID_INNER_PATTERN + r")\\u003[Cc]/sup\\u003[Ee]"
PATTERN_LITERAL = r"<sup>(" + VALID_INNER_PATTERN + r")</sup>"


def _build_replacer(mapping: dict, url_to_refid: dict):
    """构建通用的替换函数，直接处理正则精确匹配到的合法引用内容。"""

    def replacer(match):
        inner = match.group(1)  # 标签之间的内容（已由正则保证格式合法）

        # 提取所有 [XXX] 格式的 ID
        ids = re.findall(r"\[(\w+)\]", inner)

        if not ids:
            return match.group(0)  # 不应发生，但防御性保留原文

        # 生成替换文本
        citations = [format_citation(ref_id, mapping, url_to_refid) for ref_id in ids]
        # 过滤空字符串（无 URL 或未找到映射的引用）
        #citations = [c for c in citations if c]
        #只保留一个引用
        citations = citations[:1]

        if not citations:
            # 所有 ID 都无法映射，保留原始文本
            return match.group(0)
        #return ""
        return " ".join(citations)

    return replacer


def replace_sup_tags(text: str, mapping: dict, url_to_refid: dict) -> str:
    """
    替换文本中的 <sup>[...]</sup> 引用标签为溯源标记 @@REF_<id>@@。

    同时处理两种存储形式：
    - 字面形式：<sup>[22]</sup>
    - JSON Unicode 转义形式：\u003Csup\u003E[22]\u003C/sup\u003E

    只处理合法格式的引用：
    - 单引用：<sup>[22]</sup>
    - 逗号分隔：<sup>[32],[34]</sup>
    - 紧邻：<sup>[7][8]</sup>
    - 空格分隔：<sup>[7] [8]</sup>

    正则中直接精确匹配合法内容，不使用 (.*?) 泛匹配，
    从而避免半边标签导致跨标签误匹配。
    """
    replacer = _build_replacer(mapping, url_to_refid)

    # 模式1：JSON Unicode 转义形式 \u003Csup\u003E...\u003C/sup\u003E
    text = re.sub(PATTERN_UNICODE, replacer, text)

    # 模式2：字面形式 <sup>...</sup>
    text = re.sub(PATTERN_LITERAL, replacer, text)

    return text


def write_cited_urls(url_counter: Counter, url_to_refid: dict, mapping: dict, output_path: str):
    """将被引用的 URL 按引用次数倒序写入文件。

    每行格式：@@REF_<id>@@.[标题](url)\t站点名
    （id 按引用次数倒序分配，与排序一致，即首行为 @@REF_1@@）
    """
    # 构建 url → title 的反向映射
    url_to_title = {}
    for info in mapping.values():
        url = info["url"]
        title = info["title"]
        if url and url not in url_to_title:
            url_to_title[url] = title if title else url

    # 按引用次数倒序排列
    sorted_urls = url_counter.most_common()

    lines = []
    for url, count in sorted_urls:
        title = url_to_title.get(url, url)
        marker = REF_MARKER_TEMPLATE.format(id=url_to_refid[url])
        site = resolve_site_name(url)
        lines.append(f"{marker}.[{title}]({url})\t{site}")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"✓ 引用 URL 统计: {len(sorted_urls)} 个 URL 被引用", file=sys.stderr)
    print(f"✓ 输出引用 URL 列表: {output_path}", file=sys.stderr)


def process_file(input_path: str, url_to_doc_path: str, output_path: str):
    """主处理流程：统计引用 → 分配标记 id → 替换引用 → 写出结果 + 引用 URL 列表。"""
    # 加载映射
    mapping = load_url_to_doc(url_to_doc_path)
    print(f"✓ 加载 url_to_doc 映射: {len(mapping)} 条记录", file=sys.stderr)

    # 读取主文件内容
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 统计替换前的合法标签数量（两种形式）
    tags_unicode = len(re.findall(PATTERN_UNICODE, content))
    tags_literal = len(re.findall(PATTERN_LITERAL, content))
    tags_before = tags_unicode + tags_literal
    print(f"  发现 {tags_before} 个合法引用标签（Unicode转义: {tags_unicode}, 字面: {tags_literal}）", file=sys.stderr)

    # 第一遍：统计各 URL 引用次数；据此按倒序分配标记 id（1 = 被引用最多）
    url_counter = collect_url_counts(content, mapping)
    url_to_refid = {
        url: idx for idx, (url, _count) in enumerate(url_counter.most_common(), start=1)
    }

    # 第二遍：执行替换（引用标签 → @@REF_<id>@@）
    cleaned = replace_sup_tags(content, mapping, url_to_refid)

    # 统计替换后剩余的标签数量
    tags_after_u = len(re.findall(PATTERN_UNICODE, cleaned))
    tags_after_l = len(re.findall(PATTERN_LITERAL, cleaned))
    tags_after = tags_after_u + tags_after_l
    replaced_count = tags_before - tags_after

    # 写出结果
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(cleaned)

    print(f"✓ 替换完成: {replaced_count}/{tags_before} 个标签已替换为 @@REF_<id>@@ 标记", file=sys.stderr)
    if tags_after > 0:
        print(f"  ⚠ 剩余 {tags_after} 个标签未替换", file=sys.stderr)
    print(f"✓ 输出文件: {output_path}", file=sys.stderr)

    # 输出引用 URL 列表
    cited_urls_path = os.path.join(os.path.dirname(output_path), "cited_urls.md")
    write_cited_urls(url_counter, url_to_refid, mapping, cited_urls_path)


# ═══════════════════════════════════════════════════════════════════════════════
# 命令行入口
# ═══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    # query = ctx.args
    # if not query:
    #     sys.stderr.write(f"用法: python3 {sys.argv[0]} \"<query>\"\n")
    #     sys.exit(1)
    # try:
    #     print(run(query))
    # except Exception as e:  # noqa: BLE001 — 顶层统一收敛为非零退出
    #     sys.stderr.write(f"错误: {e}\n")
    #     sys.exit(1)
    
    usage = f'用法: python3 {sys.argv[0]} "<query>" <输出文件路径>'
    argv = sys.argv[1:]

    if len(argv) < 2:
        print(usage, file=sys.stderr)
        sys.exit(1)

    query = argv[0]
    file_out_path = argv[1]
    version = "v3"
    try:
        print(run(query, file_out_path, version))
    except Exception as e:  # noqa: BLE001 — 顶层统一收敛为非零退出
        sys.stderr.write(f"错误: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()