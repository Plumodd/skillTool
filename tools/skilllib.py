# -*- coding: utf-8 -*-
"""skillTool 自包含技能库：扫描、指纹、索引。规范见 docs/specs/merge-family-spec.md

库内模式：只扫描本库 skills\\<vendor>\\ 下的技能，不依赖、不引用任何库外目录。
库根解析：环境变量 SKILL_LIB_ROOT 优先；否则取本脚本所在 tools\\ 目录的上一级。
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

CONFIG_NAME = "skilllib.config.json"
_SCRIPT_DIR = Path(__file__).resolve().parent


def _resolve_root() -> Path:
    env = os.environ.get("SKILL_LIB_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    # tools/ 位于 <lib>/tools/，上溯一级即库根，不写死盘符
    return _SCRIPT_DIR.parent.resolve()


ROOT = _resolve_root()
CONFIG_PATH = _SCRIPT_DIR / CONFIG_NAME


def _load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


CONFIG = _load_config()


def _cfg(section: str, key: str, default=None):
    sec = CONFIG.get(section)
    if isinstance(sec, dict):
        return sec.get(key, default)
    return default


SKILLS_DIR = ROOT / "skills"
TOOLKITS_DIR = ROOT / "toolkits"
DOCS_DIR = ROOT / "docs"
INDEX_DIR = ROOT / "index"
MANIFEST_DIR = ROOT / "manifests"
ARCHIVE_DIR = ROOT / _cfg("archive", "dir", "archive")
ARCHIVE_PREFIX = _cfg("archive", "prefix", "作废_")

_limits = CONFIG.get("limits", {}) if isinstance(CONFIG.get("limits"), dict) else {}
MAX_FILE_MB = _limits.get("file_size_mb", 20)
SKILL_MD_MAX_LINES = _limits.get("skill_md_max_lines", 500)
DESC_MIN_CHARS = _limits.get("description_min_chars", 20)
DIR_SIZE_MB_LIMIT = _limits.get("dir_size_mb", 8)

_scan = CONFIG.get("scan", {}) if isinstance(CONFIG.get("scan"), dict) else {}
EXCLUDE_DIRS = set(_scan.get("exclude_dirs", [
    "node_modules", ".venv", "venv", "env", "__pycache__", ".git", ".cache",
    ".tmp", "dist", "build", "site-packages", ".idea", ".pytest_cache",
]))
EXCLUDE_SUFFIXES = set(_scan.get("exclude_suffixes", [
    ".pyc", ".pyo", ".log", ".tmp", ".whl", ".exe", ".msi",
    ".zip", ".7z", ".mp4", ".mov", ".mkv", ".pem", ".key",
]))
EXCLUDE_NAMES = set(_scan.get("exclude_names", [
    ".env", "auth.json", "credentials.json", "id_rsa", "id_ed25519", ".netrc",
]))
OWN_EXCLUDE_NAMES = set(_scan.get("own_exclude_names", [
    "README.md", "INSTALL.md", "CHANGELOG.md", "QUICK_REFERENCE.md",
]))

VENDORS: dict[str, str] = CONFIG.get("vendors", {}) if isinstance(CONFIG.get("vendors"), dict) else {}

_supp = CONFIG.get("suppressed", {}) if isinstance(CONFIG.get("suppressed"), dict) else {}
SUPPRESSED_PATHS = {p.replace("\\", "/").lower() for p in _supp.get("paths", [])}
OUT_LIB_PATTERNS: list[str] = CONFIG.get("out_of_library_paths", [])

# 库内模式：源即目标，扫描本库自己的 skills\<vendor>\ 目录
SKILL_SOURCES = [(vendor, SKILLS_DIR / vendor) for vendor in sorted(VENDORS)]

OWN_PREFIXES = ("own-", "own-")


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def count_skill_files(root: Path) -> int:
    if not root.exists():
        return 0
    n = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        if "SKILL.md" in filenames:
            n += 1
    return n


def sha1_file(path: Path, limit_mb: int = MAX_FILE_MB) -> str | None:
    try:
        if path.stat().st_size > limit_mb * 1048576:
            return None
        h = hashlib.sha1()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _keep(path: Path) -> bool:
    if path.is_symlink():
        return False
    if path.name.lower() in EXCLUDE_NAMES:
        return False
    if any(part in EXCLUDE_DIRS for part in path.parts):
        return False
    if path.suffix.lower() in EXCLUDE_SUFFIXES:
        return False
    try:
        if path.stat().st_size > MAX_FILE_MB * 1048576:
            return False
    except OSError:
        return False
    return True


def walk_files(src: Path, own: bool = False):
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            p = Path(dirpath) / name
            if own and name in OWN_EXCLUDE_NAMES:
                continue
            if _keep(p):
                yield p


def fingerprint(src: Path, own: bool = False) -> dict:
    entries, total = [], 0
    for f in sorted(walk_files(src, own=own)):
        h = sha1_file(f)
        if h is None:
            continue
        rel = f.relative_to(src).as_posix()
        size = f.stat().st_size
        total += size
        entries.append([rel, size, h])
    payload = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return {
        "fingerprint": hashlib.sha1(payload).hexdigest(),
        "files": len(entries),
        "size_kb": round(total / 1024, 1),
    }


def iter_skill_dirs(root: Path):
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        if "SKILL.md" in filenames:
            yield Path(dirpath)
            dirnames[:] = []


def parse_front(text: str) -> dict:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    out, cur = {}, None
    for raw in m.group(1).splitlines():
        if not raw.strip():
            continue
        if raw[:1] in (" ", "\t") and cur:
            out[cur] = (out[cur] + " " + raw.strip()).strip()
            continue
        if ":" in raw:
            k, v = raw.split(":", 1)
            cur = k.strip()
            out[cur] = v.strip().strip('"').strip("'")
    return out


def is_suppressed(d: Path) -> bool:
    """停用/已合并目录：命中 suppressed.paths 或带归档前缀，扫描必须跳过。"""
    try:
        rel = d.relative_to(ROOT).as_posix().lower()
    except ValueError:
        return True
    if rel in SUPPRESSED_PATHS:
        return True
    if d.name.startswith(ARCHIVE_PREFIX):
        return True
    return False


def copy_skill(src: Path, dst: Path, own: bool = False) -> int:
    src = src.resolve()
    dst = dst.resolve()
    # 安全红线：源与目标为同一目录时绝不删除、绝不覆盖
    if src == dst:
        return 0
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    count = 0
    for f in walk_files(src, own=own):
        rel = f.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, target)
        count += 1
    return count


def scan_skills() -> list[dict]:
    records = []
    for vendor, root in SKILL_SOURCES:
        if not root.exists():
            continue
        for d in iter_skill_dirs(root):
            if is_suppressed(d):
                continue
            name = d.name
            own = vendor == "own"
            fp = fingerprint(d, own=own)
            records.append({
                "kind": "skill", "vendor": vendor, "name": name, "tier": "own" if own else "vendor",
                "own": own,
                "source": str(d), "path": f"skills\\{vendor}\\{name}",
                "files": fp["files"], "size_kb": fp["size_kb"],
                "fingerprint": fp["fingerprint"], "status": "new",
                "sources": [str(d)], "duplicate_of": "",
            })
    return records


def migrate_skills(records: list[dict], apply: bool) -> dict:
    seen: dict[str, dict] = {}
    stats = {"copied": 0, "deduped": 0, "unchanged": 0, "conflict": 0, "errors": []}
    for r in records:
        fp = r["fingerprint"]
        if fp in seen:
            first = seen[fp]
            r["status"] = "dup"
            r["duplicate_of"] = first["path"]
            first["sources"].append(r["source"])
            first.setdefault("also", []).append(f"{r['vendor']}:{r['source']}")
            stats["deduped"] += 1
            if apply:
                r["path"] = first["path"]
            continue
        seen[fp] = r

        src = Path(r["source"]).resolve()
        dst = (ROOT / r["path"]).resolve()
        own = r.get("own", False)

        # 安全红线：源与目标为同一目录（库内自包含模式的常态），判 unchanged，绝不 rmtree
        if src == dst:
            r["status"] = "unchanged"
            stats["unchanged"] += 1
            continue

        if dst.exists():
            existing = fingerprint(dst, own=own)
            if existing["fingerprint"] == fp:
                r["status"] = "unchanged"
                stats["unchanged"] += 1
                continue
            alt = dst.with_name(f"{dst.name}-2")
            r["path"] = f"skills\\{r['vendor']}\\{alt.name}"
            r["status"] = "conflict"
            stats["conflict"] += 1
            dst = alt
        if apply:
            try:
                copy_skill(src, dst, own=own)
                stats["copied"] += 1
            except Exception as exc:  # noqa: BLE001
                r["status"] = "error"
                stats["errors"].append(f"{r['source']}: {exc}")
        else:
            stats["copied"] += 1
    return stats


def adopt_toolkits(apply: bool) -> list[dict]:
    recs = []
    if not TOOLKITS_DIR.exists():
        return recs
    for src in sorted(p for p in TOOLKITS_DIR.iterdir() if p.is_dir()):
        dst = TOOLKITS_DIR / src.name
        rec = {"kind": "toolkit", "vendor": "own", "name": src.name, "tier": "own",
               "source": str(src), "path": f"toolkits\\{src.name}", "status": "unchanged"}
        if dst.exists():
            rec["status"] = "unchanged"
        recs.append(rec)
    return recs


def iter_docs(root: Path):
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            if not name.lower().endswith(".md"):
                continue
            yield Path(dirpath) / name


def migrate_docs(apply: bool) -> tuple[list[dict], dict]:
    records, seen = [], {}
    stats = {"copied": 0, "deduped": 0, "unchanged": 0, "errors": []}
    # 库内模式：只盘点 docs\ 已有文档，不从库外复制
    for f in sorted(iter_docs(DOCS_DIR)):
        h = sha1_file(f)
        if h is None:
            continue
        rel = f.relative_to(ROOT).as_posix()
        rec = {"kind": "doc", "vendor": "docs", "name": f.name, "tier": "doc",
               "source": str(f), "path": rel, "fingerprint": h,
               "files": 1, "size_kb": round(f.stat().st_size / 1024, 1),
               "status": "unchanged", "sources": [str(f)], "duplicate_of": ""}
        if h in seen:
            rec["status"] = "dup"
            rec["duplicate_of"] = seen[h]
            stats["deduped"] += 1
        else:
            seen[h] = rel
            stats["unchanged"] += 1
        records.append(rec)
    return records, stats


def scan_out_of_library(skill_dir: Path) -> list[tuple[str, str]]:
    """扫描技能目录内 .md/.py，命中库外路径占位符即返回 (相对路径, 命中模式)。"""
    hits: list[tuple[str, str]] = []
    for f in sorted(skill_dir.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in (".md", ".py"):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pat in OUT_LIB_PATTERNS:
            if pat and pat in text:
                try:
                    rel = f.relative_to(ROOT).as_posix()
                except ValueError:
                    rel = str(f)
                hits.append((rel, pat))
                break
    return hits


def write_index(skill_recs, toolkit_recs, doc_recs, stamp: str) -> None:
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    rows = skill_recs + toolkit_recs + doc_recs
    csv_path = INDEX_DIR / "inventory.csv"
    fields = ["kind", "vendor", "name", "tier", "path", "source", "sources",
              "files", "size_kb", "fingerprint", "status", "migrated_at"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r = dict(r)
            r["sources"] = ";".join(r.get("sources", []))
            r["migrated_at"] = stamp
            w.writerow(r)

    lines = [f"# INVENTORY · 技能与文档汇总", "",
             f"> 生成时间：{stamp} ｜ 库内自包含模式 ｜ 配置：`tools/skilllib.config.json`", ""]
    lines += ["## 技能（按 vendor）", "",
              "| vendor | 发现 | 唯一收录 | 体积 MB | 重复 |",
              "|---|---|---|---|---|"]
    for vendor in sorted({r["vendor"] for r in skill_recs}):
        rs = [r for r in skill_recs if r["vendor"] == vendor]
        uniq = [r for r in rs if r["status"] != "dup"]
        mb = round(sum(r.get("size_kb", 0) for r in uniq) / 1024, 1)
        lines.append(f"| {vendor} | {len(rs)} | {len(uniq)} | {mb} | {len(rs) - len(uniq)} |")
    lines += ["", "## 文档", "", f"- 文档条目：{len(doc_recs)}（去重 {sum(1 for r in doc_recs if r['status'] == 'dup')}）", ""]
    lines += ["## 工具包", ""]
    for r in toolkit_recs:
        lines.append(f"- `{r['path']}`（{r.get('status', '')}）")
    conflicts = [r for r in skill_recs + doc_recs if r["status"] == "conflict"]
    lines += ["", "## 待处理", ""]
    if conflicts:
        for r in conflicts:
            lines.append(f"- 冲突：`{r['path']}` ← `{r['source']}`")
    else:
        lines.append("- 无冲突。")
    (INDEX_DIR / "INVENTORY.md").write_text("\n".join(lines), encoding="utf-8")


def write_manifest(stamp: str, payload: dict) -> Path:
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    p = MANIFEST_DIR / f"manifest-{stamp.replace(':', '').replace('+', '_')}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p
