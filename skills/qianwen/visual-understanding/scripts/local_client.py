"""image-understanding 的调用客户端

  - is_url             : 判断是否 HTTP(S) URL
  - upload_local_to_url: 本地图片经 workspace.upload IPC 静默上传拿稳定 CDN URL
  - call_run_mcp       : 经 MCP image-understanding 的异步任务接口做
                         OCR/理解/Caption/VQA (submit_task 提交 → get_result 轮询)

本地图片的上传经 host 的 `workspace.upload` skill IPC 完成(跟内置 WorkspaceTool
共用同一份 uploader/auth/http 链路), 脚本内部直连, 不再绕主 agent 的 LLM tool_use。

异步接口契约(对齐后端 /run/async + /task/{task_id}):
  - submit_task: image_list 以 str([str]) 字符串化数组传入(每项为可下载 URL),
    单次请求的图片数上限由调用方按模式控制(见 image_understanding.py 的
    _chunk_images); 立即返回 task_id。
  - get_result:  传 {"task_id": ...} 查询; 状态流转
    pending → queued → running → completed / failed。
  - result 仅含模式核心字段: ocr→ocr_text, understanding→understanding(纯文字
    文档可能缺失), caption→caption, vqa→vqa。
  - 轮询方式参考 visual-agent: 首查延迟 + 固定间隔 + 总超时 + 连续失败容忍。
"""
from __future__ import annotations

import json
import logging
import sys
import time
from typing import Any, Dict, Iterable, Optional

logger = logging.getLogger(__name__)


def is_url(s: str) -> bool:
    return s.startswith(("http://", "https://"))


def upload_local_to_url(local_path: str) -> str:
    """把本地图片经 host 的 `workspace.upload` IPC 上传到 Workspace, 返回稳定 CDN URL。

    跟内置 WorkspaceTool(LLM 面)共用同一份 uploader/auth/http 链路, 这里走 skill IPC
    直连, 无需主 agent 单独调用 WorkspaceTool。host 侧已按
    resource_uri = material_cdn_url ?? material_url 算好优先级。
    """
    # 延迟导入: host 在 skill 子进程 spawn 时注入 IPC SDK
    from qwen_agent_skill_sdk import ctx

    res = ctx.call_tool("workspace.upload", {"file_path": local_path})
    if not isinstance(res, dict):
        raise RuntimeError(f"workspace.upload 返回非预期结构: {str(res)[:200]}")
    url = res.get("resource_uri") or res.get("material_cdn_url") or res.get("material_url")
    if not url:
        raise RuntimeError(f"workspace.upload 未返回可用 URL: {res}")
    return url


# ───────────────────────────────────────────────
# 图片理解走 MCP (image-understanding 网关: 异步任务)
# MCP id 不变; 旧同步 run 工具已下线, 改为 submit_task / get_result 两个工具。
# ───────────────────────────────────────────────
_IMAGE_UNDERSTANDING_MCP_ID = "jwljyionrc-gw2omr88-ew"
SUBMIT_TOOL = f"mcp__{_IMAGE_UNDERSTANDING_MCP_ID}__submit_task"
GET_RESULT_TOOL = f"mcp__{_IMAGE_UNDERSTANDING_MCP_ID}__get_result"

_ALLOWED_MODES = ("ocr", "understanding", "vqa", "caption")
_FIRST_POLL_DELAY = 5   # 首次查询前等待(秒)
_POLL_INTERVAL = 5      # 轮询间隔(秒)
_MAX_WAIT = 600         # 轮询总超时(秒); 单任务执行上限 300, 排队等待不定
_MAX_CONSECUTIVE_FAILURES = 5  # 连续轮询异常容忍次数(参考 visual-agent)


def _json_loads(value: str) -> Any:
    try:
        return json.loads(value)
    except (json.JSONDecodeError, ValueError, TypeError):
        return value


