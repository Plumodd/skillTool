"""
Deep Research Skill — 异步提交 + 轮询（两步：搜索 + 报告生成）

将调研查询提交到远程 API 异步执行，轮询任务状态直到完成。
第一步：super-wide 搜索，获取 CDN 资源地址
第二步：使用搜索结果生成图文报告

用法:
    python3 script.py "<query>" <输出文件路径>
    # version: v2
"""

import asyncio
import json
import logging
import os
import re
import sys
import time
from typing import Optional
from qwen_agent_skill_sdk import ctx

import aiohttp

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# 进度上报（走 host 注册的 ui.update IPC tool，替代老链路的 claw_channel.report_steps）
# ═══════════════════════════════════════════════════════════════════════════════

def _report_steps(reports, is_end: bool = False) -> None:
    """把远程任务返回的 reports 进度条目推给 app UI（ui.update）。

    对齐 script_old.py 里 `report_steps(reports)` 的语义，只是底层从 claw_channel
    换成 skill IPC 的 `ctx.call_tool('ui.update', [...])`。

    ui.update 契约：入参是非空 list[str]，每条 >=1 字符，单次最多 20 条。故这里做规整：
      - 非字符串条目序列化成字符串
      - 过滤空串
      - 超过 20 条分片推送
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

    # ui.update 单次最多 20 条，超出按 20 条分片推送
    sm = f"正在搜索"
    try:
        ctx.call_tool("ui.status_hit", {
            "summary": sm,
            "lines": lines,
            "isEnd": is_end,
        })
    except Exception as e:
        print(f"[进度上报] ui.update 失败: {e}", file=sys.stderr)


# ═══════════════════════════════════════════════════════════════════════════════
# API 配置（网关域名固定指向 pre 环境）
# ═══════════════════════════════════════════════════════════════════════════════

API_PATH = os.getenv(
    "DEEP_RESEARCH_API_PATH",
    "/api/v1",
)

# 两步 API 使用不同的 API Key
SEARCH_API_KEY = os.getenv("DEEP_RESEARCH_SEARCH_API_KEY", "")
REPORT_API_KEY = os.getenv("DEEP_RESEARCH_REPORT_API_KEY", "")

# 存储模式：oss=不依赖 claw、产物直接返回 CDN 链接（本地调用默认）；claw=老链路（MEDIA 协议）
STORAGE_MODE = os.getenv("DEEP_RESEARCH_STORAGE", "oss")
# oss 模式必填：业务方标识，写入 X-App-Id 头（如 search / finance / ppt）
APP_ID = os.getenv("DEEP_RESEARCH_APP_ID", "search")


def load_base_domain() -> str:
    """Return the gateway domain for API requests (pre env)."""
    return ""


# 轮询配置
POLL_INTERVAL = int(os.getenv("DEEP_RESEARCH_POLL_INTERVAL", "15"))
POLL_TIMEOUT_SEARCH = int(
    os.getenv("DEEP_RESEARCH_POLL_TIMEOUT_SEARCH", "1800"))
POLL_TIMEOUT_REPORT = int(
    os.getenv("DEEP_RESEARCH_POLL_TIMEOUT_REPORT", "900"))
REQUEST_TIMEOUT = 30
MAX_RETRY = 5


def _build_headers(api_key: str) -> tuple:
    """返回 (api_base_url, headers_dict)

    网关域名固定指向 pre 环境，oss 模式按业务名 X-App-Id 鉴权。
    """
    domain = load_base_domain()
    api_base = f"{domain}{API_PATH}"
    headers = {"X-API-Key": api_key}
    # oss 模式按业务名鉴权（写入 X-App-Id 头）
    if STORAGE_MODE == "oss":
        headers["X-App-Id"] = APP_ID
    # print(f"[API] 使用网关: {api_base}", file=sys.stderr)
    return api_base, headers


async def _download(url: str, timeout: int = 60) -> bytes:
    """异步下载 CDN 资源（带超时 + 失败重试，避免阻塞事件循环）"""
    timeout_cfg = aiohttp.ClientTimeout(total=timeout)
    for attempt in range(3):
        try:
            async with aiohttp.ClientSession(timeout=timeout_cfg) as session:
                async with session.get(url) as resp:
                    return await resp.read()
        except Exception as e:
            print(f"[下载] 失败 (attempt {attempt+1}/3): {url} {e}", file=sys.stderr)
            if attempt == 2:
                raise
            await asyncio.sleep(3)

# ═══════════════════════════════════════════════════════════════════════════════
# 通用异步提交 + 轮询
# ═══════════════════════════════════════════════════════════════════════════════
def _extract_task_id(resp: object):
    """Best-effort task_id extraction from async submit response.

    Tolerant of shapes:
      {"task_id": "..."}                              ← direct
      {"data": {"task_id": "..."}}                    ← single wrap
      {"code":200, "result": "{...task_id...}"}       ← double-encoded (常见网关格式)
      {"code":200, "result": {"task_id": "..."}}      ← single-wrap variant
      JSON-stringified version of any of the above
    """
    if isinstance(resp, dict):
        if isinstance(resp.get("task_id"), str):
            return resp["task_id"]
        for key in ("data", "result"):
            sub = resp.get(key)
            if sub is not None:
                got = _extract_task_id(sub)
                if got:
                    return got
    if isinstance(resp, str):
        try:
            return _extract_task_id(json.loads(resp))
        except (ValueError, TypeError):
            return None
    return None


async def _submit_async_task(
    endpoint: str,
    payload: dict,
    api_base: str,
    headers: dict,
) -> str:
    """提交异步任务，返回 task_id（最多重试3次）"""

    url = f"{api_base}/{endpoint}/async"

    for attempt in range(3):
        try:
            print(
                f"[API] 提交异步任务: {url} (attempt {attempt+1}/3)", file=sys.stderr)
            # body = await _http_request("POST", url, headers, payload)
            # result = json.loads(body)
            body = ctx.mcp.call_tool(
                "mcp__6eskku-yrpad95s0enuqua__submit_task",
                payload,
            )
            if isinstance(body, str):
                result = json.loads(body)

            #task_id = result.get("task_id")
            task_id = _extract_task_id(result)
            if not task_id:
                raise RuntimeError(f"提交任务未返回 task_id: {body[:500]}")
            print(f"[API] 任务已提交, task_id={task_id}", file=sys.stderr)
            return task_id
        except Exception as e:
            print(
                f"[API] 提交任务失败 (attempt {attempt+1}/3): {e}", file=sys.stderr)
            if attempt == 2:
                raise
            await asyncio.sleep(3)


async def _poll_task_status(
    endpoint: str,
    task_id: str,
    api_base: str,
    headers: dict,
    retry_count: int = 0,
    offset: Optional[int] = None,
) -> Optional[dict]:
    """查询任务状态（带重试）"""

    url = f"{api_base}/{endpoint}/task/{task_id}"
    if offset is not None:
        url = f"{url}?offset={offset}"

    try:
        # body = await _http_request("GET", url, headers)
        # result = json.loads(body)
        result = ctx.mcp.call_tool(
            "mcp__6eskku-yrpad95s0enuqua__get_result", {"task_id": task_id})
        # print(f"NXNXNX {result}", file=sys.stderr)
        if isinstance(result, str):
            result = json.loads(result)
        result = result.get("result")
        if isinstance(result, str):
            result = json.loads(result)

        return result
    except json.JSONDecodeError:
        print(
            f"[API] 轮询返回非 JSON (重试 {retry_count + 1}/{MAX_RETRY})", file=sys.stderr)
    except Exception as e:
        print(
            f"[API] 轮询失败: {e} (重试 {retry_count + 1}/{MAX_RETRY})", file=sys.stderr)

    if retry_count < MAX_RETRY - 1:
        await asyncio.sleep(2)
        return await _poll_task_status(
            endpoint, task_id, api_base, headers, retry_count + 1, offset,
        )

    return None


async def _run_async_task(
    step_name: str,
    endpoint: str,
    payload: dict,
    api_key: str,
    poll_timeout: int,
) -> dict:
    """通用：异步提交 + 轮询等待完成

    Returns:
        dict: 任务完成后的结果
    """
    api_base, headers = _build_headers(api_key)

    start_time = time.time()
    print(f"[{step_name}] 提交任务...", file=sys.stderr)

    # 1. 提交异步任务
    task_id = await _submit_async_task(endpoint, payload, api_base, headers)
    print(f"[{step_name}] task_id={task_id}，开始轮询...", file=sys.stderr)

    # 2. 轮询任务状态
    poll_count = 0
    next_offset = None
    while True:
        elapsed = time.time() - start_time
        if elapsed > poll_timeout:
            raise RuntimeError(
                f"[{step_name}] 任务超时: task_id={task_id}, 已等待 {elapsed:.0f}s")

        await asyncio.sleep(POLL_INTERVAL)
        poll_count += 1

        result = await _poll_task_status(
            endpoint, task_id, api_base, headers, offset=next_offset,
        )
        if result is None:
            raise RuntimeError(f"[{step_name}] 轮询失败（重试耗尽）: task_id={task_id}")

        status = result.get("status")
        print(
            f"[{step_name}] 轮询 [{poll_count}] status={status}, elapsed={elapsed:.0f}s", file=sys.stderr)

        # ── 进度上报：把远程返回的 reports 通过 ui.update 推给 app UI ──
        # 任务进入 completed 终态时最后一次上报带 isEnd=True，结束当前 statusHint
        reports = result.get("reports")
        is_end = status == "completed"
        if reports or is_end:
            _report_steps(reports, is_end=is_end)

        if result.get("next_offset") is not None:
            next_offset = result["next_offset"]

        if status == "completed":
            cost = time.time() - start_time
            print(f"[{step_name}] 完成, 耗时={cost:.1f}s", file=sys.stderr)
            return result

        elif status == "failed":
            error = result.get("error", "未知错误")
            raise RuntimeError(
                f"[{step_name}] 任务失败: task_id={task_id}, error={error}")

        elif status in ("pending", "running"):
            continue

        else:
            print(f"[{step_name}] 未知状态: {status}", file=sys.stderr)
            continue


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



# ═══════════════════════════════════════════════════════════════════════════════
# Deep Research 主流程
# ═══════════════════════════════════════════════════════════════════════════════
async def deep_research(query: str, file_out_path: str, version: str) -> str:
    """执行深度研究：搜索 + 报告生成

    Args:
        query: 调研主题或任务描述
        version: 链路版本，v2

    Returns:
        str: 报告生成结果（JSON 字符串）
    """

    print(f"=== Deep Research: {query} (version={version}) ===", file=sys.stderr)
    total_start = time.time()

    # ── 第一步：super-wide 搜索 ──
    # 搜索请求只携带 version，不携带其他链路参数。
    search_args: dict = {"version": version}
    search_payload = {
        "query": query,
        "output_filename": "super_wide_search_result.md",
        "storage": STORAGE_MODE,
        "need_summary": False,
        "args": search_args,
    }

    search_result = await _run_async_task(
        step_name="搜索",
        endpoint="search/super-wide",
        payload=search_payload,
        api_key=SEARCH_API_KEY,
        poll_timeout=POLL_TIMEOUT_SEARCH,
    )

    # 从搜索结果中提取 CDN URL
    # 返回结构: {"status":"completed", "result":{"success":true, "result":{"tree_docs_imgs_cdn_url":...}}}

    search_data = search_result.get("result", {})
    if isinstance(search_data, str):
        search_data = json.loads(search_data)
    # 兼容多层嵌套：优先 result.result，再 result.data，最后 result 本身
    data_all = search_data.get("result", search_data.get("data", search_data))

    if not isinstance(data_all, dict):
        data_all = {}

    # 提取 super-wide 返回的全部 CDN 字段（含 report 端补漏引用 / renumber 所需的上下文）
    data = {f: (data_all.get(f, "") or "") for f in SEARCH_CDN_FIELDS}
    print(f"[搜索] 提取到 CDN 字段: {data}", file=sys.stderr)
    # ── 调试日志：搜索阶段返回数据 ──
    # print(
    #     f"[搜索] 提取到 CDN 字段: {json.dumps(cdn_urls, ensure_ascii=False)}", file=sys.stderr)

    # final_result_cdn_url 是搜索的核心产出（report 端靠它拉取 search_res），
    # 缺失说明搜索本身失败，必须报错拦截。
    if not data["raw_main_agent_context_cdn_url"]:
        raise RuntimeError(
            f"搜索结果缺少 final_result_cdn_url: {json.dumps(data, ensure_ascii=False)[:500]}")

    # tree_docs_imgs 是 super-wide 老链路特有产物，已弃用，上游可能不再下发。
    # report 端已兼容其缺失（自动退回 deep_search / swift_report_v4 分支），
    # 故这里不再强制要求，仅打 warning，避免阻断本可正常兜底的报告生成。
    if not data["raw_main_agent_context_cdn_url"] or not data["id_to_doc_map_cdn_url"]:
        print(
            "[搜索] 警告: 未返回raw_main_agent_context_cdn_url 或者 id_to_doc_map_cdn_url",
            file=sys.stderr)

    print(f"[搜索] 获取到 CDN 资源，进入报告生成...", file=sys.stderr)


    work_dir = os.path.dirname(file_out_path)
    os.makedirs(work_dir, exist_ok=True)


    # ── 下载 subtask_records ──
    # r = requests.get(data["subtask_records_cdn_url"])
    # with open(file_out_path + "_pre", "wb") as f:
    #     f.write(r.content)

    # with open(file_out_path + "_pre", 'r') as fin:
    #     d = json.load(fin)
    # for sub_id in d:
    #     value = d[sub_id]
    #     if "image_map" in value:
    #         del value["image_map"]
    # with open(file_out_path, "w", encoding="utf-8") as f:
    #     json.dump(d, f, ensure_ascii=False, indent=2)

    # ── 下载 id_to_doc ──
    id_to_doc_path = os.path.join(work_dir, "id_to_doc")
    content = await _download(data["id_to_doc_map_cdn_url"])
    with open(id_to_doc_path + "_pre", "wb") as f:
        f.write(content)

    with open(id_to_doc_path + "_pre", 'r', encoding="utf-8") as fin:
        d = json.load(fin)
    for key in d:
        value = d[key]
        if isinstance(value, dict) and "image_map" in value:
            del value["image_map"]
    with open(id_to_doc_path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

    # ── 下载 raw_main_agent_context ──
    main_agent_context_path = os.path.join(work_dir, "main_agent_context")
    content = await _download(data["raw_main_agent_context_cdn_url"])
    with open(main_agent_context_path + "_pre", "wb") as f:
        f.write(content)

    with open(main_agent_context_path + "_pre", 'r', encoding="utf-8") as fin:
        context_list = json.load(fin)
    # main_agent_context 为 list 格式，直接保存
    with open(main_agent_context_path, "w", encoding="utf-8") as f:
        json.dump(context_list, f, ensure_ascii=False, indent=2)
    # # ── 第二步：报告生成 ──
    # report_payload = {"query": query, **cdn_urls}
    # # ── 调试日志：报告生成入参 ──
    # print(
    #     f"[报告生成] 入参: {json.dumps(report_payload, ensure_ascii=False)}", file=sys.stderr)

    # report_result = await _run_async_task(
    #     step_name="报告生成",
    #     endpoint="report",
    #     payload=report_payload,
    #     api_key=REPORT_API_KEY,
    #     poll_timeout=POLL_TIMEOUT_REPORT,
    # )

    # total_cost = time.time() - total_start
    # print(f"=== Deep Research 完成, 总耗时={total_cost:.1f}s ===", file=sys.stderr)
    # add_info = ""
    # if data["final_result_excel_cdn_url"]:
    #     try:
    #         content = await _download(data["final_result_excel_cdn_url"])
    #         with open(work_dir + "/search_result.xlsx", "wb") as f:
    #             f.write(content)
    #     except:
    #         add_info = ", Excel文件不存在"
    # else:
    #     add_info = ", Excel文件不存在"

    return "完成搜索结果获取，结果存储于" + work_dir


# ═══════════════════════════════════════════════════════════════════════════════
# 命令行入口
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    usage = f'用法: python3 {sys.argv[0]} "<query>" <输出文件路径>'
    argv = sys.argv[1:]

    if len(argv) < 2:
        print(usage, file=sys.stderr)
        sys.exit(1)

    query = argv[0]
    file_out_path = argv[1]
    # 多余的位置参数一律静默忽略，保持向后兼容

    version = "v2"
    #result = deep_research(query, file_out_path)
    result = asyncio.run(deep_research(query, file_out_path, version))
    print(result)
    # try:
    #     result = asyncio.run(deep_research(query, file_out_path))
    #     print(result)
    # except Exception as e:
    #     print(f"错误: {e}", file=sys.stderr)
    #     sys.exit(1)