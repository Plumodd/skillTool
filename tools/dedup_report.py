#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成 index/DUPLICATES.md：报告汇总区内部的重复文件。

    python tools\\dedup_report.py

只报告、不改动任何文件。第三方技能镜像内部的共享库属于镜像完整性的一部分，
按 agentskill.md §1.6 只读保留；技能级/文档级去重由 migrate.py 负责。
"""

from __future__ import annotations

import hashlib
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skilllib as lib  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def unit_of(rel: str) -> str:
    p = rel.split("/")
    if p[0] == "skills" and len(p) > 2:
        return "/".join(p[:3])
    if p[0] == "docs" and len(p) > 2:
        return "/".join(p[:3])
    if p[0] == "toolkits" and len(p) > 1:
        return "/".join(p[:2])
    return p[0]


def main() -> int:
    groups: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for dp, dn, fn in os.walk(lib.ROOT):
        dn[:] = [d for d in dn if d not in lib.EXCLUDE_DIRS]
        for name in fn:
            p = Path(dp) / name
            if not lib._keep(p):
                continue
            try:
                h = hashlib.sha1(p.read_bytes()).hexdigest()
            except OSError:
                continue
            groups[h].append((p.relative_to(lib.ROOT).as_posix(), p.stat().st_size))

    cross, within, empty = [], [], 0
    for _, items in groups.items():
        if len(items) < 2:
            continue
        if items[0][1] == 0:
            empty += 1
            continue
        units = {unit_of(x[0]) for x in items}
        (cross if len(units) > 1 else within).append(items)

    redundant = sum(len(v) - 1 for v in cross) + sum(len(v) - 1 for v in within)
    lines = [
        "# DUPLICATES · 汇总区重复文件报告",
        "",
        f"> 生成时间：{lib.now_iso()} ｜ 只读报告 ｜ 规范：`agentskill.md`",
        "",
        "## 口径",
        "",
        "- **技能级 / 文档级重复**已由 `migrate.py` 按指纹合并，`index/inventory.csv` 的 `sources` 记录全部来源，汇总区只保留一份。",
        "- 下表是**文件级**重复。绝大多数位于第三方技能镜像内部（同一份 pptx / file-finder 库被多个技能携带），",
        "  删除会破坏镜像完整性，按 `agentskill.md` §1.6 只读保留，不做物理删除。",
        "- 空文件（0 字节 `__init__.py`）不计入统计。",
        "",
        "## 概览",
        "",
        "| 类别 | 重复组 | 冗余文件 | 处理 |",
        "|---|---|---|---|",
        f"| 跨技能单元 | {len(cross)} | {sum(len(v) - 1 for v in cross)} | 保留，镜像共享库 |",
        f"| 同技能单元内部 | {len(within)} | {sum(len(v) - 1 for v in within)} | 保留，镜像结构文件 |",
        f"| 空文件（不计） | {empty} | — | 忽略 |",
        f"| **合计** | **{len(cross) + len(within)}** | **{redundant}** | — |",
        "",
        "## 跨技能单元重复（按体积降序，前 60 组）",
        "",
        "| 大小 | 份数 | 代表路径 | 其他位置 |",
        "|---|---|---|---|",
    ]
    for items in sorted(cross, key=lambda v: (-v[0][1], v[0][0]))[:60]:
        others = "；".join(f"`{x[0]}`" for x in items[1:4])
        if len(items) > 4:
            others += f" …另 {len(items) - 4} 处"
        lines.append(f"| {items[0][1]:,} B | {len(items)} | `{items[0][0]}` | {others} |")

    lines += ["", "## 同技能单元内部重复（前 20 组）", "", "| 大小 | 份数 | 路径 |", "|---|---|---|"]
    for items in sorted(within, key=lambda v: (-v[0][1], v[0][0]))[:20]:
        paths = "；".join(f"`{x[0]}`" for x in items[:3])
        if len(items) > 3:
            paths += f" …另 {len(items) - 3} 处"
        lines.append(f"| {items[0][1]:,} B | {len(items)} | {paths} |")

    lines += [
        "",
        "## 恢复方式",
        "",
        "本报告不影响文件。若某天需要按报告清理，先备份整个 `<SKILL_LIB>`，",
        "再逐项确认该技能是否仍被对应 Agent 使用；禁止批量删除第三方镜像内部文件。",
        "",
    ]
    out = lib.INDEX_DIR / "DUPLICATES.md"
    lib.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"已生成 {out}")
    print(f"跨技能 {len(cross)} 组 / 同技能 {len(within)} 组 / 冗余 {redundant} 个文件（未改动任何文件）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
