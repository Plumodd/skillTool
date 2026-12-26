#!/usr/bin/env python3
"""一致性检查汇总（只读）：行数/体积/附加文档/frontmatter/TODO/归档计数。"""
import json, re
from pathlib import Path

ROOT = Path(r"<SKILL_LIB>")
data = json.loads((ROOT / "index" / "scan-result.json").read_text(encoding="utf-8"))

EXTRA_DOCS = {"README.md", "INSTALL.md", "CHANGELOG.md", "QUICK_REFERENCE.md"}
ALLOWED_FM = {"name", "description", "license", "allowed-tools", "metadata"}

print("== 行数 >500 / 体积 >8MB / desc 超长 ==")
for s in data["skills"]:
    flags = []
    if s["lines"] > 500: flags.append(f"行数 {s['lines']}")
    if s["size_mb"] > 8: flags.append(f"体积 {s['size_mb']}MB")
    if len(s["description"]) > 1024: flags.append(f"desc {len(s['description'])}")
    if flags: print(" ", s["rel"], flags)

print("\n== 附加说明文档（own 自有技能应无）==")
for s in data["skills"]:
    d = ROOT / s["rel"]
    for f in d.rglob("*"):
        if f.is_file() and f.name in EXTRA_DOCS:
            print(" ", s["rel"], f.relative_to(ROOT))

print("\n== frontmatter 非允许字段 ==")
import yaml
for s in data["skills"]:
    text = (ROOT / s["rel"] / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m: continue
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except Exception as e:
        print("  YAML 解析失败", s["rel"], e); continue
    extra = set(fm) - ALLOWED_FM
    if extra: print(" ", s["rel"], "extra:", sorted(extra))

print("\n== TODO 占位 ==")
for s in data["skills"]:
    text = (ROOT / s["rel"] / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    if re.search(r"\[TODO:", text): print(" ", s["rel"])

print("\n== 体积 Top5 ==")
for s in sorted(data["skills"], key=lambda x: -x["size_mb"])[:5]:
    print(f"  {s['size_mb']:>6} MB  {s['rel']}")

arch = [p for p in (ROOT / "archive").iterdir() if p.is_dir()]
print(f"\n== archive 目录数: {len(arch)} ==")
print(f"== 技能总数: {data['total']}  族成品: {data['families']}  单例: {data['singletons']} ==")
