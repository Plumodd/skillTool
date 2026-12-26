#!/usr/bin/env python3
"""通用下载执行器：断点续传、限速、重试与完成后校验。

纯标准库；不内置任何凭据，URL 与目标路径由调用方传入。

用法：
    python download.py --url <URL> --out <本地路径>
        [--rate-limit-kbps 512] [--retries 3] [--timeout 45]
        [--expect-size 12345] [--expect-sha1 <hex>] [--expect-md5 <hex>]

- 中途产物落在 `<out>.part`，全部成功且（如有）校验通过后才改名为 `out`。
- 支持 HTTP Range 断点续传；服务端不支持续传时自动重头开始。
- 不做网页解析、不嗅探页面资源；那是 browser-automation 族的职责。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

CHUNK = 1 << 16
MAX_REDIRECTS = 5


def _digest(algo: str):
    return hashlib.new(algo)


def fetch(url: str, out: Path, *, rate_bps: int, retries: int, timeout: float,
           expect_size: int | None, expect_sha1: str | None, expect_md5: str | None) -> dict:
    part = out.with_suffix(out.suffix + ".part")
    out.parent.mkdir(parents=True, exist_ok=True)
    attempts = 0
    last_error = ""

    while attempts <= retries:
        attempts += 1
        try:
            existing = part.stat().st_size if part.exists() else 0
            headers: dict[str, str] = {"User-Agent": "cloud-drive/1.0"}
            if existing:
                headers["Range"] = f"bytes={existing}-"

            req = urllib.request.Request(url, headers=headers)
            resp = urllib.request.urlopen(req, timeout=timeout)

            # 跟随重定向由 urlopen 处理；记录最终状态。
            status = resp.status
            resumed = existing > 0 and status == 206
            if existing > 0 and status == 200:
                existing = 0  # 服务端忽略 Range，重头写
                part.unlink(missing_ok=True)

            mode = "ab" if resumed else "wb"
            sha1 = _digest("sha1") if expect_sha1 else None
            md5 = _digest("md5") if expect_md5 else None
            downloaded = existing
            bucket = rate_bps
            last_tick = time.monotonic()

            with part.open(mode) as fp:
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk:
                        break
                    fp.write(chunk)
                    downloaded += len(chunk)
                    if sha1:
                        sha1.update(chunk)
                    if md5:
                        md5.update(chunk)

                    if rate_bps > 0:
                        now = time.monotonic()
                        bucket += (now - last_tick) * rate_bps
                        last_tick = now
                        if bucket < len(chunk):
                            time.sleep((len(chunk) - bucket) / rate_bps)
                            bucket = 0
                        else:
                            bucket -= len(chunk)

            size = part.stat().st_size
            checks: dict = {}
            ok = True

            if expect_size is not None:
                match = size == expect_size
                ok &= match
                checks["size"] = {"expected": expect_size, "actual": size, "match": match}
            if expect_sha1 and sha1:
                actual = sha1.hexdigest()
                match = actual == expect_sha1.lower()
                ok &= match
                checks["sha1"] = {"expected": expect_sha1.lower(), "actual": actual, "match": match}
            if expect_md5 and md5:
                actual = md5.hexdigest()
                match = actual == expect_md5.lower()
                ok &= match
                checks["md5"] = {"expected": expect_md5.lower(), "actual": actual, "match": match}

            if not ok:
                part.unlink(missing_ok=True)
                return {"ok": False, "stage": "verify", "size": size, "checks": checks,
                        "attempts": attempts}

            if out.exists():
                out.unlink()
            part.rename(out)
            return {"ok": True, "size": size, "resumed": resumed,
                    "checks": checks, "attempts": attempts}

        except Exception as exc:  # noqa: BLE001 — 统一进重试/报错 JSON
            last_error = f"{type(exc).__name__}: {exc}"
            if attempts > retries:
                break
            time.sleep(min(2 ** attempts, 10))

    return {"ok": False, "stage": "download", "error": last_error, "attempts": attempts}


def main(argv: list[str] | None = None) -> int:
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    p = argparse.ArgumentParser(description="断点续传下载器（标准库）")
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--rate-limit-kbps", type=float, default=0.0)
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--timeout", type=float, default=45.0)
    p.add_argument("--expect-size", type=int, default=None)
    p.add_argument("--expect-sha1", default=None)
    p.add_argument("--expect-md5", default=None)
    args = p.parse_args(argv)

    result = fetch(
        args.url, Path(args.out),
        rate_bps=int(args.rate_limit_kbps * 1024),
        retries=args.retries, timeout=args.timeout,
        expect_size=args.expect_size, expect_sha1=args.expect_sha1,
        expect_md5=args.expect_md5,
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
