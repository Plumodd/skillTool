#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""skillTool 自包含技能库迁移入口。

    python migrate.py --scan      只读，出清单
    python migrate.py --dry-run   预演，打印将收录/跳过
    python migrate.py --apply     执行（全库索引由收尾环节统一重建，族级改造勿跑）
    python migrate.py --check     质量门禁校验

库内模式：只扫描本库 skills\\<vendor>\\，不依赖任何库外目录。
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skilllib as lib  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _skill_dirs() -> list[Path]:
    if not lib.SKILLS_DIR.exists():
        return []
    out = []
    for vendor_dir in sorted(p for p in lib.SKILLS_DIR.iterdir() if p.is_dir()):
        for d in sorted(p for p in vendor_dir.iterdir() if p.is_dir()):
            if lib.is_suppressed(d):
                continue
            out.append(d)
    return out


def cmd_scan() -> int:
    dirs = _skill_dirs()
    per_vendor = Counter(d.parent.name for d in dirs)
    print("\n技能目录（库内 skills\\<vendor>\\）")
    for v in sorted(per_vendor):
        print(f"  {v:<10} {per_vendor[v]:>4}")
    print(f"  {'合计':<10} {len(dirs):>4}")

    docs = 0
    if lib.DOCS_DIR.exists():
        docs = sum(1 for _ in lib.iter_docs(lib.DOCS_DIR))
    print("\n文档（库内 docs\\）")
    print(f"  {'合计':<10} {docs:>5}")
    print("\n扫描只读，未改动任何文件。下一步：--dry-run")
    return 0


def cmd_migrate(apply: bool) -> int:
    stamp = lib.now_iso()
    print(f"{'执行迁移' if apply else '预演（不写文件）'} · {stamp}\n")

    print("扫描技能 …")
    skill_recs = lib.scan_skills()
    print(f"  发现 {len(skill_recs)} 个技能目录\n")

    print("处理技能 …")
    sstats = lib.migrate_skills(skill_recs, apply)
    print("处理工具包 …")
    tk_recs = lib.adopt_toolkits(apply)
    print("处理文档 …")
    doc_recs, dstats = lib.migrate_docs(apply)

    if apply:
        lib.write_index(skill_recs, tk_recs, doc_recs, stamp)
        manifest = {
            "started_at": stamp,
            "mode": "apply",
            "root": str(lib.ROOT),
            "scan_mode": "local",
            "skills": {
                "found": len(skill_recs),
                "copied": sstats["copied"],
                "deduped": sstats["deduped"],
                "unchanged": sstats["unchanged"],
                "conflict": sstats["conflict"],
                "errors": sstats["errors"],
            },
            "toolkits": tk_recs,
            "docs": dstats,
        }
        path = lib.write_manifest(stamp, manifest)
        print(f"\n索引：{lib.INDEX_DIR / 'INVENTORY.md'}")
        print(f"清单：{lib.INDEX_DIR / 'inventory.csv'}")
        print(f"记录：{path}")
    else:
        print("\n预演统计（未落盘）")
        print(f"  技能：新建 {sstats['copied']}，去重 {sstats['deduped']}，"
              f"已存在 {sstats['unchanged']}，冲突 {sstats['conflict']}")
        print(f"  文档：去重 {dstats['deduped']}，已收录 {dstats['unchanged']}")
        print("  确认无误后运行：python migrate.py --apply")

    if sstats["errors"] or dstats["errors"]:
        print("\n错误")
        for e in (sstats["errors"] + dstats["errors"])[:20]:
            print(f"  - {e}")
        return 1
    return 0


def _dir_size_bytes(d: Path) -> int:
    total = 0
    for f in d.rglob("*"):
        if f.is_file() and not any(part in lib.EXCLUDE_DIRS for part in f.parts):
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return total


def cmd_check() -> int:
    fails, warns = [], []
    skills_root = lib.SKILLS_DIR
    if not skills_root.exists():
        print("[FAIL] skills 目录不存在")
        return 1

    dirs = _skill_dirs()
    print(f"检查 {len(dirs)} 个技能目录（archive\\ 与 suppressed 不参与统计）\n")
    total_mb = 0.0
    for d in dirs:
        try:
            rel = d.relative_to(lib.ROOT).as_posix()
        except ValueError:
            rel = str(d)
        sk = d / "SKILL.md"
        if not sk.exists():
            fails.append(f"{rel}: 缺少 SKILL.md")
            continue

        size_bytes = _dir_size_bytes(d)
        total_mb += size_bytes / 1048576
        if size_bytes > lib.DIR_SIZE_MB_LIMIT * 1048576:
            warns.append(f"{rel}: 目录体积 {size_bytes / 1048576:.1f} MB > {lib.DIR_SIZE_MB_LIMIT} MB")

        try:
            text = sk.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            fails.append(f"{rel}: SKILL.md 读取失败 {exc}")
            continue

        line_count = len(text.splitlines())
        if line_count > lib.SKILL_MD_MAX_LINES:
            warns.append(f"{rel}: SKILL.md {line_count} 行 > {lib.SKILL_MD_MAX_LINES} 行")

        fm = lib.parse_front(text)
        if not fm.get("name"):
            fails.append(f"{rel}: frontmatter 缺 name")
        if fm.get("name") and fm["name"] != d.name:
            warns.append(f"{rel}: name={fm['name']} 与目录名不一致")
        desc = (fm.get("description") or "").strip()
        if not desc or len(desc) < lib.DESC_MIN_CHARS:
            warns.append(f"{rel}: description 缺失或过短（{len(desc)} 字符 < {lib.DESC_MIN_CHARS}）")

        for bad in lib.OWN_EXCLUDE_NAMES:
            if (d / bad).exists():
                msg = f"{rel}: 存在附加说明 {bad}"
                if d.parent.name == "own":
                    fails.append(msg)
                else:
                    warns.append(msg + "（第三方镜像保留原样）")

        for f in d.rglob("*"):
            if f.is_file() and f.stat().st_size > lib.MAX_FILE_MB * 1048576:
                warns.append(f"{rel}: 大文件 {f.name}")

        for rel, pat in lib.scan_out_of_library(d):
            warns.append(f"{rel}: 出现库外路径占位符 {pat}")

    csv_path = lib.INDEX_DIR / "inventory.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        srows = [r for r in rows if r.get("kind") == "skill" and r.get("status") != "dup"]
        if len(srows) != len(dirs):
            warns.append(f"CSV 唯一技能行 {len(srows)} ≠ 实际目录 {len(dirs)}")
    else:
        fails.append("缺少 index/inventory.csv，全库索引由收尾环节统一重建")

    secrets = [p for p in skills_root.rglob("*") if p.is_file() and
               p.name.lower() in lib.EXCLUDE_NAMES]
    if secrets:
        fails.append(f"发现凭据文件 {len(secrets)} 个")

    print(f"技能总体积：{total_mb:.1f} MB")
    for w in warns[:60]:
        print(f"[WARN] {w}")
    for f in fails[:60]:
        print(f"[FAIL] {f}")
    if fails:
        print(f"\n结论：不通过（{len(fails)} 项失败，{len(warns)} 项警告）")
        return 1
    print(f"\n结论：通过（{len(warns)} 项警告）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="skillTool 自包含技能库治理")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--scan", action="store_true")
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.scan:
        return cmd_scan()
    if a.dry_run:
        return cmd_migrate(False)
    if a.apply:
        return cmd_migrate(True)
    return cmd_check()


if __name__ == "__main__":
    raise SystemExit(main())
