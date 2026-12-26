# -*- coding: utf-8 -*-
"""汇总 index\\merge-reports\\*.json，生成 index\\MERGE-NOTES.md（改造说明：每个被并入的技能去了哪、为什么）。

用法（在库根下执行）：
    python tools\\build_merge_notes.py
只读报告、只写 index\\MERGE-NOTES.md，不碰技能目录。
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "index" / "merge-reports"
OUT = ROOT / "index" / "MERGE-NOTES.md"


def _pick(d: dict, *keys, default=""):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def load_reports() -> list[dict]:
    out = []
    if not REPORTS.exists():
        return out
    for p in sorted(REPORTS.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] 跳过无法解析的报告 {p.name}: {exc}")
            continue
        if isinstance(data, dict):
            data.setdefault("family", p.stem)
            data["_file"] = p.name
            out.append(data)
    return out


def main() -> int:
    reports = load_reports()
    rows, per_vendor = [], Counter()
    merged_members = kept_members = 0
    for r in reports:
        fam = str(_pick(r, "family", "name", default=r["_file"]))
        vendor = str(_pick(r, "canonical_vendor", "vendor"))
        path = str(_pick(r, "merged_path", "path", "skill_path"))
        members = _pick(r, "members", default=[])
        if isinstance(members, dict):
            members = [dict(v, name=k) for k, v in members.items()]
        for m in members:
            if not isinstance(m, dict):
                continue
            fate = str(_pick(m, "fate", "action", default="merged"))
            rows.append({
                "family": fam,
                "vendor": str(_pick(m, "vendor", default=vendor)),
                "name": str(_pick(m, "name", default="")),
                "fate": fate,
                "archive": str(_pick(m, "archive", "archive_path", default="")),
                "why": str(_pick(m, "why", "reason", "note", default="")),
                "target": path,
            })
            per_vendor[str(_pick(m, "vendor", default=vendor))] += 1
            if fate.startswith("merged") or fate == "并入":
                merged_members += 1
            else:
                kept_members += 1

    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [
        "# 改造说明 · 技能合并族(u升归档)总表",
        "",
        f"> 生成：{stamp} ｜ 由 `tools\\build_merge_notes.py` 汇总 `index\\merge-reports\\*.json` 生成 ｜ 规范：`docs\\specs\\merge-family-spec.md`",
        "",
        "## 一览",
        "",
        f"- 合并族：**{len(reports)}** 个",
        f"- 被并入的原始技能：**{merged_members}** 个（均移入 `archive\\` 并加 `作废_` 前缀，内容未改，可回滚）",
        f"- 同族内保留未并的成员：**{kept_members}** 个",
        "",
        "## 各族指标",
        "",
        "| 族 | canonical vendor | 成品路径 | 成员数 | 合并前 KB | 合并后 KB | SKILL.md 行 | references |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in reports:
        fam = str(_pick(r, "family", "name", default=r["_file"]))
        members = _pick(r, "members", default=[])
        n = len(members) if isinstance(members, (list, dict)) else 0
        lines.append(
            "| {fam} | {v} | `{p}` | {n} | {b} | {a} | {l} | {rf} |".format(
                fam=fam, v=_pick(r, "canonical_vendor", "vendor"),
                p=_pick(r, "merged_path", "path", "skill_path"), n=n,
                b=_pick(r, "size_before_kb", default="-"),
                a=_pick(r, "size_after_kb", default="-"),
                l=_pick(r, "skill_md_lines", "lines", default="-"),
                rf=len(_pick(r, "references", default=[]) or []),
            )
        )

    lines += [
        "",
        "## 一个成员一句话：去了哪、为什么",
        "",
        "| 原技能 | 原 vendor | 去向 | 为什么 | 归档路径 |",
        "|---|---|---|---|---|",
    ]
    for row in sorted(rows, key=lambda x: (x["family"], x["vendor"], x["name"])):
        lines.append("| `{name}` | {vendor} | `{target}` | {why} | `{arch}` |".format(
            name=row["name"], vendor=row["vendor"], target=row["target"],
            why=row["why"].replace("|", "/"), arch=row["archive"] or "-"))

    lines += [
        "",
        "## 归档与回滚",
        "",
        "- 所有被并入的原技能位于 `<库根>\\archive\\作废_<vendor>_<原名>\\`，内容一字未改，不参与索引统计。",
        "- 回滚：把 `archive\\作废_*` 目录移回 `skills\\<vendor>\\<原名>\\`，并在 `tools\\skilllib.config.json` 的 `suppressed` 里摘除对应条目、删除对应成品族目录。",
        "- 第三方来源（claude / codex / kimi / qianwen / quark / qoder-cn / trae / doubao / own）的上游升级会整目录覆盖，**不会自动合入**合并族；升级后需手工摘取新增内容。",
        "",
        "## 备份",
        "",
        "- 改造前全量备份：`<SKILL_LIB>-backup-20261125T2051`（含改造前的 skills\\、tools\\、index\\、docs\\、manifests\\）。",
    ]

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"写出 {OUT}（族 {len(reports)} 个，成员 {len(rows)} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
