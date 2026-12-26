#!/usr/bin/env python3
"""
Doc Image Scan — scanner MCP 版文档图片扫描增强脚本。

通过 scanner MCP 的 handle 工具处理图片，支持 14 种图片类能力（含 scanFile 扫描文件）。
支持本地图片路径或 http(s) URL；本地图片由脚本内部调用 workspace.upload 上传，无需外部工具。

用法:
    python3 run_scan.py --ability imageHdEnhance --image /path/to/photo.jpg --name 画质增强结果
    python3 run_scan.py --ability scanFile --image https://example.com/doc-photo.png --name 扫描件

stdout 输出 JSON:
    成功: {"success": true, "ability": "...", "result_type": "image", "resources": [...]}
    失败: {"success": false, "ability": "...", "error": "..."}
"""

from __future__ import annotations

import argparse
import base64
import binascii
import difflib
import json
import mimetypes
import os
import ssl
import sys
import tempfile
import time
import unicodedata
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, unquote_to_bytes, urlparse, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener, url2pathname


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

from qwen_agent_skill_sdk import ctx

# scanner MCP：/v1/api/mcp/4sx14vdhruko8vzijwab1q/mcp，工具名 handle。
MCP_SERVER_ID = "4sx14vdhruko8vzijwab1q"
MCP_TOOL_NAME = f"mcp__{MCP_SERVER_ID}__handle"
DEFAULT_TIMEOUT = 120
DOWNLOAD_CHUNK_SIZE = 256 * 1024
SSL_CONTEXT = ssl.create_default_context()
DOWNLOAD_OPENER = build_opener(HTTPSHandler(context=SSL_CONTEXT), HTTPRedirectHandler)

DATA_URL_PREFIX = "data:"
MAX_DATA_URL_IMAGE_BYTES = 25 * 1024 * 1024

# 支持的图片类 ability，所有能力均使用 image_url 入参。
IMAGE_ABILITIES = {
    "scanFile",              # 扫描文件/图像去阴影
    "sketchDrafting",        # 素描速写
    "extractLineart",        # 提取线稿
    "removeBackgroundColor", # 图像去底色
    "examEnhance",           # 试卷增强
    "imageHdEnhance",        # 画质增强
    "certificateEnhance",    # 证件增强
    "cropRotateRectify",     # 裁剪矫正
    "removeScreenPattern",   # 去摩尔纹
    "scanContract",          # 合同整理
    "removeHandwriting",     # 去手写
    "removeWatermark",       # 去水印
}
ALL_ABILITIES = set(IMAGE_ABILITIES)


