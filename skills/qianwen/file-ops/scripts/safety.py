"""安全护栏：范围守卫、敏感目录识别、操作清单（manifest）与回滚。

本模块被 scan_cleanup / organize / batch_rename / dedupe 复用。
核心顺序（强制，见 SKILL.md「安全护栏」一节）：

1. 先出清单（dry-run，只读）；
2. 调用方把清单呈现给用户并取得明确确认；
3. 可恢复优先：默认移入暂存区（staging）而非永久删除；
4. 任何时候都不对系统目录、受保护应用目录、个人数据目录递归删除；
5. 每一步操作写入 manifest，可用 `rollback.py` 按清单还原。

所有待处理根目录都必须由调用方作为参数显式传入；脚本内部不猜测、不展开
用户主目录，不读取任何凭据文件。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

# ---------------------------------------------------------------------------
# 守卫规则
# ---------------------------------------------------------------------------

# Windows 稳定系统根目录名（跨版本语义明确）；厂商目录不列入，避免漏判。
SYSTEM_ROOT_NAMES = frozenset({
    "$getcurrent", "$recycle.bin", "$sysreset", "$windows.~bt", "$windows.~ws",
    "$winreagent", "boot", "config.msi", "documents and settings", "efi", "esd",
    "msocache", "onedrivetemp", "perflogs", "program files", "program files (x86)",
    "programdata", "recovery", "recoveryimage", "system volume information",
    "windows", "windows.old",
})

# 缓存目录下即便命中缓存名也不得清理的敏感组件（账号状态、会话、站点数据）。
CACHE_SENSITIVE_COMPONENTS = frozenset({
    "application support", "cookies", "databases", "extensions", "history",
    "indexeddb", "local storage", "login data", "sessions", "sync data",
    "web data",
})

# 个人数据目录名：本级不做递归删除；其子目录经用户点名后可处理。
USER_DATA_DIR_NAMES = frozenset({
    "desktop", "documents", "downloads", "pictures", "videos", "music",
    "contacts", "favorites", "onedrive",
})

# 凭据 / 敏感文件：扫描与整理一律跳过，不读取、不上报内容。
SENSITIVE_FILE_PATTERNS = (
    re.compile(r"\.env(\..+)?$", re.I),
    re.compile(r"(^|[\s._-])(token|cookie|credentials?|secret|password|auth)([\s._-]|$)", re.I),
    re.compile(r"\.(key|pem|pfx|p12|keystore)$", re.I),
)

# 可再生缓存 / 临时后缀与目录名（候选判定只依据高置信名称与后缀）。
CACHE_DIR_NAMES = frozenset({
    "cache", "cache_tmp", "caches", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "node_modules", ".venv", "venv", "tmp", "temp", "logs", "log",
})
TEMPORARY_SUFFIXES = (".tmp", ".temp")
DOWNLOAD_RESIDUE_SUFFIXES = (
    ".crdownload", ".part", ".partial", ".download", ".aria2", ".opdownload",
)
RECYCLABLE_SUFFIXES = (".blend1", ".bak", ".old")


@dataclass(slots=True)
class GuardDecision:
    allowed: bool
    reason: str
    category: str  # system / protected_app / user_data / sensitive / outside_root / ok


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def is_drive_root(path: str) -> bool:
    drive, tail = os.path.splitdrive(os.path.normpath(path))
    return bool(re.fullmatch(r"[A-Za-z]:", drive or "")) and tail in ("", "\\")


def classify_path(path: str, roots: Iterable[str]) -> GuardDecision:
    """判断单个路径是否允许进入可执行清单。

    `roots` 是本轮显式传入的待处理根目录；路径必须落在某个 root 之内。
    """
    p = _norm(path)
    root_norms = [_norm(r) for r in roots if r.strip()]
    inside = any(p == r or p.startswith(r + os.sep) for r in root_norms)
    if not inside:
        return GuardDecision(False, "路径不在显式传入的根目录内", "outside_root")

    parts = [x for x in re.split(r"[\\/]", p) if x]
    if is_drive_root(path):
        return GuardDecision(False, "盘符根目录禁止递归操作", "system")

    first = parts[0].casefold() if parts else ""
    if first in SYSTEM_ROOT_NAMES:
        return GuardDecision(False, "命中 Windows 稳定系统根目录", "system")
    if first in USER_DATA_DIR_NAMES:
        # 个人数据目录本级不递归删除；子目录由调用方点名后另行判断。
        if len(parts) <= 2:
            return GuardDecision(False, "个人数据目录本级禁止递归删除", "user_data")

    name = Path(path).name.casefold()
    if name in CACHE_SENSITIVE_COMPONENTS:
        return GuardDecision(False, "缓存目录下的敏感组件（会话/站点数据/凭据）", "sensitive")
    if any(rx.search(Path(path).name) for rx in SENSITIVE_FILE_PATTERNS):
        return GuardDecision(False, "凭据或敏感文件，跳过", "sensitive")

    # 链接 / junction / 云占位：不跟随，避免越界。
    try:
        st = os.stat(path, follow_symlinks=False)
        if os.path.islink(path) or getattr(st, "st_file_attributes", 0) & 0x400:
            return GuardDecision(False, "重解析点 / 链接，不跟随", "protected_app")
    except OSError:
        return GuardDecision(False, "无法读取属性，跳过", "sensitive")

    return GuardDecision(True, "在显式根目录内且未命中守卫", "ok")


def iter_files(root: Path, *, max_depth: int | None = None) -> Iterator[Path]:
    """只读遍历；不跟随符号链接与 junction，跳过不可访问项。"""
    root = root.resolve()
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        depth = len(cur.parts) - base_depth
        if max_depth is not None and depth >= max_depth:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames if not os.path.islink(os.path.join(dirpath, d))]
        for fn in filenames:
            yield cur / fn


def is_sensitive_name(name: str) -> bool:
    return any(rx.search(name) for rx in SENSITIVE_FILE_PATTERNS)


# ---------------------------------------------------------------------------
# 清单（manifest）与暂存回滚
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class Manifest:
    plan_id: str
    created_at: str
    root: str
    operation: str  # cleanup_staging / organize_move / rename
    items: list[dict] = field(default_factory=list)
    applied: bool = False

    def add(self, src: str, dst: str | None, action: str, reason: str) -> None:
        self.items.append({
            "src": os.path.normpath(src),
            "dst": os.path.normpath(dst) if dst else None,
            "action": action,
            "reason": reason,
            "status": "planned",
        })

    def to_json(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({
                "schema": "file-ops.manifest/v1",
                "plan_id": self.plan_id,
                "created_at": self.created_at,
                "root": self.root,
                "operation": self.operation,
                "applied": self.applied,
                "items": self.items,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path


def new_manifest(root: str, operation: str) -> Manifest:
    return Manifest(
        plan_id=time.strftime("%Y%m%d%H%M%S"),
        created_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
        root=os.path.normpath(root),
        operation=operation,
    )


def staging_dir(root: str) -> Path:
    """暂存区放在待处理根目录下的隐藏目录；不写库外路径。"""
    return Path(root) / ".file-ops-staging"


def stage_move(manifest_path: Path, index: int) -> dict:
    """把清单中第 index 项移入暂存区（可恢复），更新状态。"""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    item = data["items"][index]
    src = Path(item["src"])
    if not src.exists():
        item["status"] = "missing"
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return item

    stage = staging_dir(data["root"]) / time.strftime("%Y%m%d") / src.name
    stage.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(stage))
    item["dst"] = str(stage)
    item["status"] = "staged"
    data["applied"] = True
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return item


def rollback(manifest_path: Path) -> list[dict]:
    """按清单把已暂存 / 已移动的项还原到原位置。"""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored: list[dict] = []
    for item in data["items"]:
        if item["status"] not in ("staged", "moved"):
            continue
        dst = Path(item["dst"]) if item["dst"] else None
        src = Path(item["src"])
        if dst and dst.exists():
            src.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(src))
            item["status"] = "restored"
            restored.append(item)
        else:
            item["status"] = "restore_missing"
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return restored


def ensure_stdout_utf8() -> None:
    """Windows 控制台 UTF-8；替代旧成员里缺失的 _encoding_fix。"""
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
