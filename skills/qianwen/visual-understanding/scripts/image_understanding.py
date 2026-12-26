#!/usr/bin/env python3
"""Image Understanding

WorkspaceTool 改造后:
  - 输入 --image_path 接受 HTTP(S) URL 或本地图片路径; 本地图片由脚本内部
    经 `workspace.upload` IPC 静默上传拿稳定 CDN URL(用户无感知), 无需主 agent
    单独调用 WorkspaceTool。
  - OCR / 内容理解 / Caption / VQA 走 MCP image-understanding 的异步任务接口:
    submit_task 提交 → get_result 轮询(轮询方式参考 visual-agent)。
  - 结果 markdown 直接落盘到本地(不再上传 OSS); output_file 返回本地绝对路径。

并发与分批(按模式自动选择, 无需调用方干预):
  - understanding / caption / vqa: 主动并发, 单次请求最多 8 图, 各请求并行轮询;
  - ocr: 主动分批, 单次请求最多 2 图, 各批次并行提交与轮询。
  主 agent 一次传入全部图片即可, 不要自行分批多次调用。

断点续询:
  每个请求的 task_id 会落盘到库内 .var/visual-understanding/task-state/。
  若进程被外部超时打断(如 Bash 工具 300s 上限), 重跑同一请求(同模式/同问题/
  同图片集)时不会重新提交, 而是直接按原 task_id 继续轮询; 已完成的请求直接命中缓存。
  task-state 记录 24 小时后自动失效清理。

非图片输入过滤:
  --image_path 里混入的非图片(PDF/Office/文本/压缩包/视频/音频等)、不支持的图片
  格式(gif/bmp/tiff/svg/ico/avif)以及目录, 都不会上传也不会提交任务, 而是逐项写入
  stdout 的 skipped_files(带原因), 让调用方知道该改用哪个技能处理。
  本地文件按"扩展名优先 + 文件头 magic bytes 兜底"判定: 扩展名是受支持图片
  (png/jpg/jpeg/webp/heic/heif)直接放行; 其余扩展名(如 .temp)或无扩展名时按文件头
  探测真实格式, 探测为合法图片的复制到临时目录补上正确扩展名再上传(不改原文件)。
  URL 无法探测文件头, 只按扩展名判定, 无扩展名/扩展名未知的 CDN 链接一律放行。
  全部输入都被过滤时不生成 markdown: output_file 为 null, 另给 notice 说明。

用法(单图):
  python3 image_understanding.py --image_path https://.../img.png --query "..." --mode understanding
  python3 image_understanding.py --image_path /abs/path/img.png --query "..." --mode understanding

用法(多图并发):
  python3 image_understanding.py --image_path https://a /abs/b.png --query "..." --mode ocr

stdout 输出 JSON:
  {
    "output_file": "<最终 markdown 的本地绝对路径; 全部输入被过滤时为 null>",
    "image_count": N,          // 实际提交理解的图片数(不含被过滤项)
    "success_count": N,
    "request_count": M,        // 实际发出的请求块数(按模式自动分块)
    "skipped_count": K,        // 被过滤掉的非图片输入数(0 表示输入全是图片)
    "skipped_files": [{"path": "<原始输入>", "reason": "<过滤原因>"}, ...],
    "results": [{"image_paths": [...], "image_urls": [...], "success": true, "output": "..."}, ...]
    // results 以请求块为条目: 单图请求即单图; ocr 每块≤2图; 其他模式每块≤8图。
    // 存在过滤项时额外给 notice, 提示只对部分输入执行了理解。
  }
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import logging
import os
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from local_client import (
    _stderr,
    is_url,
    poll_task,
    query_task_once,
    result_to_legacy,
    submit_task,
    upload_local_to_url,
)

# 默认仅 WARNING (失败 / 重试) 才打到 stderr, 避免成功路径污染 exec 输出。
# 需要细节时用 --verbose 启用 INFO。
logger = logging.getLogger(__name__)

# ── 按模式的请求分块: 单次请求图片数上限 ──
# understanding/caption/vqa 语义任务拆小块并发(最多 8 图/请求);
# ocr 重计算任务拆更小(最多 2 图/请求)以降低单任务排队/失败半径。
_MODE_CHUNK_SIZE = {
    "understanding": 8,
    "caption": 8,
    "vqa": 8,
    "ocr": 2,
}

# ── 库根锚定: 所有可写默认目录一律落在技能库内部, 不引用库外用户目录 ──
def _lib_root() -> Path:
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir():
            return parent
    return Path(__file__).resolve().parents[4]


_LIB_ROOT = _lib_root()

# ── 任务状态落盘(断点续询): 进程被超时打断后, 重跑同请求按原 task_id 续询 ──
_TASK_STATE_DIR = _LIB_ROOT / ".var" / "visual-understanding" / "task-state"
_TASK_STATE_TTL_S = 24 * 3600  # 记录 24 小时后失效(服务端任务结果不会永久保留)

# ── 图片格式判定: 扩展名白名单 + 文件头 magic bytes ──
# 受支持图片格式与 SKILL.md 声明一致(仅多收 .jpe/.jfif/.heif 等同类别名)。
_SUPPORTED_IMAGE_EXTS = frozenset({
    ".png", ".jpg", ".jpeg", ".jpe", ".jfif", ".webp", ".heic", ".heif",
})
# 确为图片但后端不支持的格式: 过滤并告知原因(而非上传后拿一个含糊失败)。
_UNSUPPORTED_IMAGE_EXTS = frozenset({
    ".gif", ".bmp", ".tif", ".tiff", ".svg", ".ico", ".avif", ".psd", ".raw",
})
# 仅用于 URL 判定(本地文件走 magic bytes): 明确非图片的扩展名直接过滤;
# 未知/缺失扩展名的链接(CDN 常见)一律放行, 交由后端下载后判定。
_NON_IMAGE_EXTS = frozenset({
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".rtf",
    ".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".html", ".htm", ".yaml", ".yml", ".log",
    ".py", ".js", ".ts", ".sh", ".java", ".go", ".c", ".cpp", ".css",
    ".zip", ".rar", ".7z", ".gz", ".bz2", ".tar", ".xz",
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv", ".m4v",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg",
    ".exe", ".dmg", ".pkg", ".apk", ".bin", ".dll", ".so", ".iso",
})

_MAGIC_PREFIXES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpeg"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
    (b"BM", ".bmp"),
    (b"II*\x00", ".tiff"),
    (b"MM\x00*", ".tiff"),
    (b"\x00\x00\x01\x00", ".ico"),
)

# ISO BMFF (ftyp) brand → 图片扩展名; 不在表内的 brand(mp4/mov/qt 等)视为视频。
_FTYP_IMAGE_BRANDS: Dict[str, str] = {
    "heic": ".heic", "heix": ".heic", "hevc": ".heic", "hevx": ".heic",
    "heim": ".heic", "heis": ".heic",
    "heif": ".heif", "mif1": ".heif", "msf1": ".heif",
    "avif": ".avif", "avis": ".avif",
}

# 非图片文件的常见文件头 → 可读类型标签(写进 skipped reason, 指导模型改走别的技能)。
_NON_IMAGE_MAGIC_LABELS: tuple[tuple[bytes, str], ...] = (
    (b"%PDF", "PDF 文档(请改用 file-read 技能解析)"),
    (b"PK\x03\x04", "ZIP 压缩包或 Office 文档(docx/xlsx/pptx, 请改用 file-read 技能解析)"),
    (b"PK\x05\x06", "ZIP 压缩包或 Office 文档"),
    (b"\xd0\xcf\x11\xe0", "旧版 Office 文档(doc/xls/ppt, 请改用 file-read 技能解析)"),
    (b"RIFF", "音视频文件(AVI/WAV)"),
    (b"\x1aE\xdf\xa3", "视频文件(webm/mkv, 当前skill不支持视频理解，请使用其他能力)"),
    (b"ID3", "当前skill不支持音频文件(mp3)"),
    (b"\x1f\x8b", "gzip 压缩包"),
    (b"7z\xbc\xaf\x27\x1c", "7z 压缩包"),
    (b"Rar!\x1a\x07", "RAR 压缩包"),
    (b"\x7fELF", "ELF 可执行文件"),
    (b"MZ", "Windows 可执行文件"),
)

# 探测结果缓存: 过滤与上传前规范化会对同一文件各探测一次。
_SNIFF_CACHE: Dict[str, str | None] = {}

# 扩展名不合法但内容为图片时, 复制到进程级临时目录补扩展名(退出时自动清理)。
_NORMALIZED_DIR: Path | None = None
_NORMALIZE_LOCK = threading.Lock()


def _read_head(local: Path, size: int = 64) -> bytes:
    """读文件头若干字节用于格式探测; 不可读时返回空 bytes。"""
    try:
        with local.open("rb") as fh:
            return fh.read(size)
    except OSError:
        return b""


def _sniff_head(head: bytes) -> str | None:
    """按 magic bytes 判定真实图片格式, 返回规范扩展名; 非图片返回 None。"""
    if not head:
        return None
    for prefix, ext in _MAGIC_PREFIXES:
        if head.startswith(prefix):
            return ext
    if len(head) >= 12:
        if head[:4] == b"RIFF":
            return ".webp" if head[8:12] == b"WEBP" else None  # AVI / WAVE 等不是图片
        if head[4:8] == b"ftyp":
            brand = head[8:12].decode("latin-1").strip().lower()
            return _FTYP_IMAGE_BRANDS.get(brand)  # 其余 brand 为 mp4/mov 等视频
    stripped = head.lstrip()
    if stripped.startswith(b"<svg") or (stripped.startswith(b"<?xml") and b"<svg" in head):
        return ".svg"
    return None


def _sniff_image_kind(local: Path) -> str | None:
    """探测本地文件的真实图片格式(带缓存); 非图片返回 None。"""
    key = str(local)
    if key not in _SNIFF_CACHE:
        _SNIFF_CACHE[key] = _sniff_head(_read_head(local))
    return _SNIFF_CACHE[key]


def _describe_non_image(local: Path) -> str:
    """给非图片文件一个可读类型标签, 让模型知道该改用哪个技能。"""
    head = _read_head(local)
    if not head:
        return "空文件或不可读"
    for prefix, label in _NON_IMAGE_MAGIC_LABELS:
        if head.startswith(prefix):
            return label
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return "视频文件(mp4/mov 等, 请改用视频理解能力)"
    text_head = head.lstrip().lower()
    if text_head.startswith((b"<!doctype html", b"<html")):
        return "HTML 网页(请改用 file-read / WebFetch)"
    # 控制字符占比极低 → 当作文本(兼容 UTF-8 中文高位字节)
    control = sum(1 for b in head if (b < 0x20 and b not in (0x09, 0x0A, 0x0D)) or b == 0x7F)
    if control / len(head) <= 0.05:
        return "纯文本/代码文件"
    return "非图片二进制文件"


def _ext_of(raw: str) -> str:
    """取输入的小写扩展名: URL 先剥掉 query/hash 再取 path 后缀。"""
    return Path(urlparse(raw).path if is_url(raw) else raw).suffix.lower()


def _skip(raw: str, reason: str) -> Dict[str, str]:
    return {"path": raw, "reason": reason}


def _filter_image_inputs(raw_paths: List[str]) -> tuple[List[str], List[Dict[str, str]]]:
    """把输入拆成"可处理图片"与"被过滤项(带原因)"。

    判定顺序: URL 按扩展名; 本地文件先看扩展名白名单, 再用文件头兜底。
    路径不存在的输入不在此处拦: 保持原有链路, 在 results 里以 ❌ 明确报错。
    """
    valid: List[str] = []
    skipped: List[Dict[str, str]] = []
    for raw in raw_paths:
        if is_url(raw):
            ext = _ext_of(raw)
            if ext in _UNSUPPORTED_IMAGE_EXTS:
                skipped.append(_skip(raw, f"不支持的图片格式 {ext}(仅支持 png/jpg/jpeg/webp/heic)"))
            elif ext in _NON_IMAGE_EXTS:
                skipped.append(_skip(raw, f"非图片文件: URL 扩展名为 {ext}"))
            else:
                valid.append(raw)
            continue

        local = Path(raw).expanduser()
        if local.is_dir():
            skipped.append(_skip(raw, "是目录而非图片文件, 请传入目录内的图片路径"))
            continue
        if not local.exists():
            valid.append(raw)
            continue
        ext = local.suffix.lower()
        if ext in _SUPPORTED_IMAGE_EXTS:
            valid.append(raw)
            continue
        kind = _sniff_image_kind(local)
        if kind in _SUPPORTED_IMAGE_EXTS:
            # 内容是合法图片但扩展名不对(如 .temp / 无扩展名): 上传前自动规范化。
            logger.info("%s 扩展名为 %s, 文件头探测为 %s, 按图片处理", raw, ext or "(无)", kind)
            valid.append(raw)
            continue
        if kind is not None:
            skipped.append(_skip(raw, f"不支持的图片格式 {kind}(文件头探测, 仅支持 png/jpg/jpeg/webp/heic)"))
            continue
        hint = f"(扩展名 {ext})" if ext else ""
        skipped.append(_skip(raw, f"非图片文件{hint}: 文件头探测为{_describe_non_image(local)}"))
    return valid, skipped


def _normalized_dir() -> Path:
    """进程级临时目录(存扩展名规范化后的图片副本), 退出时自动清理。"""
    global _NORMALIZED_DIR
    if _NORMALIZED_DIR is None:
        _NORMALIZED_DIR = Path(tempfile.mkdtemp(prefix="image-understanding-normalize-"))
        atexit.register(shutil.rmtree, str(_NORMALIZED_DIR), ignore_errors=True)
    return _NORMALIZED_DIR


def _ensure_image_ext(local: Path) -> Path:
    """上传前保证扩展名是受支持图片扩展名。

    扩展名未知但文件头是合法图片时(如 .temp), 复制一份到临时目录补上正确扩展名,
    避免 CDN/后端按错误 MIME 处理; 不改用户原文件。探测不出图片格式的原样上传。
    """
    if local.suffix.lower() in _SUPPORTED_IMAGE_EXTS:
        return local
    kind = _sniff_image_kind(local)
    if kind not in _SUPPORTED_IMAGE_EXTS:
        return local
    digest = hashlib.sha1(str(local).encode("utf-8")).hexdigest()[:10]
    with _NORMALIZE_LOCK:
        target = _normalized_dir() / f"{local.stem or 'image'}-{digest}{kind}"
        if not target.exists():
            shutil.copyfile(local, target)
    logger.info("已规范化扩展名: %s -> %s", local, target)
    return target


def _format_result(api_resp: Dict[str, Any]) -> str:
    """把后端 image_understanding 返回的 output_content 渲染成 markdown 文本块"""
    if not api_resp.get("success"):
        return f"❌ 图像理解失败: {api_resp.get('error_msg', '未知错误')}"

    content = api_resp.get("output_content", "")
    if not content:
        return "⚠️ API 返回成功但无输出内容"

    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return content if isinstance(content, str) else str(content)

    parts: List[str] = []
    mode = data.get("mode", "")
    if data.get("image_size"):
        parts.append(f"📐 图片尺寸: {data['image_size']}")
    if mode == "ocr" and data.get("ocr_text"):
        parts.append(f"📝 OCR 文字提取:\n{data['ocr_text']}")
    if mode == "understanding" and data.get("understanding"):
        parts.append(f"🔍 内容理解:\n{data['understanding']}")
    elif mode == "understanding":
        parts.append("⚠️ 模型判定图片为纯文字文档，未输出内容理解结果（需要提取文字请改用 ocr）")
    if mode == "caption" and data.get("caption"):
        parts.append(f"📌 图片描述: {data['caption']}")
    if mode == "vqa":
        # vqa 用于回答用户问题; 后端字段名兼容多种命名, 兜底回落到 understanding。
        answer = (
            data.get("vqa")
            or data.get("answer")
            or data.get("vqa_answer")
            or data.get("understanding")
        )
        if answer:
            parts.append(f"💬 回答:\n{answer}")

    return "\n\n".join(parts) if parts else json.dumps(data, ensure_ascii=False, indent=2)


def _path_like(value: str) -> bool:
    """判断空格分隔后的一段是否能自成一条图片参数。

    已存在的路径、URL、带扩展名的片段(如 /a.jpg, 即使文件不存在)都算;
    真实含空格的目录/文件名一般不满足, 用这一条避免误拆。
    """
    if is_url(value):
        return True
    path = Path(value).expanduser()
    return path.exists() or bool(path.suffix)


def _expand_image_args(values: List[str]) -> List[str]:
    """把误将多个路径用引号包成单个参数的写法拆开。

    --image_path 是 nargs="+", 正确用法是空格分隔的多个独立参数:
        --image_path /a.jpg /b.jpg
    但调用方常误写成单个引号包裹的整体:
        --image_path "/a.jpg /b.jpg"
    此时 shell 只传入 1 个含空格参数。处理规则:
      - 整体路径真实存在(含空格的文件夹/文件名) → 原样当单路径;
      - 否则按空白拆开, 拆出多于 1 段且每段都像是独立图片参数(URL / 已存在 / 带扩展名)
        时认定是多路径整体, 全部保留(即使个别文件不存在, 也交给后续校验逐个报具体文件);
      - 其余情况(拆不开或只有一段) → 原样当单路径。
    """
    expanded: List[str] = []
    for value in values:
        v = value.strip()
        if not v:
            continue
        if os.path.exists(v):
            expanded.append(v)
            continue
        candidates = [c for c in v.split() if c]
        if len(candidates) > 1 and all(_path_like(c) for c in candidates):
            logger.warning("--image_path 收到引号包裹的多路径整体字符串, 已自动拆分: %s", candidates)
            expanded.extend(candidates)
        else:
            expanded.append(v)
    return expanded


def _resolve_image_url(image_path: str) -> str:
    """把输入解析为可下载 URL: HTTP(S) 直接用; 本地路径先校验存在性再静默上传。

    本地校验失败(不存在/是目录)属于确定性错误, 抛 ValueError 不重试;
    上传链路异常(fetch failed / 超时等)抛 RuntimeError, 由调用方重试。
    """
    if is_url(image_path):
        return image_path
    local = Path(image_path).expanduser()
    if not local.exists():
        raise ValueError(f"本地图片不存在: {image_path}")
    if local.is_dir():
        raise ValueError(f"--image_path 是目录而非图片文件: {image_path}")
    return upload_local_to_url(str(_ensure_image_ext(local)))


def _chunk_images(image_paths: List[str], mode: str) -> List[List[str]]:
    """按模式把图片切成请求块: 每块一次提交为一个异步任务。

    understanding/caption/vqa 小块(≤ 8 图/请求)主动并发;
    ocr 小块(≤ 2 图/请求)主动分批, 降低单任务排队时长与失败半径。
    """
    size = _MODE_CHUNK_SIZE.get(mode, 2)
    return [image_paths[i:i + size] for i in range(0, len(image_paths), size)]


# ───────────────────────────────────────────────
# 任务状态落盘: 超时被打断后重跑同请求, 按原 task_id 续询而非重新提交
# ───────────────────────────────────────────────
def _task_state_key(mode: str, query: str, chunk: List[str]) -> str:
    """请求唯一键: 同模式/同问题/同图片集视为同一请求(图片顺序敏感)。"""
    norm = [p if is_url(p) else str(Path(p).expanduser().resolve()) for p in chunk]
    raw = json.dumps({"mode": mode, "query": query, "images": norm},
                     ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _load_task_record(key: str) -> Dict[str, Any] | None:
    path = _TASK_STATE_DIR / f"{key}.json"
    if not path.exists():
        return None
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        path.unlink(missing_ok=True)
        return None
    if time.time() - float(rec.get("created_at", 0)) > _TASK_STATE_TTL_S:
        path.unlink(missing_ok=True)
        return None
    return rec


def _save_task_record(key: str, rec: Dict[str, Any]) -> None:
    try:
        _TASK_STATE_DIR.mkdir(parents=True, exist_ok=True)
        (_TASK_STATE_DIR / f"{key}.json").write_text(
            json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        logger.warning("任务状态落盘失败(不影响本次执行, 仅失去断点续询): %s", exc)


def _drop_task_record(key: str) -> None:
    try:
        (_TASK_STATE_DIR / f"{key}.json").unlink(missing_ok=True)
    except OSError:
        pass


def _prune_task_state() -> None:
    """启动时清理过期的任务状态记录, 避免目录无限增长。"""
    if not _TASK_STATE_DIR.exists():
        return
    now = time.time()
    for path in _TASK_STATE_DIR.glob("*.json"):
        try:
            if now - path.stat().st_mtime > _TASK_STATE_TTL_S:
                path.unlink(missing_ok=True)
        except OSError:
            pass


def _chunk_result(chunk: List[str], image_urls: List[str], legacy: Dict[str, Any]) -> Dict[str, Any]:
    """把一个请求块的结果包装成统一条目(单图块即单图条目)。"""
    return {
        "image_paths": chunk,
        "image_urls": image_urls,
        "success": bool(legacy.get("success")),
        "output": _format_result(legacy),
    }


def _poll_and_finalize(key: str, rec: Dict[str, Any], chunk: List[str],
                       image_urls: List[str], mode: str) -> Dict[str, Any]:
    """轮询已提交的任务; 完成时把结果写回状态记录(下次同请求直接命中缓存)。
    轮询超时(任务仍在服务端跑)保留记录里的 task_id, 供下次重跑续询。"""
    task_id = rec["task_id"]
    result = poll_task(task_id)
    legacy = result_to_legacy(result, mode)
    _save_task_record(key, {**rec, "status": "completed", "result": legacy})
    return _chunk_result(chunk, image_urls, legacy)


def _resume_or_submit_chunk(chunk: List[str], key: str, *, query: str, mode: str) -> Dict[str, Any] | None:
    """命中旧任务记录时续询/取缓存; 无法续用时返回 None 走重新提交。"""
    rec = _load_task_record(key)
    if not rec:
        return None
    if rec.get("status") == "completed" and isinstance(rec.get("result"), dict):
        _stderr(f"✅ 命中任务缓存, 直接复用上次结果 (task_id={rec.get('task_id')})")
        return _chunk_result(chunk, rec.get("image_urls") or [], rec["result"])
    task_id = rec.get("task_id")
    if not task_id:
        _drop_task_record(key)
        return None
    try:
        body = query_task_once(task_id)
    except Exception as exc:  # noqa: BLE001 任务过期/网关异常 → 重新提交
        logger.warning("旧任务 %s 状态查询失败, 重新提交: %s", task_id, exc)
        _drop_task_record(key)
        return None
    status = str(body.get("status") or "")
    if status == "completed":
        result = body.get("result")
        if isinstance(result, dict):
            legacy = result_to_legacy(result, mode)
            _save_task_record(key, {**rec, "status": "completed", "result": legacy})
            _stderr(f"✅ 上次提交的任务已完成, 直接取结果: {task_id}")
            return _chunk_result(chunk, rec.get("image_urls") or [], legacy)
        _drop_task_record(key)
        return None
    if status == "failed":
        logger.warning("旧任务 %s 已失败, 重新提交", task_id)
        _drop_task_record(key)
        return None
    # pending / queued / running → 按原 task_id 继续轮询, 不重新提交
    _stderr(f"🔄 [续询] 上次任务未完成, 按原 task_id 继续轮询: {task_id} (status={status or 'unknown'})")
    return _poll_and_finalize(key, rec, chunk, rec.get("image_urls") or [], mode)


def _process_chunk(chunk: List[str], *, query: str, mode: str, max_retries: int) -> Dict[str, Any]:
    """处理一个请求块: 断点续询 → 解析/上传图片 → 提交异步任务 → 轮询 → 落盘结果。

    上传与提交在同一重试循环内: 上传 fetch failed / 网络波动 / 502 等瞬时故障
    指数退避重试。轮询超时(任务仍在服务端跑)不算可重试故障: task_id 已落盘,
    直接返回失败条目, 重跑同一请求时会按原 task_id 续询。
    """
    key = _task_state_key(mode, query, chunk)
    try:
        resumed = _resume_or_submit_chunk(chunk, key, query=query, mode=mode)
        if resumed is not None:
            return resumed
    except TimeoutError as exc:
        return {
            "image_paths": chunk, "image_urls": [], "success": False,
            "output": f"❌ {exc}; task_id 已落盘, 重跑同一请求将按原 task_id 续询",
        }
    except RuntimeError as exc:
        logger.warning("续询失败, 回退重新提交: %s", exc)

    last_err: Exception | None = None
    attempts = 1 + max_retries
    image_urls: List[str] = []

    for attempt in range(1, attempts + 1):
        try:
            logger.info("[%d 图请求] attempt=%d/%d", len(chunk), attempt, attempts)
            image_urls = [_resolve_image_url(p) for p in chunk]
            task_id = submit_task(mode, query, image_urls)
            rec: Dict[str, Any] = {
                "task_id": task_id,
                "status": "submitted",
                "created_at": time.time(),
                "mode": mode,
                "images": chunk,
                "image_urls": image_urls,
            }
            _save_task_record(key, rec)
            return _poll_and_finalize(key, rec, chunk, image_urls, mode)
        except ValueError as exc:
            # 确定性错误(路径不存在等): 重试无意义, 直接返回。
            return {
                "image_paths": chunk, "image_urls": [], "success": False,
                "output": f"❌ {exc}",
            }
        except TimeoutError as exc:
            # 任务仍在服务端跑: 不重试不重提, task_id 已落盘供下次续询。
            return {
                "image_paths": chunk, "image_urls": image_urls, "success": False,
                "output": f"❌ {exc}; task_id 已落盘, 重跑同一请求将按原 task_id 续询",
            }
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < attempts:
                backoff = min(2 ** (attempt - 1), 8)
                logger.warning(
                    "第 %d 次失败(上传或提交): %s, %ds 后重试(应对网络波动/502/网关等瞬时故障)",
                    attempt,
                    exc,
                    backoff,
                )
                time.sleep(backoff)

    return {
        "image_paths": chunk,
        "image_urls": image_urls,
        "success": False,
        "output": f"❌ 处理失败(已重试 {max_retries} 次): {last_err}",
    }


def _process_batch(image_paths: List[str], **kwargs) -> List[Dict[str, Any]]:
    """切块后各请求块并行提交/轮询(并发上限 32)。"""
    mode = kwargs.get("mode", "ocr")
    chunks = _chunk_images(image_paths, mode)
    workers = min(32, len(chunks))
    logger.info(
        "%d 张图片 → %d 个请求块并发 (mode=%s, 单请求最多 %d 图)",
        len(image_paths), len(chunks), mode, _MODE_CHUNK_SIZE.get(mode, 2),
    )
    if len(chunks) == 1:
        return [_process_chunk(chunks[0], **kwargs)]
    results: List[Dict[str, Any] | None] = [None] * len(chunks)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        fut_to_idx = {ex.submit(_process_chunk, c, **kwargs): i for i, c in enumerate(chunks)}
        for fut in as_completed(fut_to_idx):
            idx = fut_to_idx[fut]
            try:
                results[idx] = fut.result()
            except Exception as exc:  # noqa: BLE001
                results[idx] = {
                    "image_paths": chunks[idx],
                    "image_urls": [],
                    "success": False,
                    "output": f"❌ 并发执行异常: {exc}",
                }
    return [r for r in results if r is not None]


def _skipped_section(skipped: List[Dict[str, str]]) -> List[str]:
    """交付 md 里的过滤说明段: 让用户也知道哪些输入没被处理及原因。"""
    if not skipped:
        return []
    lines = ["", f"⚠️ 已过滤 {len(skipped)} 个非图片输入(未提交理解):"]
    lines += [f"- `{item['path']}` — {item['reason']}" for item in skipped]
    return lines


def _build_markdown(results: List[Dict[str, Any]], skipped: List[Dict[str, str]]) -> str:
    """把各请求块的结果拼成一个 markdown(图片用上传后的 CDN URL 引用)"""
    if len(results) == 1:
        r = results[0]
        parts: List[str] = []
        for u in r.get("image_urls") or []:
            name = Path(urlparse(u).path).name or "image"
            parts.append(f"![{name}]({u})")
        if parts:
            parts.append("")
        parts.append(r["output"])
        parts.extend(_skipped_section(skipped))
        return "\n".join(parts) + "\n"

    total_imgs = sum(len(r.get("image_paths") or []) for r in results)
    ok_imgs = sum(len(r.get("image_paths") or []) for r in results if r["success"])
    parts = [f"📊 批量处理完成: {ok_imgs}/{total_imgs} 张成功（{len(results)} 个请求）", ""]
    for i, r in enumerate(results, start=1):
        icon = "✅" if r["success"] else "❌"
        n = len(r.get("image_paths") or [])
        parts.append("═" * 60)
        parts.append(f"{icon} [请求 {i}/{len(results)}] {n} 张: {', '.join(r.get('image_paths') or [])}")
        parts.append("─" * 60)
        for u in r.get("image_urls") or []:
            name = Path(urlparse(u).path).name or "image"
            parts.append(f"![{name}]({u})")
        if r.get("image_urls"):
            parts.append("")
        parts.append(r["output"])
        parts.append("")
    if skipped:
        while parts and not parts[-1]:
            parts.pop()
    parts.extend(_skipped_section(skipped))
    return "\n".join(parts)


def _derive_md_name(image_path: str) -> str:
    stem = Path(urlparse(image_path).path).stem if is_url(image_path) else Path(image_path).stem
    return f"{stem or 'image_result'}.md"


def _resolve_output_path(output_arg: str | None, first_image: str) -> Path:
    """确定 md 落盘的本地绝对路径。

    - 指定 --output: 用该路径(缺省补 .md 扩展名)
    - 未指定: 落到库内 output/visual-understanding/<时间戳>/<name>.md
    """
    if output_arg:
        p = Path(output_arg)
        if p.suffix.lower() != ".md":
            p = p.with_suffix(".md")
        return p.resolve()
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    base = _LIB_ROOT / "output" / "visual-understanding" / ts
    return (base / _derive_md_name(first_image)).resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description="图像理解(输入 URL, 结果落盘本地)")
    parser.add_argument("--image_path", required=True, nargs="+", help="HTTP(S) URL 或本地图片路径; 多张图用空格分隔写多个独立参数(--image_path a.jpg b.jpg), 不要用引号包成一个整体(误包时脚本会自动拆分); 混入的非图片/不支持格式会被自动过滤, 并在 stdout 的 skipped_files 里逐项说明原因")
    parser.add_argument("--query", required=True, help="用户的问题或需求描述")
    parser.add_argument("--mode", required=True, choices=["ocr", "understanding", "caption", "vqa"])
    parser.add_argument("--output", default=None, help="结果 markdown 的本地路径; 缺省落到库内 output/visual-understanding 带时间戳目录")
    parser.add_argument("--timeout", type=int, default=180, help="单图 API 超时(秒), 默认 180")
    parser.add_argument("--max_retries", type=int, default=3, help="失败重试次数, 默认 3(带指数退避, 覆盖上传与理解调用, 应对网络波动/502 等瞬时故障)")
    parser.add_argument("--verbose", action="store_true", help="打印 INFO 级进度日志(默认仅 WARNING)")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s - %(levelname)s - %(message)s",
        stream=sys.stderr,
    )

    image_paths = _expand_image_args(args.image_path)
    if not image_paths:
        parser.error("--image_path 解析后为空")

    image_paths, skipped = _filter_image_inputs(image_paths)
    if skipped:
        _stderr(
            f"⚠️ 已过滤 {len(skipped)} 个非图片输入(不上传不提交): "
            + "; ".join(f"{item['path']} → {item['reason']}" for item in skipped)
        )
    if not image_paths:
        # 全部输入被过滤: 不调后端、不落盘 md, 只把原因如实告知调用方。
        print(json.dumps({
            "output_file": None,
            "image_count": 0,
            "success_count": 0,
            "request_count": 0,
            "skipped_count": len(skipped),
            "skipped_files": skipped,
            "results": [],
            "notice": "所有输入均不是受支持的图片, 未提交任何理解任务; 请按 skipped_files 的原因改用对应技能(文档用 file-read/pdf, 视频用视频理解能力)",
        }, ensure_ascii=False, indent=2))
        return

    _prune_task_state()

    kwargs = {"query": args.query, "mode": args.mode, "max_retries": args.max_retries}
    results = _process_batch(image_paths, **kwargs)

    markdown = _build_markdown(results, skipped)

    # 结果 markdown 直接落盘到本地绝对路径(不再上传 OSS)
    md_path = _resolve_output_path(args.output, image_paths[0])
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(markdown, encoding="utf-8")

    total_imgs = sum(len(r.get("image_paths") or []) for r in results)
    summary: Dict[str, Any] = {
        "output_file": str(md_path),
        "image_count": total_imgs,
        "success_count": sum(len(r.get("image_paths") or []) for r in results if r["success"]),
        "request_count": len(results),
        "skipped_count": len(skipped),
        "skipped_files": skipped,
        "results": results,
    }
    if skipped:
        summary["notice"] = (
            f"已过滤 {len(skipped)} 个非图片输入(详见 skipped_files), "
            f"仅对 {total_imgs} 张图片执行了理解; 被过滤文件请改用对应技能处理"
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