def _normalize_mcp_response(resp: Any) -> Any:
    """逐层剥开 SDK / MCP / 业务信封, 得到业务对象(参考 visual-agent)。

    兼容形态: 外层 JSON 字符串、content[0].text 包装、{code, message, data}
    信封、多层嵌套字符串等。业务层出现 task_id/status/code/result/error 等
    关键字段即视为到达目标层。
    """
    cur = resp
    for _ in range(12):
        if isinstance(cur, str):
            parsed = _json_loads(cur.strip())
            if parsed is cur:
                return cur
            cur = parsed
            continue

        if isinstance(cur, dict):
            if cur.get("isError") is True:
                raise RuntimeError(f"MCP 工具返回错误: {str(cur.get('content'))[:300]}")

            content = cur.get("content")
            if isinstance(content, list) and content:
                first = content[0]
                if isinstance(first, dict) and isinstance(first.get("text"), str):
                    cur = first["text"]
                    continue
                if isinstance(first, str):
                    cur = first
                    continue

            code = cur.get("code")
            if code is not None and code not in (0, 200):
                message = cur.get("message") or cur.get("detail") or "未知错误"
                raise RuntimeError(f"网关返回错误 (code={code}): {message}")

            # 优先深入 data / result 字段解析嵌套结构; 仅在无法深入时才
            # 回退到当前层的目标键匹配。这避免了外层存在 "result" 等同名
            # key 时过早 return、导致内层 task_id 等字段无法被提取。
            inner = cur.get("data")
            if isinstance(inner, (dict, str)):
                cur = inner
                continue

            # 防穿透守卫: get_result 完成时 status 与 result 是同层兄弟字段,
            # 若当前层已含任务状态字段, 严禁再钻入 result, 否则 status 被丢,
            # poll_task 读不到 completed/failed 会死循环轮询到超时(表现为卡死)。
            if any(key in cur for key in ("task_id", "status", "error")):
                return cur
            inner = cur.get("result")
            if isinstance(inner, (dict, str)):
                cur = inner
                continue

            if any(
                key in cur
                for key in ("task_id", "status", "error", "ocr_text",
                            "understanding", "caption", "vqa")
            ):
                return cur
            return cur

        return cur
    return cur


def _normalize_tool_result(resp: Any) -> Dict[str, Any]:
    value = _normalize_mcp_response(resp)
    if not isinstance(value, dict):
        raise RuntimeError(f"MCP 响应不是对象: {str(value)[:300]}")
    return value


def submit_task(mode: str, query: str, image_urls: Iterable[str]) -> str:
    """提交异步图片理解任务, 返回 task_id。

    image_list 按 MCP 工具 schema 以字符串化数组传入 (str([str])),
    每项需为可下载 URL; 单次请求的图片数上限由调用方按模式分块控制。
    """
    if mode not in _ALLOWED_MODES:
        raise ValueError(f"不支持的 mode: {mode} (可选: {_ALLOWED_MODES})")
    urls = [u for u in image_urls if u and u.strip()]
    if not urls:
        raise ValueError("image_list 为空: 至少需要一张图片")

    # 延迟导入: host 在 skill 子进程 spawn 时注入 MCP SDK
    from qwen_agent_skill_sdk import ctx

    args = {"mode": mode, "query": query, "image_list": str(urls)}
    raw = ctx.mcp.call_tool(SUBMIT_TOOL, args)
    body = _normalize_tool_result(raw)

    task_id = str(body.get("task_id") or "")
    if not task_id:
        raise RuntimeError(f"submit_task 响应缺少 task_id: {str(raw)[:300]}")
    logger.info("任务已提交: task_id=%s status=%s", task_id, body.get("status"))
    return task_id


def _stderr(message: str) -> None:
    """进度日志直打 stderr(参考 visual-agent): 不受日志级别控制,
    避免默认 WARNING 级别下轮询过程完全静默、被误判为卡死。"""
    print(message, file=sys.stderr, flush=True)


def _extract_task_state(body: Dict[str, Any]) -> Dict[str, Any]:
    """容错定位任务状态层: status 应直接在 body, 兜底下探一层 data / result。

    避免剥壳落点差异(状态层被多包一层)导致读不到 status 而死循环轮询。
    返回含 status 的层; 找不到时返回原 body。
    """
    if "status" in body:
        return body
    for key in ("data", "result"):
        inner = body.get(key)
        if isinstance(inner, dict) and "status" in inner:
            return inner
    return body


