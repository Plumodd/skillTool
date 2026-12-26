#!/usr/bin/env python3
"""触发词矩阵与一致性审计扫描器（只读）。

输出 index/scan-result.json：
- 每个技能的 name/description/触发词/场景信号/参考子能力
- 一致性检查：行数、体积、正文误用段、归档断链、库外路径
- 合并族 vs 单例（来自 index/merge-reports/*.json）
"""
import json
import re
from pathlib import Path

ROOT = Path(r"<SKILL_LIB>")
SKILLS = ROOT / "skills"
REPORTS = ROOT / "index" / "merge-reports"
OUT = ROOT / "index" / "scan-result.json"

# 库外路径模式（规范 §1）
EXT_PATTERNS = [
    r"C:\\Users", r"C:/Users", r"/Users/", r"~/[a-zA-Z.]", r"%APPDATA%",
    r"\.claude[/\\]", r"\.codex[/\\]", r"\.qoder", r"\.trae", r"\.workbuddy",
    r"\.config[/\\]", r"/private/tmp", r"/tmp/", r"\.agents[/\\]",
]
EXT_RE = [re.compile(p) for p in EXT_PATTERNS]

BODY_MISUSE = [
    r"何时使用本技能", r"何时使用本 skill", r"##\s*何时使用", r"##\s*适用场景",
    r"##\s*使用场景", r"##\s*什么时候用",
]
BODY_MISUSE_RE = [re.compile(p, re.I) for p in BODY_MISUSE]


def parse_front(text):
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return {}, text
    fm_text = m.group(1)
    body = text[m.end():]
    fm = {}
    cur = None
    for raw in fm_text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[:1] in (" ", "\t") and cur:
            fm[cur] = f"{fm[cur]} {raw.strip()}".strip()
            continue
        if ":" in raw:
            k, v = raw.split(":", 1)
            cur = k.strip()
            fm[cur] = v.strip().strip('"').strip("'")
    return fm, body


def extract_triggers(desc):
    """触发词：取「触发词：」之后顿号/逗号分隔项。"""
    triggers = []
    m = re.search(r"触发词[:：]\s*(.+)$", desc)
    if m:
        seg = m.group(1)
        for part in re.split(r"[、，,；;/\n]", seg):
            part = part.strip().strip("。")
            if part:
                triggers.append(part)
    return triggers


def extract_scene(desc):
    m = re.search(r"当用户(.+?)时使用", desc)
    if m:
        return m.group(1).strip()
    return ""


def extract_refs(skill_dir):
    refs = sorted(p.name for p in (skill_dir / "references").glob("*.md")) if (skill_dir / "references").exists() else []
    return refs


def extract_routes(body):
    """从路由/判断/分流表第一列提取子能力名。"""
    routes = []
    for line in body.splitlines():
        if line.strip().startswith("|") and "---" not in line:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and cells[0] not in ("用户意图/信号", "用户目标", "用户意图", "用户目标 / 信号", "---"):
                if len(cells[0]) >= 2:
                    routes.append(cells[0])
    return routes[:30]


def dir_size_mb(path):
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return round(total / 1024 / 1024, 3)


SINGLETON_REPORTS = {"singletons-a", "singletons-b"}


def family_map():
    """返回 rel-posix 路径 -> 族信息。兼容两种 JSON schema 与一对多族。"""
    fam = {}
    for jp in REPORTS.glob("*.json"):
        if jp.stem in SINGLETON_REPORTS:
            continue
        try:
            j = json.loads(jp.read_text(encoding="utf-8"))
        except Exception:
            continue
        skill_field = j.get("skill")
        family = j.get("family")
        if isinstance(skill_field, str):
            family = skill_field
        elif isinstance(skill_field, dict):
            family = family or skill_field.get("family") or jp.stem
        family = family or jp.stem
        mp = j.get("merged_path")
        if not mp and isinstance(skill_field, dict):
            mp = skill_field.get("produced_path")
        members = j.get("members") or (j.get("skill") or {}).get("source_dirs") or []
        member_count = len(members)

        if family == "lark-suite":
            mp = "skills/doubao/lark-suite"
        if family == "own-pipelines":
            for m in members:
                name = m.get("name") if isinstance(m, dict) else None
                if name:
                    fam[f"skills/own/{name}"] = {"family": family, "members": members, "member_count": member_count}
        elif mp:
            rel = mp.replace("\\", "/")
            fam[rel] = {"family": family, "members": members, "member_count": member_count}
            for m in members:
                name = m.get("name") if isinstance(m, dict) else None
                if name:
                    fam[f"skills/own/{name}"] = {"family": family, "members": members, "member_count": member_count}
    return fam


