#!/usr/bin/env python3
"""Image TransOffice runner: call scanner MCP to convert an uploaded image URL to Word/Excel/PDF."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import ssl
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlparse, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener


def _force_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_force_utf8_stdio()


def _add_skill_sdk_paths() -> None:
    current = Path(__file__).resolve()
    for parent in current.parents:
        for candidate in (
            parent / "packages" / "skill-sdks",
            parent / "node_modules" / "@ali" / "qwen-agent-skill-sdk",
            parent / "resources" / "node_modules" / "@ali" / "qwen-agent-skill-sdk",
        ):
            if (candidate / "qwen_agent_skill_sdk.py").is_file():
                candidate_path = str(candidate)
                if candidate_path not in sys.path:
                    sys.path.insert(0, candidate_path)


def _require_ctx():
    _add_skill_sdk_paths()
    try:
        from qwen_agent_skill_sdk import ctx
    except ModuleNotFoundError as exc:
        raise RuntimeError("未找到 qwen_agent_skill_sdk；请确认通过宿主 skill runtime 执行脚本，或已同步 SDK 资源。") from exc
    except RuntimeError as exc:
        raise RuntimeError("qwen_agent_skill_sdk 已找到，但当前进程缺少宿主 skill runtime 环境变量，不能裸 Bash 调用 MCP。") from exc
    return ctx

MCP_SERVER_ID = "4sx14vdhruko8vzijwab1q"
MCP_TOOL_NAME = f"mcp__{MCP_SERVER_ID}__handle"
DEFAULT_TIMEOUT = 120
DOWNLOAD_CHUNK_SIZE = 256 * 1024
SSL_CONTEXT = ssl.create_default_context()
DOWNLOAD_OPENER = build_opener(HTTPSHandler(context=SSL_CONTEXT), HTTPRedirectHandler)

TARGET_TO_ABILITY = {
    "word": "trans2Word",
    "doc": "trans2Word",
    "docx": "trans2Word",
    "excel": "trans2Excel",
    "xls": "trans2Excel",
    "xlsx": "trans2Excel",
    "pdf": "trans2Pdf",
}

ABILITY_TO_EXTENSION = {
    "trans2Word": ".docx",
    "trans2Excel": ".xlsx",
    "trans2Pdf": ".pdf",
}

ABILITY_TO_FORMAT = {
    "trans2Word": "word",
    "trans2Excel": "excel",
    "trans2Pdf": "pdf",
}


def stderr(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def strip_wrapping_quotes(value: str) -> str:
    stripped = str(value).strip()
    while len(stripped) >= 2 and stripped[0] == stripped[-1] and stripped[0] in ("'", '"'):
        stripped = stripped[1:-1].strip()
    return stripped


def is_http_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def quote_url_for_request(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        return url
    path = quote(parts.path, safe="/%:@!$&'()*+,;=")
    query = quote(parts.query, safe="=&%/:;+?,@-._~!$'()*[]")
    fragment = quote(parts.fragment, safe="=&%/:;+?,@-._~!$'()*[]") if parts.fragment else ""
    return urlunsplit((parts.scheme, parts.netloc, path, query, fragment))


def infer_file_format(path_or_url: str, fallback: str = "jpg") -> str:
    target_path = urlparse(path_or_url).path if is_http_url(path_or_url) else path_or_url
    suffix = Path(unquote(target_path)).suffix.lower().lstrip(".")
    if suffix == "jpeg":
        return "jpg"
    if suffix in {"jpg", "png", "webp", "gif", "bmp", "tiff", "tif"}:
        return suffix
    return fallback


_UPLOAD_URL_KEYS = ("material_cdn_url", "material_url", "cdn_url", "download_url", "oss_url", "resource_uri", "url")


def _find_upload_url(value: Any) -> str:
    """从 workspace.upload 响应中按优先级提取第一个可用的 HTTP(S) URL。"""
    if isinstance(value, dict):
        for key in _UPLOAD_URL_KEYS:
            candidate = value.get(key)
            if isinstance(candidate, str):
                candidate = candidate.strip()
                if is_http_url(candidate):
                    stderr(f"[debug] selected workspace upload URL field: {key}")
                    return candidate
        for key in ("data", "result", "resource", "resources", "file", "files"):
            found = _find_upload_url(value.get(key))
            if found:
                return found
    if isinstance(value, list):
        for item in value:
            found = _find_upload_url(item)
            if found:
                return found
    if isinstance(value, str):
        parsed = parse_json_string(value.strip())
        if parsed is not value:
            return _find_upload_url(parsed)
    return ""


def _upload_local_to_workspace(local_path: str) -> str:
    """上传本地图片到 workspace，返回 CDN URL（严禁 urldecode）。"""
    expanded = os.path.abspath(os.path.expanduser(local_path))
    if not os.path.isfile(expanded):
        raise RuntimeError(f"本地图片不存在: {local_path}")
    if os.path.getsize(expanded) <= 0:
        raise RuntimeError(f"本地图片为空: {expanded}")
    stderr(f"📤 通过 workspace.upload 上传本地图片: {expanded}")
    ctx = _require_ctx()
    call_tool = getattr(ctx, "call_tool", None)
    invoke = getattr(ctx, "invoke", None)
    if callable(call_tool):
        resp = call_tool("workspace.upload", {"file_path": expanded})
    elif callable(invoke):
        resp = invoke("workspace.upload", {"file_path": expanded})
    else:
        raise RuntimeError("当前 SDK 既不支持 ctx.call_tool 也不支持 ctx.invoke；请同步 SDK 后重试。")
    upload_url = _find_upload_url(resp)
    if not upload_url:
        raise RuntimeError(f"workspace.upload 响应缺少可访问 URL: {resp}")
    stderr(f"✅ 本地图片已上传: {upload_url}")
    return upload_url


def _resolve_image_input(image_arg: str) -> str:
    """解析 --image 参数：HTTP(S) URL 直接返回，本地路径上传后返回 CDN URL。"""
    value = strip_wrapping_quotes(image_arg)
    if not value:
        raise RuntimeError("--image 不能为空")
    if is_http_url(value):
        return value
    return _upload_local_to_workspace(value)


def _is_complete_image_input(value: str) -> bool:
    candidate = strip_wrapping_quotes(value)
    if not candidate:
        return False
    if is_http_url(candidate):
        return True
    return os.path.isfile(os.path.abspath(os.path.expanduser(candidate)))


def normalize_image_arg(image_arg: Any) -> str:
    if isinstance(image_arg, list):
        parts = [strip_wrapping_quotes(part) for part in image_arg if strip_wrapping_quotes(part)]
        complete_inputs = [part for part in parts if _is_complete_image_input(part)]
        if len(complete_inputs) > 1 and len(complete_inputs) == len(parts):
            raise RuntimeError("一次只支持单张图片；检测到多个 --image 输入，请按顺序多次调用脚本，不要并发。")
        return strip_wrapping_quotes(" ".join(parts))
    return strip_wrapping_quotes(str(image_arg))


def parse_json_string(value: str) -> Any:
    try:
        return json.loads(value.strip())
    except (json.JSONDecodeError, ValueError):
        return value


def normalize_mcp_response(response: Any) -> Any:
    current = response
    for _iteration in range(16):
        if isinstance(current, str):
            parsed = parse_json_string(current)
            if parsed is current:
                return current
            current = parsed
            continue

        if isinstance(current, dict):
            if current.get("isError") is True:
                raise RuntimeError(f"MCP 工具返回错误: {current.get('content')}")

            content = current.get("content")
            if isinstance(content, list) and content:
                first_content = content[0]
                if isinstance(first_content, dict) and isinstance(first_content.get("text"), str):
                    current = first_content["text"]
                    continue
                if isinstance(first_content, str):
                    current = first_content
                    continue

            if current.get("jsonrpc") == "2.0" and "result" in current:
                current = current["result"]
                continue

            if current.get("code") == 200 and "result" in current:
                current = current["result"]
                continue

            if current.get("msg") == "success" and "result" in current and len(current) <= 3:
                current = current["result"]
                continue

            return current

        return current
    return current


def parse_nested_json(value: Any) -> Any:
    if isinstance(value, str):
        parsed = parse_json_string(value)
        if parsed is value:
            return value
        return parse_nested_json(parsed)
    if isinstance(value, list):
        return [parse_nested_json(item) for item in value]
    if isinstance(value, dict):
        return {key: parse_nested_json(item) for key, item in value.items()}
    return value


def find_scanner_response(value: Any) -> Dict[str, Any]:
    parsed = parse_nested_json(value)
    if isinstance(parsed, dict):
        if "code" in parsed and "data" in parsed:
            return parsed
        if parsed.get("success") is not None and "result" in parsed:
            return {"code": 0, "message": "success", "data": parsed}
        if "url" in parsed and parsed.get("success") is True:
            return {"code": 0, "message": "success", "data": {"success": True, "result": {"type": "file", "resources": [parsed]}}}
        for key in ("data", "result"):
            child = parsed.get(key)
            if child is not None and child is not parsed:
                try:
                    return find_scanner_response(child)
                except RuntimeError:
                    pass
    raise RuntimeError(f"无法识别 scanner 响应结构: {short_repr(parsed)}")


def short_repr(value: Any, limit: int = 800) -> str:
    text = repr(value)
    return text if len(text) <= limit else text[:limit] + f"...<{len(text) - limit} chars trimmed>"


def first_resource(resources: Iterable[Any]) -> Dict[str, Any]:
    for resource in resources:
        if isinstance(resource, dict) and isinstance(resource.get("url"), str) and resource.get("url"):
            return resource
    return {}


def parse_scanner_output(target_format: str, ability: str, response: Any) -> Dict[str, Any]:
    api_response = find_scanner_response(response)
    code = api_response.get("code")
    if code not in (0, "0"):
        return {
            "success": False,
            "target_format": target_format,
            "ability": ability,
            "error": api_response.get("message") or f"scanner 返回错误 code={code}",
        }

    data = api_response.get("data")
    if not isinstance(data, dict):
        return {
            "success": False,
            "target_format": target_format,
            "ability": ability,
            "error": f"scanner 响应缺少 data 对象: {short_repr(api_response)}",
        }

    if data.get("success") is not True:
        error = data.get("error") or data.get("error_message") or data.get("message") or api_response.get("message") or "scanner 处理失败"
        return {
            "success": False,
            "target_format": target_format,
            "ability": ability,
            "error": str(error),
        }

    result = data.get("result") if isinstance(data.get("result"), dict) else {}
    resources = result.get("resources") if isinstance(result.get("resources"), list) else []
    resource = first_resource(resources)
    if not resource:
        return {
            "success": False,
            "target_format": target_format,
            "ability": ability,
            "error": f"scanner 成功响应中未找到文件 URL: {short_repr(data)}",
        }

    output_format = str(resource.get("format") or ABILITY_TO_FORMAT.get(ability) or target_format)
    return {
        "success": True,
        "target_format": target_format,
        "ability": ability,
        "format": output_format,
        "url": resource.get("url"),
        "file_name": resource.get("file_name") or "",
        "file_size": resource.get("file_size") or 0,
        "cost_ms": data.get("cost_ms"),
        "raw_status": result.get("status"),
        "resources": resources,
    }


def build_payload(image_url: str, ability: str, file_format: str, timeout: int) -> Dict[str, str]:
    return {
        "image_url": image_url,
        "ability": ability,
        "file_format": file_format,
        "timeout": str(timeout),
    }


def call_scanner(image_url: str, ability: str, file_format: str, timeout: int) -> Any:
    payload = build_payload(image_url, ability, file_format, timeout)
    stderr("🚀 通过 scanner MCP 提交图片转文档请求...")
    stderr(f"   ability={ability}, file_format={file_format}, timeout={timeout}s")
    response = _require_ctx().mcp.call_tool(MCP_TOOL_NAME, payload)
    return normalize_mcp_response(response)


RESULT_BASENAME = "文档转换结果"
# 匹配交付物文件名去扩展名后的 stem：`文档转换结果`（首个）或 `文档转换结果12`（累加序号）。
_RESULT_INDEX_RE = re.compile(rf"^{re.escape(RESULT_BASENAME)}(\d*)$")
_ILLEGAL_NAME_CHARS = set('\\/:*?"<>|')
DEFAULT_TASK_DIR = RESULT_BASENAME
# 交付物统一落在 transoffice/ 父目录下，目录名带毫秒时间戳 + uuid 后缀，避免跨任务重名混放。
OUTPUT_PARENT_DIR = "transoffice"
_UNIQUE_DIR_RE = re.compile(r"^.+_\d{13}_[0-9a-f]{6}$")


def sanitize_task_dir(task_name: str, fallback: str = DEFAULT_TASK_DIR) -> str:
    """把任务名收敛成安全的单层目录名：去引号、替换非法字符与路径分隔、去掉首尾点/空白。"""
    cleaned = strip_wrapping_quotes(task_name or "")
    cleaned = "".join("_" if (char in _ILLEGAL_NAME_CHARS or ord(char) < 32) else char for char in cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".").strip()
    if not cleaned or cleaned in (".", ".."):
        return fallback
    return cleaned[:120]


def _session_seed() -> str:
    """从宿主注入的会话级 IPC token 推导目录种子：同一 session 内稳定、跨 session 唯一。

    只落 SHA1 短哈希，不把原始 token 写进路径；env 缺失（如本地裸跑）时返回空串走回退。
    """
    token = os.environ.get("QWEN_SKILL_IPC_TOKEN", "")
    if not token:
        return ""
    return hashlib.sha1(token.encode("utf-8")).hexdigest()[:6]


def resolve_output_dir(task_name: str) -> str:
    """解析交付物目录，保证不与历史任务目录重名混放：

    1. 会话种子可用时 → transoffice/<任务名>_<会话哈希6位>；同 session + 同任务名的多次
       脚本运行天然落同一目录，调用方无需传回目录名；跨 session 同名任务互不碰撞。
    2. 种子不可用时回退 → transoffice/<任务名>_<毫秒时间戳>_<uuid前6位>；批量归档靠
       调用方把首张产物目录名（已带唯一后缀且目录存在）原样传回 --task-name 精确复用。
    """
    task_dir = sanitize_task_dir(task_name)
    reuse_dir = os.path.abspath(os.path.join(".", OUTPUT_PARENT_DIR, task_dir))
    if _UNIQUE_DIR_RE.match(task_dir) and os.path.isdir(reuse_dir):
        return reuse_dir
    seed = _session_seed()
    if seed:
        # 调用方把已带本会话种子的目录名传回时直接复用，避免重复追加后缀。
        if task_dir.endswith("_" + seed):
            return reuse_dir
        return os.path.abspath(os.path.join(".", OUTPUT_PARENT_DIR, "%s_%s" % (task_dir, seed)))
    unique_name = "%s_%d_%s" % (task_dir, int(time.time() * 1000), uuid.uuid4().hex[:6])
    return os.path.abspath(os.path.join(".", OUTPUT_PARENT_DIR, unique_name))


def resolve_extension(ability: str, resource_format: str) -> str:
    if resource_format:
        normalized = resource_format.lower().lstrip(".")
        if normalized in ("doc", "docx"):
            return ".docx"
        if normalized in ("xls", "xlsx"):
            return ".xlsx"
        if normalized == "pdf":
            return ".pdf"
    return ABILITY_TO_EXTENSION.get(ability, "")


def next_result_filename(output_dir: str, extension: str) -> str:
    """同一任务目录内的交付物命名：首个用 `文档转换结果`，之后按 `文档转换结果1`、`文档转换结果2`… 累加。"""
    try:
        existing = os.listdir(output_dir)
    except OSError:
        existing = []
    has_base = False
    max_index = 0
    for name in existing:
        match = _RESULT_INDEX_RE.match(Path(name).stem)
        if not match:
            continue
        suffix = match.group(1)
        if suffix == "":
            has_base = True
        else:
            max_index = max(max_index, int(suffix))
    if not has_base and max_index == 0:
        filename = f"{RESULT_BASENAME}{extension}"
        if not os.path.exists(os.path.join(output_dir, filename)):
            return filename
        index = 1
    else:
        index = max_index + 1
    filename = f"{RESULT_BASENAME}{index}{extension}"
    while os.path.exists(os.path.join(output_dir, filename)):
        index += 1
        filename = f"{RESULT_BASENAME}{index}{extension}"
    return filename


def sanitize_result_basename(name: str) -> str:
    """把调用方给的交付物名收敛成安全的文件基名（不含扩展名）；无效时返回空串以回退默认命名。"""
    cleaned = strip_wrapping_quotes(name or "")
    cleaned = "".join("_" if (char in _ILLEGAL_NAME_CHARS or ord(char) < 32) else char for char in cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".").strip()
    if not cleaned or cleaned in (".", ".."):
        return ""
    return cleaned[:120]


def named_result_filename(output_dir: str, base: str, extension: str) -> str:
    """用给定基名命名交付物；同目录内已存在同名时按 `名字_1`、`名字_2`… 追加，避免覆盖。"""
    candidate = f"{base}{extension}"
    if not os.path.exists(os.path.join(output_dir, candidate)):
        return candidate
    index = 1
    candidate = f"{base}_{index}{extension}"
    while os.path.exists(os.path.join(output_dir, candidate)):
        index += 1
        candidate = f"{base}_{index}{extension}"
    return candidate


def download_file(url: str, output_dir: str, filename: str, timeout: int) -> str:
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.abspath(os.path.join(output_dir, filename))
    request = Request(quote_url_for_request(url), method="GET")
    try:
        with DOWNLOAD_OPENER.open(request, timeout=timeout) as response, open(output_path, "wb") as output_file:
            while True:
                chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                output_file.write(chunk)
    except (HTTPError, URLError, OSError) as exc:
        raise RuntimeError(f"下载结果文件失败: {exc}") from exc

    if not os.path.isfile(output_path) or os.path.getsize(output_path) <= 0:
        raise RuntimeError("下载结果文件为空")
    return output_path


def download_result(output: Dict[str, Any], timeout: int, task_name: str = "", result_name: str = "") -> Dict[str, Any]:
    if not output.get("success"):
        return output

    url = str(output.get("url") or "")
    if not is_http_url(url):
        output["download_error"] = "结果 URL 不是 http(s) 地址"
        return output

    ability = str(output.get("ability") or "transoffice")
    output_dir = resolve_output_dir(task_name)
    output["output_dir"] = output_dir
    resource_format = str(output.get("format") or "")
    extension = resolve_extension(ability, resource_format)
    # 优先用调用方给的有意义文件名；无有效名时回退到 `文档转换结果N` 顺序累加。
    base = sanitize_result_basename(result_name)
    filename = named_result_filename(output_dir, base, extension) if base else next_result_filename(output_dir, extension)

    stderr(f"📥 下载转换结果到 {output_dir}/")
    try:
        local_path = download_file(url, output_dir, filename, timeout)
        output["local_path"] = local_path
        stderr(f"✅ 已下载: {local_path}")
    except RuntimeError as exc:
        output["download_error"] = str(exc)
        stderr(f"⚠️ {exc}")
    return output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Image TransOffice — 图片转 Word/Excel/PDF")
    parser.add_argument("--image", required=True, nargs="+", help="待转换图片：本地绝对路径或可公网访问的 HTTP(S) URL。本地路径由脚本自动上传到 workspace，无需手动处理。")
    parser.add_argument("--target-format", required=True, choices=sorted(TARGET_TO_ABILITY), help="目标格式：word/doc/docx/excel/xls/xlsx/pdf。")
    parser.add_argument("--task-name", default="", help="本次任务名称，作为交付物目录名前缀，脚本会自动追加会话级唯一后缀防重名；同一批图片传相同任务名即可落到同一目录，实际目录以输出的 output_dir 为准。")
    parser.add_argument("--result-name", default="", help="交付物文件基名（不含扩展名）。你按图片内容/文档标题起一个简洁有意义的名字，如'信号旁通审核表'；省略时回退为'文档转换结果'并按序号累加。")
    parser.add_argument("--file-format", default="", help="输入图片格式；默认按 URL 后缀推断，无法推断时使用 jpg。")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="scanner 处理与结果下载超时时间，默认 120 秒。")
    return parser.parse_args()


def validate_inputs(args: argparse.Namespace) -> Tuple[str, str, str, int, str, str]:
    image_input = normalize_image_arg(args.image)
    target_format = args.target_format.strip().lower()
    ability = TARGET_TO_ABILITY[target_format]
    timeout = max(1, int(args.timeout))
    # file_format 优先按原始输入（路径/URL）推断；CDN URL 可能不含图片扩展名，须在上传前推断
    file_format = args.file_format.strip().lower().lstrip(".") or infer_file_format(image_input)
    task_name = str(getattr(args, "task_name", "") or "")
    image_url = _resolve_image_input(image_input)
    return image_url, target_format, ability, timeout if timeout else DEFAULT_TIMEOUT, file_format, task_name


def main() -> None:
    args = parse_args()
    try:
        image_url, target_format, ability, timeout, file_format, task_name = validate_inputs(args)
        scanner_response = call_scanner(image_url, ability, file_format, timeout)
        output = parse_scanner_output(target_format, ability, scanner_response)
        output = download_result(output, timeout, task_name, getattr(args, "result_name", ""))
        print(json.dumps(output, ensure_ascii=False, indent=2))
        local_path = output.get("local_path")
        if isinstance(local_path, str) and os.path.isabs(local_path):
            print(local_path)
        if not output.get("success"):
            sys.exit(1)
    except Exception as exc:
        output = {"success": False, "error": str(exc)}
        print(json.dumps(output, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