def poll_task(task_id: str) -> Dict[str, Any]:
    """轮询任务直到 completed / failed / 超时, 返回 result 业务对象。
    支持拿已有 task_id 续询(进程被超时打断后重启时, 由
    image_understanding.py 的任务状态记录传入原 task_id, 不重复提交)。

    轮询方式参考 visual-agent: 首查延迟 + 固定间隔 + 总超时,
    单次查询异常按连续失败计数容忍, 连续失败超限才放弃。
    """
    from qwen_agent_skill_sdk import ctx

    elapsed = 0
    first_poll = True
    consecutive_failures = 0
    last_status_log = 0

    while elapsed < _MAX_WAIT:
        wait_time = _FIRST_POLL_DELAY if first_poll else _POLL_INTERVAL
        first_poll = False
        time.sleep(wait_time)
        elapsed += wait_time

        try:
            raw = ctx.mcp.call_tool(GET_RESULT_TOOL, {"task_id": task_id})
            body = _extract_task_state(_normalize_tool_result(raw))
            consecutive_failures = 0

            status = str(body.get("status") or "")
            if status == "completed":
                result = body.get("result")
                if not isinstance(result, dict):
                    raise RuntimeError(f"任务完成但 result 缺失或非对象: {str(body)[:300]}")
                _stderr(f"✅ 任务完成: {task_id}")
                return result
            if status == "failed":
                raise RuntimeError(f"任务失败: {body.get('error') or '未知错误'}")

            # pending / queued / running → 继续轮询; 每 30s 打一次进度, 避免静默
            if elapsed - last_status_log >= 30:
                _stderr(f"[progress] 任务仍在处理中（status={status or 'unknown'}，已等待 {elapsed}s）")
                last_status_log = elapsed
        except Exception as exc:  # noqa: BLE001 对齐 visual-agent: 宽容一切瞬时异常, 仅任务级失败立即抛出
            # 任务级失败(网关报错 / failed): 重试无意义, 直接抛出
            if "任务失败" in str(exc):
                raise
            consecutive_failures += 1
            logger.warning("轮询异常 (%d/%d): %s", consecutive_failures, _MAX_CONSECUTIVE_FAILURES, exc)
            if consecutive_failures >= _MAX_CONSECUTIVE_FAILURES:
                raise RuntimeError(f"连续 {_MAX_CONSECUTIVE_FAILURES} 次轮询失败, 放弃") from exc

    raise TimeoutError(f"任务轮询超时: {task_id} (超过 {_MAX_WAIT}s)")


def query_task_once(task_id: str) -> Dict[str, Any]:
    """单次查询任务状态(不轮询), 返回含 status 的状态层。
    用于续询前探测旧任务是否已 completed / 仍在处理。
    """
    from qwen_agent_skill_sdk import ctx

    raw = ctx.mcp.call_tool(GET_RESULT_TOOL, {"task_id": task_id})
    return _extract_task_state(_normalize_tool_result(raw))


# ───────────────────────────────────────────────
# 对外兼容入口: 同步调用方(如 image_understanding.py)无需感知异步改造
# ───────────────────────────────────────────────
_MODE_TEXT_KEYS = {
    "ocr": ("ocr_text",),
    "understanding": ("understanding",),
    "caption": ("caption",),
    "vqa": ("vqa",),
}


def result_to_legacy(result: Dict[str, Any], mode: str) -> Dict[str, Any]:
    """把异步 result(仅模式核心字段)映射回旧 run 接口的业务对象形态。

    旧形态: {success, output_content(JSON 字符串), error_msg}。
    understanding 缺失属预期(模型判定纯文字文档无语义解读价值), 不算失败。
    """
    output = {"mode": mode}
    for key in _MODE_TEXT_KEYS.get(mode, ()):
        if result.get(key):
            output[key] = result[key]
    has_content = any(result.get(k) for k in _MODE_TEXT_KEYS.get(mode, ()))
    return {
        "success": bool(has_content),
        "output_content": json.dumps(output, ensure_ascii=False),
        "error_msg": "" if has_content else f"任务完成但无输出内容: {str(result)[:200]}",
    }


def call_run_mcp(mode: str, query: str, files: Iterable[str]) -> Dict[str, Any]:
    """经 MCP image-understanding 异步任务接口做 OCR/理解, 返回旧格式业务对象。

    内部流程: submit_task 提交 → poll_task 轮询 → result 映射。
    files 为可下载 URL 列表(本地路径需先经 upload_local_to_url 上传)。
    返回 dict 包含 success / output_content / error_msg, 与旧同步 run 工具一致。
    """
    try:
        task_id = submit_task(mode, query, files)
        result = poll_task(task_id)
        return result_to_legacy(result, mode)
    except (RuntimeError, TimeoutError, ValueError) as exc:
        return {"success": False, "output_content": "", "error_msg": str(exc)}
