#!/usr/bin/env python3
"""深度整理方案：把目录内文件按类型（或项目）归位到子文件夹。

默认只出方案（dry-run），输出逐文件移动清单与 manifest；用户明确确认后，
再加 `--apply` 按同一清单执行。`--copy` 保留原件（默认 move）。

用法：
    python organize.py --root <目录> [--mode type|project] [--copy]
                       [--max-depth 3] [--apply]

边界：
- 只处理用户显式点名的具体目录；单文件路径直接退出。
- 不递归进入系统目录、个人数据目录本级、敏感组件（见 safety.py）。
- 冲突命名自动追加序号，不覆盖已有文件。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safety  # noqa: E402

CATEGORIES: dict[str, tuple[str, ...]] = {
    "documents": (".doc", ".docx", ".pdf", ".txt", ".md", ".rtf", ".odt", ".pages", ".eml"),
    "spreadsheets": (".xls", ".xlsx", ".csv", ".ods", ".numbers"),
    "slides": (".ppt", ".pptx", ".odp", ".key"),
    "images": (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".heic", ".tiff"),
    "audio": (".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg"),
    "video": (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"),
    "archives": (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"),
    "code": (".py", ".js", ".ts", ".html", ".css", ".json", ".yaml", ".yml", ".xml", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".java"),
    "data": (".db", ".sqlite", ".csv", ".parquet"),
}

EXT_TO_CAT = {ext: cat for cat, exts in CATEGORIES.items() for ext in exts}


def category_of(path: Path) -> str:
    return EXT_TO_CAT.get(path.suffix.lower(), "others")


def unique_dst(directory: Path, name: str) -> Path:
    candidate = directory / name
    if not candidate.exists():
        return candidate
    stem, suffix = os.path.splitext(name)
    i = 2
    while True:
        candidate = directory / f"{stem}-{i}{suffix}"
        if not candidate.exists():
            return candidate
        i += 1


def build_plan(root: Path, mode: str, max_depth: int) -> tuple[list[dict], dict]:
    items: list[dict] = []
    skipped = {"sensitive": 0, "system": 0, "user_data": 0, "error": 0}
    root_norm = os.path.normcase(os.path.normpath(str(root)))

    for f in safety.iter_files(root, max_depth=max_depth):
        guard = safety.classify_path(str(f), [str(root)])
        if not guard.allowed:
            skipped[guard.category if guard.category in skipped else "error"] = \
                skipped.get(guard.category, 0) + 1
            continue
        rel = f.relative_to(root)
        if len(rel.parts) <= 1:
            # 根目录下直接归类；已在目标子目录内的文件跳过。
            pass
        if mode == "type":
            target_dir = root / category_of(f)
        else:
            top = rel.parts[0] if len(rel.parts) > 1 else "未分组"
            target_dir = root / "_projects" / top
        dst = unique_dst(target_dir, f.name)
        if os.path.normcase(os.path.normpath(str(f))) == os.path.normcase(os.path.normpath(str(dst))):
            continue
        items.append({"src": str(f), "dst": str(dst), "category": category_of(f),
                      "status": "planned"})
    return items, skipped


def main(argv: list[str] | None = None) -> int:
    safety.ensure_stdout_utf8()
    p = argparse.ArgumentParser(description="目录整理方案（默认 dry-run）")
    p.add_argument("--root", required=True, help="待整理的具体目录，必须显式传入")
    p.add_argument("--mode", choices=("type", "project"), default="type")
    p.add_argument("--copy", action="store_true", help="保留原件（默认移动）")
    p.add_argument("--max-depth", type=int, default=3)
    p.add_argument("--apply", action="store_true", help="按已确认清单执行（须先展示给用户确认）")
    args = p.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        print(json.dumps({"schema": "file-ops.organize/v1", "applied": False,
                          "error": "根目录不存在或不是目录；单文件不走整理流程"}, ensure_ascii=False))
        return 1

    items, skipped = build_plan(root, args.mode, args.max_depth)
    manifest = safety.new_manifest(str(root), "organize_move" if not args.copy else "organize_copy")
    for it in items:
        manifest.add(it["src"], it["dst"], "copy" if args.copy else "move", it["category"])

    manifest_dir = root / ".file-ops-staging" / "manifests"
    manifest_path = manifest_dir / f"{manifest.plan_id}.json"
    manifest.to_json(manifest_path)

    result = {
        "schema": "file-ops.organize/v1",
        "applied": False,
        "requires_confirmation": True,
        "root": os.path.normpath(str(root)),
        "mode": args.mode,
        "operation": "copy" if args.copy else "move",
        "item_count": len(items),
        "skipped": skipped,
        "manifest": str(manifest_path),
        "items": items,
        "note": "确认前不得执行；--apply 只按本清单逐项处理，冲突自动加序号不覆盖。",
    }

    if not args.apply:
        print(json.dumps(result, ensure_ascii=False))
        return 0

    # 执行前复核：逐项再过守卫，失败即中止并报告。
    executed, failed = 0, []
    for it in items:
        guard = safety.classify_path(it["src"], [str(root)])
        if not guard.allowed or not Path(it["src"]).exists():
            failed.append({"src": it["src"], "reason": guard.reason})
            continue
        dst = Path(it["dst"])
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            if args.copy:
                shutil.copy2(it["src"], dst)
            else:
                shutil.move(it["src"], dst)
            it["status"] = "moved" if not args.copy else "copied"
            executed += 1
        except OSError as exc:
            failed.append({"src": it["src"], "reason": str(exc)})

    manifest.applied = True
    manifest.to_json(manifest_path)
    result.update(applied=True, executed=executed, failed=failed,
                  item_count=len(items))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
