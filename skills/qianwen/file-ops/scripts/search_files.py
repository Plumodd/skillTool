#!/usr/bin/env python3
"""本地文件检索：按文件名关键词、扩展名、大小、修改时间在显式根目录内打分查找。

只读，不打开文件内容做语义理解；需要语义精筛时由调用方结合上下文判断。

用法：
    python search_files.py --root <目录> [--query 关键词 可多个]
                           [--ext pdf,xlsx] [--min-mb 10] [--days 30]
                           [--max-depth 8] [--limit 50]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safety  # noqa: E402


def score(name: str, terms: list[str]) -> tuple[int, list[str]]:
    low = name.casefold()
    hits: list[str] = []
    s = 0
    for t in terms:
        if t and t.casefold() in low:
            s += 3 if low.startswith(t.casefold()) else 1
            hits.append(t)
    return s, hits


def main(argv: list[str] | None = None) -> int:
    safety.ensure_stdout_utf8()
    p = argparse.ArgumentParser(description="本地文件名检索（只读）")
    p.add_argument("--root", action="append", default=[])
    p.add_argument("--query", nargs="*", default=[])
    p.add_argument("--ext", default="", help="逗号分隔扩展名，如 pdf,xlsx")
    p.add_argument("--min-mb", type=float, default=0.0)
    p.add_argument("--days", type=int, default=0, help="近 N 天修改")
    p.add_argument("--max-depth", type=int, default=8)
    p.add_argument("--limit", type=int, default=50)
    args = p.parse_args(argv)

    roots = [str(Path(r).resolve()) for r in args.root if r.strip()]
    if not roots:
        print(json.dumps({"schema": "file-ops.search/v1",
                          "error": "必须用 --root 显式传入检索目录"}, ensure_ascii=False))
        return 1

    exts = {e.strip().lower().lstrip(".") for e in args.ext.split(",") if e.strip()}
    min_bytes = args.min_mb * 1024 * 1024
    cutoff = time.time() - args.days * 86400 if args.days > 0 else 0
    terms = [t for t in args.query if t.strip()]
    hits: list[dict] = []

    for root_str in roots:
        root = Path(root_str)
        if not root.exists():
            continue
        for f in safety.iter_files(root, max_depth=args.max_depth):
            guard = safety.classify_path(str(f), roots)
            if not guard.allowed:
                continue
            try:
                st = f.stat()
            except OSError:
                continue
            if exts and f.suffix.lower().lstrip(".") not in exts:
                continue
            if st.st_size < min_bytes:
                continue
            if cutoff and st.st_mtime < cutoff:
                continue
            s, matched = score(f.name, terms)
            if terms and s == 0:
                continue
            hits.append({
                "path": str(f),
                "name": f.name,
                "size": st.st_size,
                "mtime": time.strftime("%Y-%m-%d", time.localtime(st.st_mtime)),
                "score": s,
                "matched": matched,
            })

    hits.sort(key=lambda h: (-h["score"], -h["size"]))
    print(json.dumps({
        "schema": "file-ops.search/v1",
        "roots": [os.path.normpath(r) for r in roots],
        "query": terms,
        "ext": sorted(exts),
        "hit_count": min(len(hits), args.limit),
        "hits": hits[:args.limit],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
