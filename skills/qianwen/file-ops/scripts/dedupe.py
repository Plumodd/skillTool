#!/usr/bin/env python3
"""重复文件识别：先按大小分组，再对同大小文件做哈希比对，输出重复组方案。

只出方案，不删除。默认保留：路径最短、修改时间最早的一份；其余列入
`duplicates`，确认后由暂存区流程处置（见 safety.py / references）。

用法：
    python dedupe.py --root <目录> [--min-size-kb 1] [--hash sha1|md5]
                     [--max-depth 6] [--limit-groups 200]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safety  # noqa: E402

CHUNK = 1 << 20


def hash_file(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as fp:
        while True:
            chunk = fp.read(CHUNK)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def keeper_key(path: Path):
    try:
        st = path.stat()
        return (len(path.parts), st.st_mtime, str(path).casefold())
    except OSError:
        return (len(path.parts), 0, str(path).casefold())


def main(argv: list[str] | None = None) -> int:
    safety.ensure_stdout_utf8()
    p = argparse.ArgumentParser(description="重复文件识别（只读出方案）")
    p.add_argument("--root", action="append", default=[])
    p.add_argument("--min-size-kb", type=float, default=1.0)
    p.add_argument("--hash", choices=("sha1", "md5"), default="sha1")
    p.add_argument("--max-depth", type=int, default=6)
    p.add_argument("--limit-groups", type=int, default=200)
    args = p.parse_args(argv)

    roots = [str(Path(r).resolve()) for r in args.root if r.strip()]
    if not roots:
        print(json.dumps({"schema": "file-ops.dedupe/v1", "applied": False,
                          "error": "必须用 --root 显式传入目录"}, ensure_ascii=False))
        return 1

    min_bytes = args.min_size_kb * 1024
    by_size: dict[int, list[Path]] = defaultdict(list)
    skipped = {"sensitive": 0, "error": 0}

    for root_str in roots:
        root = Path(root_str)
        if not root.exists():
            continue
        for f in safety.iter_files(root, max_depth=args.max_depth):
            guard = safety.classify_path(str(f), roots)
            if not guard.allowed:
                skipped[guard.category if guard.category in skipped else "error"] = \
                    skipped.get(guard.category, 0) + 1
                continue
            try:
                size = f.stat().st_size
            except OSError:
                skipped["error"] += 1
                continue
            if size >= min_bytes:
                by_size[size].append(f)

    groups: list[dict] = []
    for size, files in by_size.items():
        if len(files) < 2:
            continue
        by_hash: dict[str, list[Path]] = defaultdict(list)
        for f in files:
            try:
                by_hash[hash_file(f, args.hash)].append(f)
            except OSError:
                skipped["error"] += 1
        for digest, members in by_hash.items():
            if len(members) < 2:
                continue
            members.sort(key=keeper_key)
            keep = members[0]
            groups.append({
                "hash": digest,
                "size": size,
                "keeper": str(keep),
                "duplicates": [str(m) for m in members[1:]],
            })
            if len(groups) >= args.limit_groups:
                break
        if len(groups) >= args.limit_groups:
            break

    duplicate_bytes = sum(g["size"] * len(g["duplicates"]) for g in groups)
    print(json.dumps({
        "schema": "file-ops.dedupe/v1",
        "applied": False,
        "requires_confirmation": True,
        "roots": [os.path.normpath(r) for r in roots],
        "hash_algo": args.hash,
        "group_count": len(groups),
        "duplicate_count": sum(len(g["duplicates"]) for g in groups),
        "reclaimable_bytes_estimate": duplicate_bytes,
        "groups": groups,
        "skipped": skipped,
        "note": "保留项为策略建议，最终保留哪一份须向用户说明后确认。",
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
