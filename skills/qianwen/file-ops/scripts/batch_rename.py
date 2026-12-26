#!/usr/bin/env python3
"""批量改名方案：前缀 / 后缀 / 小写化 / 空格转连字符 / 顺序编号。

默认 dry-run 出清单；确认后 `--apply` 按清单执行，manifest 记录原名以便回滚。

用法：
    python batch_rename.py --root <目录> [--ext jpg,png]
        [--prefix 会议_] [--suffix _v2] [--lower] [--space-to-dash]
        [--seq --seq-start 1 --seq-pad 3] [--apply]

冲突命名自动追加序号，不覆盖已有文件。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safety  # noqa: E402

INVALID = re.compile(r'[\\/:*?"<>|]')


def transform(name: str, args: argparse.Namespace, seq: int) -> str:
    stem, suffix = os.path.splitext(name)
    if args.lower:
        stem = stem.lower()
    if args.space_to_dash:
        stem = re.sub(r"\s+", "-", stem).strip("-")
    if args.prefix:
        stem = f"{args.prefix}{stem}"
    if args.suffix:
        stem = f"{stem}{args.suffix}"
    if args.seq:
        width = args.seq_pad
        stem = f"{stem}-{str(seq).zfill(width)}"
    stem = INVALID.sub("_", stem)
    return f"{stem}{suffix}"


def main(argv: list[str] | None = None) -> int:
    safety.ensure_stdout_utf8()
    p = argparse.ArgumentParser(description="批量改名（默认 dry-run）")
    p.add_argument("--root", required=True)
    p.add_argument("--ext", default="")
    p.add_argument("--prefix", default="")
    p.add_argument("--suffix", default="")
    p.add_argument("--lower", action="store_true")
    p.add_argument("--space-to-dash", action="store_true")
    p.add_argument("--seq", action="store_true")
    p.add_argument("--seq-start", type=int, default=1)
    p.add_argument("--seq-pad", type=int, default=3)
    p.add_argument("--max-depth", type=int, default=3)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        print(json.dumps({"schema": "file-ops.rename/v1", "applied": False,
                          "error": "根目录不存在或不是目录"}, ensure_ascii=False))
        return 1

    exts = {e.strip().lower().lstrip(".") for e in args.ext.split(",") if e.strip()}
    plan: list[dict] = []
    skipped = {"sensitive": 0, "error": 0}
    seq = args.seq_start

    for f in safety.iter_files(root, max_depth=args.max_depth):
        guard = safety.classify_path(str(f), [str(root)])
        if not guard.allowed:
            skipped[guard.category if guard.category in skipped else "error"] = \
                skipped.get(guard.category, 0) + 1
            continue
        if exts and f.suffix.lower().lstrip(".") not in exts:
            continue
        new_name = transform(f.name, args, seq)
        seq += 1
        if new_name == f.name:
            continue
        dst = f.parent / new_name
        plan.append({"src": str(f), "dst": str(dst), "old_name": f.name,
                     "new_name": new_name, "status": "planned"})

    manifest = safety.new_manifest(str(root), "rename")
    for it in plan:
        manifest.add(it["src"], it["dst"], "rename", "batch rename")
    manifest_dir = root / ".file-ops-staging" / "manifests"
    manifest_path = manifest_dir / f"{manifest.plan_id}.json"
    manifest.to_json(manifest_path)

    result = {
        "schema": "file-ops.rename/v1",
        "applied": False,
        "requires_confirmation": True,
        "root": os.path.normpath(str(root)),
        "item_count": len(plan),
        "skipped": skipped,
        "manifest": str(manifest_path),
        "items": plan,
        "note": "确认前不得执行；重名自动加序号，不覆盖。",
    }

    if not args.apply:
        print(json.dumps(result, ensure_ascii=False))
        return 0

    executed, failed = 0, []
    used: set[str] = set()
    for it in plan:
        guard = safety.classify_path(it["src"], [str(root)])
        src, dst = Path(it["src"]), Path(it["dst"])
        if not guard.allowed or not src.exists():
            failed.append({"src": it["src"], "reason": guard.reason})
            continue
        dst_key = os.path.normcase(str(dst))
        if dst_key in used or dst.exists():
            stem, suffix = os.path.splitext(dst.name)
            i = 2
            while True:
                candidate = dst.parent / f"{stem}-{i}{suffix}"
                if os.path.normcase(str(candidate)) not in used and not candidate.exists():
                    dst = candidate
                    break
                i += 1
        try:
            src.rename(dst)
            it["dst"], it["status"] = str(dst), "renamed"
            used.add(os.path.normcase(str(dst)))
            executed += 1
        except OSError as exc:
            failed.append({"src": it["src"], "reason": str(exc)})

    manifest.applied = True
    manifest.to_json(manifest_path)
    result.update(applied=True, executed=executed, failed=failed)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
