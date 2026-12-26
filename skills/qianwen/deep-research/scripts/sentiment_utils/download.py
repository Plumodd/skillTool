"""
sentiment-skill 下载工具。

提供异步下载 http(s) 文件到本地的能力，主要用于本地（local / OSS）模式下，
把 reporter_html_url 这种 OSS http url 拉到本地，转成 reporter_html_path。
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiohttp

logger = logging.getLogger(__name__)


def _lib_root() -> Path:
    """向上定位技能库根目录（含 skills/ 子目录的一层），库内自包含，不写用户目录。"""
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir():
            return parent
    return Path(__file__).resolve().parents[4]


def _preferred_download_root() -> Path:
    """首选下载根目录：库内 output/deep-research/social-downloads。"""
    return _lib_root() / "output" / "deep-research" / "social-downloads"


def _skill_local_fallback_root() -> Path:
    """最终兜底：技能目录下的 data/downloads。"""
    try:
        skill_root = Path(__file__).resolve().parents[2]
    except Exception:
        skill_root = Path.cwd()
    return skill_root / "data" / "downloads"


def _candidate_download_roots() -> list[Path]:
    """
    返回按优先级排序的候选根目录列表。

    优先级：
    1. 环境变量 QWEN_AGENT_DOWNLOAD_ROOT（若设置）
    2. 库内 output/deep-research/social-downloads
    3. 技能目录下的 data/downloads
    """
    candidates: list[Path] = []
    env_root = os.environ.get("QWEN_AGENT_DOWNLOAD_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    candidates.append(_preferred_download_root())
    candidates.append(_skill_local_fallback_root())
    return candidates


# 单次请求超时（秒）；与参考实现保持一致
_DEFAULT_TIMEOUT_SECONDS = 60
# 重试次数（含首次）
_MAX_RETRIES = 3
# 重试间隔（秒）
_RETRY_INTERVAL_SECONDS = 3


def _try_mkdir(path: Path) -> bool:
    """尝试创建目录并校验可写；成功返回 True，否则 False。"""
    try:
        path.mkdir(parents=True, exist_ok=True)
        # 简单校验一下可写性：能建就能删
        return os.access(path, os.W_OK)
    except Exception as exc:  # noqa: BLE001
        logger.warning("[download] 创建目录失败 path=%s err=%s", path, exc)
        return False


def build_task_download_dir(task_id: str, root: Optional[str] = None) -> Path:
    """
    构造本次任务的下载目录：<root>/<YYYYMMDDHHMMSS>_<task_id_short>/

    - 若显式传入 root：直接使用该 root，尽力 mkdir；即便失败也不抛异常，
      仍返回目标路径（由下游 open() 自行处理错误）。
    - 若 root 为空：按 `_candidate_download_roots()` 顺序尝试，第一个能创建成功
      的即为最终根；全部失败则回落到 `_skill_local_fallback_root()`（不再抛异常）。

    示例（库内默认）：
        <lib>/output/deep-research/social-downloads/20260625101123_abc1/
    """
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    raw_task_id = (task_id or "").strip()
    safe_task_id = raw_task_id[:4]
    leaf = f"{timestamp}_{safe_task_id}" if safe_task_id else timestamp

    # 显式指定 root：直接使用，尽力创建但不抛异常
    if root:
        target_dir = Path(root) / leaf
        _try_mkdir(target_dir)
        return target_dir

    # 未指定 root：按候选链依次尝试
    for candidate_root in _candidate_download_roots():
        target_dir = candidate_root / leaf
        if _try_mkdir(target_dir):
            if candidate_root != _preferred_download_root():
                logger.info(
                    "[download] 首选目录不可用，回落到 %s", candidate_root,
                )
            return target_dir

    # 全部候选均失败：返回 skill 本地 fallback 路径，不抛异常
    final_dir = _skill_local_fallback_root() / leaf
    logger.warning(
        "[download] 所有候选目录创建失败，返回 skill 本地 fallback 路径: %s",
        final_dir,
    )
    return final_dir


def _extract_filename_from_url(url: str, default: str = "report.html") -> str:
    """从 url 中提取文件名，无法提取时使用 default。"""
    try:
        parsed = urllib.parse.urlparse(url)
        name = os.path.basename(parsed.path)
        if name:
            return name
    except Exception:
        pass
    return default


async def _download_to_file(
    url: str,
    dest_path: Path,
    timeout: int = _DEFAULT_TIMEOUT_SECONDS,
) -> int:
    """异步下载 url 直接流式写入 dest_path（带超时 + 失败重试）。返回写入字节数。"""
    timeout_cfg = aiohttp.ClientTimeout(total=timeout)
    for attempt in range(_MAX_RETRIES):
        try:
            written = 0
            async with aiohttp.ClientSession(timeout=timeout_cfg) as session:
                async with session.get(url) as resp:
                    resp.raise_for_status()
                    with open(dest_path, "wb") as fp:
                        async for chunk in resp.content.iter_chunked(8192):
                            fp.write(chunk)
                            written += len(chunk)
            return written
        except Exception as e:
            print(
                f"[下载] 失败 (attempt {attempt + 1}/{_MAX_RETRIES}): {url} {e}",
                file=sys.stderr,
            )
            if attempt == _MAX_RETRIES - 1:
                raise
            await asyncio.sleep(_RETRY_INTERVAL_SECONDS)
    return 0  # 不会走到，仅安抚类型检查


async def async_download_to_dir(
    url: str,
    target_dir: Path,
    filename: Optional[str] = None,
    timeout: int = _DEFAULT_TIMEOUT_SECONDS,
) -> Optional[str]:
    """
    异步下载 url 到 target_dir 目录。

    返回本地文件的绝对路径字符串；下载失败返回 None。
    """
    if not url or not str(url).lower().startswith(("http://", "https://")):
        logger.warning("[async_download_to_dir] 非 http(s) url，跳过: %s", url)
        return None

    fname = filename or _extract_filename_from_url(url)
    target_dir.mkdir(parents=True, exist_ok=True)
    dest_path = (target_dir / fname).resolve()

    try:
        written = await _download_to_file(url, dest_path, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "[async_download_to_dir] 下载失败 url=%s dest=%s err=%s",
            url, dest_path, exc,
        )
        return None

    logger.info(
        "[async_download_to_dir] 下载完成 url=%s -> %s (%d bytes)",
        url, dest_path, written,
    )
    return str(dest_path)


async def async_download_for_task(
    url: str,
    task_id: str,
    filename: Optional[str] = None,
    root: Optional[str] = None,
    timeout: int = _DEFAULT_TIMEOUT_SECONDS,
) -> Optional[str]:
    """
    便捷封装：自动构造任务目录并下载。

    目录形如：<root>/<YYYYMMDDHHMMSS>_<task_id>/<filename>

    未显式传入 root 时，会按内置候选链自动 fallback（详见 build_task_download_dir）。
    """
    target_dir = build_task_download_dir(task_id, root=root)
    return await async_download_to_dir(
        url, target_dir, filename=filename, timeout=timeout,
    )
