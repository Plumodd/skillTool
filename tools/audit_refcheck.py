#!/usr/bin/env python3
"""参考文件完整性 + 触发词两两重叠（只读分析）。"""
import json, re
from pathlib import Path
from itertools import combinations

ROOT = Path(r"<SKILL_LIB>")
data = json.loads((ROOT / "index" / "scan-result.json").read_text(encoding="utf-8"))

# 1. 引用完整性：SKILL.md 里出现的 references/xxx.md 是否存在
print("== 缺失 reference 文件 ==")
for s in data["skills"]:
    d = ROOT / s["rel"]
    skill_md = d / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    for ref in sorted(set(re.findall(r"references/([\w.-]+\.md)", text))):
        if not (d / "references" / ref).exists():
            print(f"  {s['rel']}: 缺 references/{ref}")

# 2. 触发词归一化
def norm(t):
    t = t.strip().strip("。")
    return t.lower()

def tokens(s):
    toks = set()
    for t in s["triggers"]:
        for part in re.split(r"[、，,；;/\n（）()]", t):
            p = part.strip().strip("。")
            if p and len(p) >= 2:
                toks.add(norm(p))
    return toks

skill_toks = {s["rel"]: tokens(s) for s in data["skills"]}

print("\n== 两两触发词重叠 ≥2 个 ==")
for a, b in combinations(data["skills"], 2):
    ta, tb = skill_toks[a["rel"]], skill_toks[b["rel"]]
    shared = ta & tb
    if len(shared) >= 2:
        print(f"  {a['rel']}  ↔  {b['rel']}  共享 {len(shared)}: {sorted(shared)}")
