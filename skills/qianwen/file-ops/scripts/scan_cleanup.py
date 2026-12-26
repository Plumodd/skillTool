#!/usr/bin/env python3
"""只读扫描：在显式传入的根目录内列出可清理候选（缓存 / 临时 / 下载残留 /
陈旧文件 / 大文件）。

本脚本只出清单，不删除、不移动任何文件。确认后的处置由调用方按
`references/safety-and-rollback.md` 走暂存区流程。

用法：
    python scan_cleanup.py --root <目录> [--mode cache,temporary,large,stale]
                           [--large-mb 200] [--stale-days 180] [--max-depth 6]
                           [--limit 500]

`--root` 可重复传入；所有路径必须落在这些根目录内，脚本不展开用户主目录。
stdout 为一行 JSON；stderr 仅诊断信息。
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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="只读扫描可清理候选，不执行删除")
    p.add_argument("--root", action="append", default=[], help="待扫描根目录，可重复；必须显式传入")
    p.add_argument("--mode", default="cache,temporary,download_residue,large,stale",
                   help="逗号分隔：cache,temporary,download_residue,large,stale,all")
    p.add_argument("--large-mb", type=float, default=200.0, help="大文件阈值 MB")
    p.add_argument("--stale-days", type=int, default=180, help="陈旧文件未修改天数")
    p.add_argument("--max-depth", type=int, default=6)
    p.add_argument("--limit", type=int, default=500)
    p.add_argument("--min-age-days", type=int, default=1, help="残留/临时文件最小天数")
    return p.parse_args(argv)


def age_days(path: Path, now: float) -> float:
    try:
        return (now - path.stat().st_mtime) / 86400
    except OSError:
        return 0.0


def main(argv: list[str] | None = None) -> int:
    safety.ensure_stdout_utf8()
    args = parse_args(argv)
    roots = [str(Path(r).resolve()) for r in args.root if r.strip()]
    if not roots:
        print(json.dumps({"schema": "file-ops.cleanup/v1", "applied": False,
                          "error": "必须用 --root 显式传入待扫描目录，脚本不猜测用户目录"},
                         ensure_ascii=False))
        return 1

    modes = set() if args.mode == "all" else {m.strip() for m in args.mode.split(",") if m.strip()}
    now = time.time()
    large_bytes = args.large_mb * 1024 * 1024
    candidates: list[dict] = []
    skipped = {"outside_root": 0, "sensitive": 0, "system": 0, "error": 0}
    breakdown: dict[str, int] = {}

    for root_str in roots:
        root = Path(root_str)
        if not root.exists():
            skipped["error"] += 1
            continue
        for f in safety.iter_files(root, max_depth=args.max_depth):
            if len(candidates) >= args.limit:
                break
            try:
                st = f.stat()
            except OSError:
                skipped["error"] += 1
                continue
            guard = safety.classify_path(str(f), roots)
            if not guard.allowed:
                skipped[guard.category if guard.category in skipped else "error"] = \
                    skipped.get(guard.category, 0) + 1
                continue

            suffix = f.suffix.lower()
            name = f.name.casefold()
            parent = f.parent.name.casefold()
            age = age_days(f, now)
            item: dict | None = None

            if "cache" in modes and parent in safety.CACHE_DIR_NAMES and \
                    parent not in safety.CACHE_SENSITIVE_COMPONENTS:
                item = {"path": str(f), "size": st.st_size, "reason": "可再生缓存目录内文件",
                        "category": "cache", "age_days": round(age, 1)}
            elif "temporary" in modes and suffix in safety.TEMPORARY_SUFFIXES and age >= args.min_age_days:
                item = {"path": str(f), "size": st.st_size, "reason": "临时后缀残留",
                        "category": "temporary", "age_days": round(age, 1)}
            elif "download_residue" in modes and suffix in safety.DOWNLOAD_RESIDUE_SUFFIXES and age >= args.min_age_days:
                item = {"path": str(f), "size": st.st_size, "reason": "未完成下载残留",
                        "category": "download_residue", "age_days": round(age, 1)}
            elif "large" in modes and st.st_size >= large_bytes:
                item = {"path": str(f), "size": st.st_size, "reason": "大文件（逐项确认）",
                        "category": "large", "age_days": round(age, 1)}
            elif "stale" in modes and age >= args.stale_days:
                item = {"path": str(f), "size": st.st_size, "reason": "长期未修改（需人工确认价值）",
                        "category": "stale", "age_days": round(age, 1)}

            if item:
                candidates.append(item)
                breakdown[item["category"]] = breakdown.get(item["category"], 0) + 1

    total_bytes = sum(c["size"] for c in candidates)
    result = {
        "schema": "file-ops.cleanup/v1",
        "applied": False,
        "requires_confirmation": True,
        "roots": [os.path.normpath(r) for r in roots],
        "modes": sorted(modes),
        "large_threshold_mb": args.large_mb,
        "stale_days": args.stale_days,
        "candidate_count": len(candidates),
        "reclaimable_bytes_estimate": total_bytes,
        "breakdown": breakdown,
        "skipped": skipped,
        "candidates": candidates,
        "note": "仅为方案估算值；确认前不得删除或移动。大文件与陈旧文件须逐项确认。",
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
