#!/usr/bin/env python3
"""读取与预览：对纯文本类文件给出头部预览；对 Office / 压缩包等二进制类型
只返回类型与大小，提示交给对应办公 / 压缩技能处理，不强行解析。

用法：
    python read_preview.py --file <路径> [--lines 40] [--bytes 4000]

只读，不修改文件。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safety  # noqa: E402

TEXT_EXTS = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".xml", ".log",
             ".ini", ".toml", ".py", ".js", ".ts", ".html", ".css", ".sh", ".ps1"}
OFFICE_EXTS = {".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".pdf"}
ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".tar", ".gz"}


def main(argv: list[str] | None = None) -> int:
    safety.ensure_stdout_utf8()
    p = argparse.ArgumentParser(description="文件只读预览")
    p.add_argument("--file", required=True)
    p.add_argument("--lines", type=int, default=40)
    p.add_argument("--bytes", type=int, default=4000)
    args = p.parse_args(argv)

    f = Path(args.file)
    if not f.exists() or not f.is_file():
        print(json.dumps({"schema": "file-ops.preview/v1", "error": "文件不存在"},
                         ensure_ascii=False))
        return 1

    size = f.stat().st_size
    suffix = f.suffix.lower()
    result: dict = {"schema": "file-ops.preview/v1", "path": str(f),
                    "name": f.name, "size": size, "ext": suffix}

    if suffix in OFFICE_EXTS:
        result.update(kind="office", delegated_to="office-docs / office-slides 等办公技能",
                      preview=None,
                      note="Office/PDF 解析走对应办公技能；本脚本只给元信息。")
    elif suffix in ARCHIVE_EXTS:
        result.update(kind="archive", preview=None,
                      note="压缩包清单走解压/归档流程，不在本脚本预览。")
    elif safety.is_sensitive_name(f.name):
        result.update(kind="sensitive", preview=None,
                      note="凭据/敏感文件，按规范跳过，不读取内容。")
    elif suffix in TEXT_EXTS or suffix == "":
        try:
            raw = f.read_bytes()[:args.bytes]
            if b"\x00" in raw:
                result.update(kind="binary", preview=None,
                              note="含 NUL 字节，按二进制处理。")
            else:
                text = raw.decode("utf-8", errors="replace")
                lines = text.splitlines()[:args.lines]
                result.update(kind="text", preview="\n".join(lines),
                              truncated=len(text) > args.bytes)
        except OSError as exc:
            result.update(kind="error", preview=None, note=str(exc))
    else:
        result.update(kind="binary", preview=None,
                      note="非文本类型，仅返回元信息。")

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
