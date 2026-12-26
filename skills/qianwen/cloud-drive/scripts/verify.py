#!/usr/bin/env python3
"""下载/搬运后校验：比对文件大小与哈希（sha1 / md5）。

用法：
    python verify.py --file <路径> [--expect-size 12345]
                     [--expect-sha1 <hex>] [--expect-md5 <hex>]

只读取文件，不修改任何内容。stdout 为一行 JSON。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

CHUNK = 1 << 20


def digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as fp:
        while True:
            chunk = fp.read(CHUNK)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    p = argparse.ArgumentParser(description="文件大小与哈希校验")
    p.add_argument("--file", required=True)
    p.add_argument("--expect-size", type=int, default=None)
    p.add_argument("--expect-sha1", default=None)
    p.add_argument("--expect-md5", default=None)
    args = p.parse_args(argv)

    f = Path(args.file)
    if not f.exists() or not f.is_file():
        print(json.dumps({"ok": False, "error": "文件不存在"}, ensure_ascii=False))
        return 1

    size = f.stat().st_size
    result: dict = {"file": str(f), "size": size, "checks": {}}
    ok = True

    if args.expect_size is not None:
        match = size == args.expect_size
        ok &= match
        result["checks"]["size"] = {"expected": args.expect_size, "actual": size, "match": match}

    if args.expect_sha1:
        actual = digest(f, "sha1")
        match = actual == args.expect_sha1.lower()
        ok &= match
        result["checks"]["sha1"] = {"expected": args.expect_sha1.lower(), "actual": actual, "match": match}

    if args.expect_md5:
        actual = digest(f, "md5")
        match = actual == args.expect_md5.lower()
        ok &= match
        result["checks"]["md5"] = {"expected": args.expect_md5.lower(), "actual": actual, "match": match}

    result["ok"] = ok
    print(json.dumps(result, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