def stderr(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def is_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def is_file_url(value: str) -> bool:
    return value.startswith("file://")


def is_data_url(value: str) -> bool:
    return value.startswith(DATA_URL_PREFIX)


def strip_wrapping_quotes(value: str) -> str:
    stripped = str(value).strip()
    while len(stripped) >= 2 and stripped[0] == stripped[-1] and stripped[0] in ("'", '"'):
        stripped = stripped[1:-1].strip()
    return stripped


def file_url_to_local_path(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "file":
        return value
    if parsed.netloc and parsed.netloc.lower() != "localhost":
        raise RuntimeError(f"不支持远程 file URL: {value}")
    return url2pathname(parsed.path)


def data_url_media_type(value: str) -> str:
    header = value.partition(",")[0]
    if not header.lower().startswith(DATA_URL_PREFIX):
        return "application/octet-stream"
    metadata = header[len(DATA_URL_PREFIX):]
    for item in metadata.split(";"):
        normalized = item.strip().lower()
        if "/" in normalized:
            return normalized
    return "application/octet-stream"


def infer_format_from_media_type(media_type: str, fallback: str = "jpg") -> str:
    suffix = (mimetypes.guess_extension(media_type.split(";", 1)[0].lower()) or "").lstrip(".").lower()
    if suffix in {"jpe", "jpeg"}:
        return "jpg"
    if suffix in {"jpg", "png", "webp", "gif", "bmp", "tiff", "tif"}:
        return suffix
    return fallback


def infer_file_format(path_or_url: str, fallback: str = "jpg") -> str:
    value = strip_wrapping_quotes(path_or_url)
    if is_data_url(value):
        return infer_format_from_media_type(data_url_media_type(value), fallback)
    target_path = file_url_to_local_path(value) if is_file_url(value) else urlparse(value).path if is_url(value) else value
    suffix = Path(unquote(target_path)).suffix.lower().lstrip(".")
    if suffix == "jpeg":
        return "jpg"
    if suffix in {"jpg", "png", "webp", "gif", "bmp", "tiff", "tif"}:
        return suffix
    return fallback


def local_path_candidates(local_path: str) -> list[str]:
    value = strip_wrapping_quotes(local_path)
    if is_file_url(value):
        value = file_url_to_local_path(value)

    raw_candidates = [value]
    if "%" in value:
        decoded = unquote(value)
        if decoded != value:
            raw_candidates.append(decoded)

    candidates = []
    for raw in raw_candidates:
        expanded = os.path.abspath(os.path.expanduser(raw))
        for candidate in (
            expanded,
            unicodedata.normalize("NFC", expanded),
            unicodedata.normalize("NFD", expanded),
        ):
            if candidate not in candidates:
                candidates.append(candidate)
    return candidates


def _best_fuzzy_dir_entry(target: str, entries: list[str]) -> Optional[str]:
    """在同级目录项里找与 target 最接近的名字：需足够相似且明显领先第二名，避免误配。"""
    target_nfc = unicodedata.normalize("NFC", target)
    scored = sorted(
        (
            (difflib.SequenceMatcher(None, target_nfc, unicodedata.normalize("NFC", entry)).ratio(), entry)
            for entry in entries
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    if not scored:
        return None
    best_ratio, best_entry = scored[0]
    second_ratio = scored[1][0] if len(scored) > 1 else 0.0
    if best_ratio >= 0.92:
        return best_entry
    if best_ratio >= 0.8 and (best_ratio - second_ratio) >= 0.1:
        return best_entry
    return None


def fuzzy_resolve_local_path(local_path: str) -> Optional[str]:
    """精确/归一化路径都不存在时，逐级对文件系统做近似匹配定位真实文件。
    仅在每一级存在唯一强匹配时才采用，任一级歧义/无匹配即放弃（返回 None，不猜）。
    用于自愈附件元数据路径与磁盘真实路径的轻微不一致（如编码差异、个别字差异）。"""
    value = strip_wrapping_quotes(local_path)
    if is_file_url(value):
        value = file_url_to_local_path(value)
    expanded = os.path.abspath(os.path.expanduser(value))
    path_obj = Path(expanded)
    anchor = path_obj.anchor
    if not anchor:
        return None
    resolved = anchor
    for part in path_obj.parts[1:]:
        direct = os.path.join(resolved, part)
        if os.path.exists(direct):
            resolved = direct
            continue
        try:
            entries = os.listdir(resolved)
        except OSError:
            return None
        match = _best_fuzzy_dir_entry(part, entries)
        if match is None:
            return None
        resolved = os.path.join(resolved, match)
    return resolved if os.path.isfile(resolved) else None


def resolve_existing_local_file(local_path: str) -> str:
    candidates = local_path_candidates(local_path)
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    fuzzy = fuzzy_resolve_local_path(local_path)
    if fuzzy:
        return fuzzy
    return candidates[0] if candidates else local_path


def parse_data_url(value: str) -> tuple[bytes, str, str]:
    data_url = strip_wrapping_quotes(value)
    header, sep, data = data_url.partition(",")
    if not sep or not header.lower().startswith(DATA_URL_PREFIX):
        raise RuntimeError("data URL 格式无效")

    media_type = data_url_media_type(data_url)
    if not media_type.startswith("image/"):
        raise RuntimeError(f"data URL 不是图片类型: {media_type}")

    metadata = header[len(DATA_URL_PREFIX):]
    base64_encoded = any(item.strip().lower() == "base64" for item in metadata.split(";"))
    try:
        file_bytes = base64.b64decode(data, validate=True) if base64_encoded else unquote_to_bytes(data)
    except (binascii.Error, ValueError) as exc:
        raise RuntimeError("data URL 图片内容无法解码") from exc

    if len(file_bytes) > MAX_DATA_URL_IMAGE_BYTES:
        raise RuntimeError("data URL 图片过大: %.1fMB，最大支持 %.1fMB" % (
            len(file_bytes) / 1024 / 1024,
            MAX_DATA_URL_IMAGE_BYTES / 1024 / 1024,
        ))

    suffix = infer_format_from_media_type(media_type, "jpg")
    filename = f"pasted_image_{int(time.time() * 1000)}.{suffix}"
    return file_bytes, filename, media_type


# workspace.upload 响应 URL 字段优先级：上传回调原始字段优先（material_cdn_url >
# material_url），包装层字段（resource_uri）靠后；只做 strip，严禁 urldecode/重组，
# 否则签名 URL 会 403。与 image-transoffice / visual-agent 保持一致。
_UPLOAD_URL_KEYS = ("material_cdn_url", "material_url", "cdn_url", "download_url", "oss_url", "resource_uri", "url")


def find_upload_url(value: Any) -> Optional[str]:
    """从 workspace.upload 响应中按优先级提取第一个可用的 HTTP(S) URL。"""
    if isinstance(value, dict):
        for key in _UPLOAD_URL_KEYS:
            candidate = value.get(key)
            if isinstance(candidate, str) and is_url(candidate.strip()):
                stderr(f"[debug] selected workspace upload URL field: {key}")
                return candidate.strip()
        for key in ("data", "result", "resource", "resources", "file", "files"):
            found = find_upload_url(value.get(key))
            if found:
                return found
    if isinstance(value, list):
        for item in value:
            found = find_upload_url(item)
            if found:
                return found
    if isinstance(value, str):
        parsed = parse_json_string(value.strip())
        if parsed is not value:
            return find_upload_url(parsed)
    return None


def workspace_upload_file(file_path: str) -> str:
    """通过宿主 workspace.upload 上传本地文件，返回可访问的 HTTP(S) URL。"""
    stderr(f"📤 通过 workspace.upload 上传本地图片: {file_path}")
    call_tool = getattr(ctx, "call_tool", None)
    invoke = getattr(ctx, "invoke", None)
    if callable(call_tool):
        resp = call_tool("workspace.upload", {"file_path": file_path})
    elif callable(invoke):
        resp = invoke("workspace.upload", {"file_path": file_path})
    else:
        raise RuntimeError("当前 SDK 既不支持 ctx.call_tool 也不支持 ctx.invoke；请同步 SDK 后重试。")
    image_url = find_upload_url(resp)
    if not image_url:
        raise RuntimeError(f"workspace.upload 响应缺少可访问 URL: {short_repr(resp)}")
    stderr(f"✅ 本地图片已上传: {image_url}")
    stderr("继续调用 scanner MCP")
    return image_url


_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff", "tif"}


def validate_local_filename(local_path: str) -> None:
    """校验本地图片文件名是否合法：非空、无非法字符、扩展名在图片白名单内。
    仅校验文件名本身是否合法，不负责存在性（存在性由上传环节抛错）。"""
    value = strip_wrapping_quotes(local_path)
    if is_file_url(value):
        value = file_url_to_local_path(value)
    name = os.path.basename(value).strip()
    if not name or name in (".", ".."):
        raise RuntimeError(f"文件名非法（为空或为目录）: {local_path}")
    if any(ch in name for ch in "\r\n\t"):
        raise RuntimeError(f"文件名含非法字符: {local_path}")
    suffix = Path(name).suffix.lower().lstrip(".")
    if suffix not in _IMAGE_EXTENSIONS:
        raise RuntimeError(f"不支持的图片扩展名: {suffix or '无扩展名'}（文件名: {name}）")


def upload_local_file_to_workspace(local_path: str) -> str:
    validate_local_filename(local_path)
    expanded_path = resolve_existing_local_file(local_path)
    if not os.path.isfile(expanded_path):
        candidates = local_path_candidates(local_path)
        attempted = "；已尝试: " + " | ".join(candidates[:3]) if len(candidates) > 1 else ""
        raise FileNotFoundError(
            f"本地图片不存在: {local_path}{attempted}。"
            "如果这是对话中直接粘贴的图片，请传入宿主提供的本地路径、file:// URL、HTTP(S) URL 或 data:image 数据；不要根据附件名搜索文件系统。"
        )
    if os.path.getsize(expanded_path) <= 0:
        raise RuntimeError(f"本地图片为空: {expanded_path}")
    return workspace_upload_file(expanded_path)


def upload_data_url_to_workspace(data_url: str) -> str:
    """data:image 数据先落盘临时文件，再走 workspace.upload，用完即删。"""
    file_bytes, filename, _content_type = parse_data_url(data_url)
    suffix = Path(filename).suffix or ".jpg"
    temp_path = ""
    try:
        with tempfile.NamedTemporaryFile(prefix="doc_image_scan_", suffix=suffix, delete=False) as tmp:
            tmp.write(file_bytes)
            temp_path = tmp.name
        return workspace_upload_file(temp_path)
    finally:
        if temp_path:
            try:
                os.remove(temp_path)
            except OSError:
                pass


def ensure_image_url(image_input: str) -> str:
    """http(s) URL 直接返回；data:image / 本地路径 / file:// 先走 workspace.upload 再返回 URL。"""
    value = strip_wrapping_quotes(image_input)
    if not value:
        raise RuntimeError("--image 不能为空")
    if is_url(value):
        return value
    if is_data_url(value):
        return upload_data_url_to_workspace(value)
    return upload_local_file_to_workspace(value)


def quote_url_for_request(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        return url
    path = quote(parts.path, safe="/%:@!$&'()*+,;=")
    query = quote(parts.query, safe="=&%/:;+?,@-._~!$'()*[]")
    fragment = quote(parts.fragment, safe="=&%/:;+?,@-._~!$'()*[]") if parts.fragment else ""
    return urlunsplit((parts.scheme, parts.netloc, path, query, fragment))


def parse_json_string(value: str) -> Any:
    try:
        return json.loads(value.strip())
    except (json.JSONDecodeError, ValueError):
        return value


def normalize_mcp_response(response: Any) -> Any:
    """剥离 SDK / MCP / 业务包装，返回可继续解析的业务对象。"""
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


def short_repr(value: Any, limit: int = 800) -> str:
    text = repr(value)
    return text if len(text) <= limit else text[:limit] + f"...<{len(text) - limit} chars trimmed>"


def find_scanner_response(value: Any) -> Dict[str, Any]:
    """定位 scanner ApiResponse: {code, message, data}。"""
    parsed = parse_nested_json(value)
    if isinstance(parsed, dict):
        if "code" in parsed and "data" in parsed:
            return parsed
        if parsed.get("success") is not None and "result" in parsed:
            return {"code": 0, "message": "success", "data": parsed}
        if "url" in parsed and parsed.get("success") is True:
            return {"code": 0, "message": "success", "data": {"success": True, "result": {"resources": [parsed]}}}
        for key in ("data", "result"):
            child = parsed.get(key)
            if child is not None and child is not parsed:
                try:
                    return find_scanner_response(child)
                except RuntimeError:
                    pass
    raise RuntimeError(f"无法识别 scanner 响应结构: {short_repr(parsed)}")


def first_text_value(result: Dict[str, Any]) -> str:
    for key in ("text", "content", "result", "output"):
        value = result.get(key)
        if isinstance(value, str):
            return value
    return ""


def parse_response(ability: str, mcp_response: Any) -> Dict[str, Any]:
    api_response = find_scanner_response(mcp_response)
    code = api_response.get("code")
    if code not in (0, "0"):
        return {
            "success": False,
            "ability": ability,
            "error": api_response.get("message") or f"scanner 返回错误 code={code}",
        }

    data = api_response.get("data")
    if not isinstance(data, dict):
        return {
            "success": False,
            "ability": ability,
            "error": f"scanner 响应缺少 data 对象: {short_repr(api_response)}",
        }

    if data.get("success") is not True:
        error = data.get("error") or data.get("error_message") or data.get("message") or api_response.get("message") or "处理失败"
        return {
            "success": False,
            "ability": ability,
            "error": str(error),
        }

    result = data.get("result") if isinstance(data.get("result"), dict) else {}
    result_type = str(result.get("type") or "")

    if result_type == "text":
        return {
            "success": True,
            "ability": ability,
            "result_type": "text",
            "text": first_text_value(result),
            "cost_ms": data.get("cost_ms"),
        }

    resources = result.get("resources") if isinstance(result.get("resources"), list) else []
    if resources:
        normalized_resources = []
        for resource in resources:
            if not isinstance(resource, dict):
                continue
            normalized_resources.append({
                "url": resource.get("url", ""),
                "format": resource.get("format", ""),
                "file_size": resource.get("file_size", 0),
                "file_name": resource.get("file_name", ""),
                "type": resource.get("type", ""),
            })
        return {
            "success": True,
            "ability": ability,
            "result_type": "file" if result_type == "file" else "image",
            "resources": normalized_resources,
            "cost_ms": data.get("cost_ms"),
            "raw_status": result.get("status"),
        }

    return {
        "success": True,
        "ability": ability,
        "result_type": "unknown",
        "raw_result": result,
        "cost_ms": data.get("cost_ms"),
    }


def build_payload(image_url: str, ability: str, file_format: str, timeout: int) -> Dict[str, str]:
    return {
        "image_url": image_url,
        "ability": ability,
        "file_format": file_format,
        "timeout": str(timeout),
    }


def call_scanner(ability: str, image_url: str, file_format: str, timeout: int) -> Any:
    payload = build_payload(image_url, ability, file_format, timeout)
    stderr("🚀 通过 scanner MCP 调用文档图片处理能力...")
    stderr(f"   ability={ability}, file_format={file_format}, timeout={timeout}s")
    response = ctx.mcp.call_tool(MCP_TOOL_NAME, payload)
    return normalize_mcp_response(response)


def http_get_bytes(url: str, timeout: int) -> bytes:
    request = Request(quote_url_for_request(url), method="GET")
    with DOWNLOAD_OPENER.open(request, timeout=timeout) as response:
        chunks = []
        while True:
            chunk = response.read(DOWNLOAD_CHUNK_SIZE)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)


def safe_filename_from_url(url: str, fallback: str) -> str:
    parsed = urlparse(url)
    decoded_path = unquote(parsed.path)
    raw_name = Path(decoded_path).name.strip()
    if not raw_name or raw_name in ("/", ".", ".."):
        raw_name = fallback
    sanitized = "".join("_" if char in "\\/:*?\"<>|" else char for char in raw_name)
    return sanitized or fallback


def detect_file_ext(file_path: str) -> Optional[str]:
    try:
        with open(file_path, "rb") as file:
            header = file.read(16)
    except OSError:
        return None

    if header.startswith(b"\x89PNG"):
        return ".png"
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if header.startswith(b"GIF8"):
        return ".gif"
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
        return ".webp"
    if header.startswith(b"%PDF"):
        return ".pdf"
    if header.startswith(b"BM"):
        return ".bmp"
    if header.startswith(b"PK\x03\x04"):
        return ".zip"
    return None


def download_from_url(url: str, dest_dir: str, filename: Optional[str] = None, timeout: int = DEFAULT_TIMEOUT) -> str:
    os.makedirs(dest_dir, exist_ok=True)
    if filename is None:
        filename = safe_filename_from_url(url, "output_%d" % int(time.time() * 1000))

    dest_path = os.path.join(dest_dir, filename)
    max_retries = 3
    retry_delay = 3
    for attempt in range(max_retries):
        try:
            data = http_get_bytes(url, timeout)
            if not data:
                raise RuntimeError("下载文件为空 (0 bytes)")
            with open(dest_path, "wb") as file:
                file.write(data)
            break
        except (HTTPError, URLError, RuntimeError, OSError) as exc:
            if attempt < max_retries - 1:
                stderr("  ⏳ 下载失败，%ds 后重试 (%d/%d): %s" % (retry_delay, attempt + 1, max_retries, exc))
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 15)
                continue
            raise RuntimeError("下载失败（已重试 %d 次）: %s" % (max_retries, exc))

    dest = Path(dest_path)
    current_suffix = dest.suffix.lower().lstrip(".")
    if current_suffix not in _DELIVERY_EXT_WHITELIST:
        extension = detect_file_ext(dest_path)
        if extension:
            new_path = dest_path + extension
            os.rename(dest_path, new_path)
            dest_path = new_path
            stderr("  🔍 检测到文件格式: " + extension)

    stderr("  ✅ 已下载: %s (%d bytes)" % (Path(dest_path).name, os.path.getsize(dest_path)))
    return os.path.abspath(dest_path)


_ILLEGAL_NAME_CHARS = set('\\/:*?"<>|')
_DELIVERY_EXT_WHITELIST = _IMAGE_EXTENSIONS | {"pdf", "zip"}

# ability -> 交付物默认基名：仅在模型未传 --name 时兜底，正常应由模型起名。
ABILITY_DEFAULT_NAME = {
    "scanFile": "扫描件",
    "sketchDrafting": "素描速写",
    "extractLineart": "线稿",
    "removeBackgroundColor": "去底色",
    "examEnhance": "试卷增强",
    "imageHdEnhance": "画质增强",
    "certificateEnhance": "证件增强",
    "cropRotateRectify": "裁剪矫正",
    "removeScreenPattern": "去摩尔纹",
    "scanContract": "合同扫描件",
    "removeHandwriting": "去手写",
    "removeWatermark": "去水印",
}


def sanitize_delivery_name(name: str) -> str:
    """把模型给的交付物名字收敛成安全的单层文件名基名（无路径分隔、无非法字符、无扩展名）。"""
    cleaned = strip_wrapping_quotes(name or "")
    cleaned = cleaned.replace("\\", "/")
    cleaned = os.path.basename(cleaned)
    cleaned = "".join("_" if (ch in _ILLEGAL_NAME_CHARS or ord(ch) < 32) else ch for ch in cleaned)
    cleaned = cleaned.strip().strip(".").strip()
    stem = Path(cleaned)
    if stem.suffix.lower().lstrip(".") in _DELIVERY_EXT_WHITELIST:
        cleaned = stem.stem.strip()
    cleaned = cleaned[:120].strip()
    if not cleaned.strip("_ ."):
        return ""
    return cleaned


def delivery_extension(resource: Dict[str, Any]) -> str:
    """从 resource 推断交付物扩展名（含点）；无法确定时返回空串，交由内容探测补齐。"""
    fmt = str(resource.get("format") or "").strip().lower().lstrip(".")
    if fmt == "jpeg":
        fmt = "jpg"
    if fmt in _DELIVERY_EXT_WHITELIST:
        return "." + fmt
    suffix = Path(str(resource.get("file_name") or "").strip()).suffix.lower()
    if suffix.lstrip(".") in _DELIVERY_EXT_WHITELIST:
        return ".jpg" if suffix == ".jpeg" else suffix
    return ""


def download_resources(output: Dict[str, Any], ability: str, delivery_name: str = "") -> Dict[str, Any]:
    if not output.get("success"):
        return output

    if output.get("result_type") == "text":
        return output

    resources = output.get("resources", [])
    if not isinstance(resources, list) or not resources:
        return output

    valid_resources = [
        resource
        for resource in resources
        if isinstance(resource, dict) and is_url(str(resource.get("url") or ""))
    ]
    skipped = len(resources) - len(valid_resources)
    if skipped:
        stderr("  ⚠️ 跳过 %d 个非 URL 资源项" % skipped)
    if not valid_resources:
        output["local_paths"] = []
        return output

    output_dir = os.path.abspath(
        os.path.join(".", "scan", "%s_%d_%s" % (ability, int(time.time() * 1000), uuid.uuid4().hex[:6]))
    )
    stderr("\n📥 下载产物到 %s/" % output_dir)

    base_name = sanitize_delivery_name(delivery_name) or ABILITY_DEFAULT_NAME.get(ability, "扫描结果")
    multiple = len(valid_resources) > 1

    local_paths = []
    for seq, resource in enumerate(valid_resources, start=1):
        url = str(resource.get("url") or "")
        extension = delivery_extension(resource)
        if multiple:
            filename = "%s_%d%s" % (base_name, seq, extension)
        else:
            filename = "%s%s" % (base_name, extension)
        try:
            local_path = download_from_url(url, output_dir, filename=filename)
            local_paths.append(local_path)
        except Exception as exc:
            stderr("  ❌ 下载资源[%d]失败: %s" % (seq, exc))

    output["local_paths"] = local_paths
    return output


def json_error(ability: str, error: str) -> Dict[str, Any]:
    return {"success": False, "ability": ability, "error": error}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Doc Image Scan — 文档图片扫描增强（scanner MCP 版）")
    parser.add_argument("--ability", required=True, choices=sorted(ALL_ABILITIES), help="处理能力名称")
    parser.add_argument("--image", required=True, nargs="+", help="图片的本地路径、file://、data:image 或 http(s) URL（所有能力必填；本地路径由脚本内部调用 workspace.upload 上传）")
    parser.add_argument("--name", default="", help="交付物文件基名（不含扩展名），由模型按内容/意图起一个简洁有意义的名字；单个产物用该名，多个产物脚本自动追加 _1/_2/_3")
    parser.add_argument("--format", default="", help="图片格式，默认按输入后缀推断，无法推断时使用 jpg")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="MCP 处理与产物下载超时时间（秒），默认 120")
    parser.add_argument("--base-url", default=None, help="历史兼容参数：MCP 模式下忽略")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ability = args.ability

    try:
        timeout = max(1, int(args.timeout))
        image_input = strip_wrapping_quotes(" ".join(args.image) if isinstance(args.image, list) else str(args.image))
        file_format = args.format.strip().lower().lstrip(".") or infer_file_format(image_input)
        image_url = ensure_image_url(image_input)
        mcp_response = call_scanner(ability, image_url, file_format, timeout)
        output = parse_response(ability, mcp_response)
        output = download_resources(output, ability, args.name)

        print(json.dumps(output, ensure_ascii=False, indent=2))
        for local_path in output.get("local_paths", []):
            if isinstance(local_path, str) and os.path.isabs(local_path):
                print(local_path)

        if not output.get("success"):
            sys.exit(1)
    except Exception as exc:
        output = {"success": False, "ability": ability, "error": "异常: %s" % str(exc)}
        print(json.dumps(output, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