def main():
    fam = family_map()
    skills = []
    for sk in sorted(SKILLS.rglob("SKILL.md")):
        skill_dir = sk.parent
        rel = skill_dir.relative_to(ROOT).as_posix()
        text = sk.read_text(encoding="utf-8", errors="replace")
        fm, body = parse_front(text)
        desc = fm.get("description", "")
        name = fm.get("name", skill_dir.name)
        lines = text.count("\n") + (0 if text.endswith("\n") else 1)
        size_mb = dir_size_mb(skill_dir)
        refs = extract_refs(skill_dir)
        routes = extract_routes(body)
        triggers = extract_triggers(desc)
        scene = extract_scene(desc)

        # 一致性检查
        issues = {"FAIL": [], "WARN": []}
        if lines > 500:
            issues["FAIL"].append(f"SKILL.md {lines} 行 > 500")
        if size_mb > 8:
            issues["FAIL"].append(f"目录体积 {size_mb} MB > 8 MB")
        if len(desc) > 1024:
            issues["FAIL"].append(f"description {len(desc)} 字 > 1024（校验器会拒绝）")
        if re.search(r"[<>]", desc):
            issues["FAIL"].append("description 含尖括号（校验器会拒绝）")

        # 正文误用段
        for rx in BODY_MISUSE_RE:
            if rx.search(body):
                issues["WARN"].append(f"正文出现本该写在 description 的段落：/{rx.pattern}/")
                break

        # 扫描目录内全部文本文件：归档断链 / 库外路径
        archive_refs, ext_hits = [], []
        for f in skill_dir.rglob("*"):
            if not f.is_file() or f.suffix.lower() not in (".md", ".py", ".json", ".txt", ".yml", ".yaml", ".jq", ".js", ".html"):
                continue
            try:
                ft = f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if "作废_" in ft or re.search(r"archive[\\/]", ft):
                for ln, line in enumerate(ft.splitlines(), 1):
                    if "作废_" in line or "archive\\" in line or "archive/" in line:
                        archive_refs.append({"file": str(f.relative_to(ROOT)), "line": ln, "text": line.strip()[:160]})
            for rx in EXT_RE:
                for ln, line in enumerate(ft.splitlines(), 1):
                    if rx.search(line):
                        ext_hits.append({"file": str(f.relative_to(ROOT)), "line": ln, "text": line.strip()[:160]})

        if archive_refs:
            issues["FAIL"].append(f"引用已归档路径 {len(archive_refs)} 处（断链风险）")
        if ext_hits:
            issues["FAIL"].append(f"库外路径 {len(ext_hits)} 处")

        f = fam.get(rel)
        skills.append({
            "rel": rel,
            "vendor": skill_dir.parent.name,
            "dir": skill_dir.name,
            "name": name,
            "description": desc,
            "triggers": triggers,
            "scene": scene,
            "refs": refs,
            "routes": routes,
            "lines": lines,
            "size_mb": size_mb,
            "family": f["family"] if f else None,
            "member_count": f["member_count"] if f else 0,
            "is_family": f is not None,
            "issues": issues,
            "archive_refs": archive_refs,
            "ext_hits": ext_hits,
        })

    result = {
        "total": len(skills),
        "families": sum(1 for s in skills if s["is_family"]),
        "singletons": sum(1 for s in skills if not s["is_family"]),
        "skills": skills,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"skills={result['total']} families={result['families']} singletons={result['singletons']}")
    for s in skills:
        if s["issues"]["FAIL"] or s["issues"]["WARN"]:
            print(s["rel"], "|", "; ".join(s["issues"]["FAIL"] + s["issues"]["WARN"]))


if __name__ == "__main__":
    main()
