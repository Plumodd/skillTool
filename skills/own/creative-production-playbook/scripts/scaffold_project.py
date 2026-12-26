#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""建立标准项目骨架：目录 + 制作记录 + 资产台账（+ 分镜表）。

用法：
    python scaffold_project.py 舞蹈短片 --type film --dir "<项目目录>"
    python scaffold_project.py 采育提案 --type deck
    python scaffold_project.py <PROJECT>-fix --type code --force
"""

from __future__ import annotations

import argparse
import datetime as _dt
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SKILL_ROOT = Path(__file__).resolve().parent.parent
ASSETS = SKILL_ROOT / "assets"

TREES = {
    "film": [
        "00_参考片",
        "01_方案文档",
        "02_资产/角色",
        "02_资产/产品",
        "02_资产/场景",
        "02_资产/分镜图/低清",
        "02_资产/分镜图/高清",
        "03_分镜",
        "04_提示词",
        "05_视频片段",
        "06_成片",
        "07_交付",
        "_inspect",
        "99_作废",
    ],
    "deck": [
        "00_参考",
        "01_大纲",
        "02_素材",
        "03_版式",
        "04_成稿",
        "05_交付",
        "_inspect",
    ],
    "code": [
        "src",
        "tests",
        "tools",
        "docs",
        "data/reports",
        "99_作废",
    ],
}

TEMPLATES = {
    "film": ["制作记录模板.md", "资产台账模板.md", "分镜表模板.md"],
    "deck": ["制作记录模板.md", "资产台账模板.md"],
    "code": ["制作记录模板.md"],
}

TYPE_LABEL = {"film": "影像", "deck": "提案/视觉", "code": "工程/脚本"}


def render(template_path: Path, name: str, kind: str) -> str:
    text = template_path.read_text(encoding="utf-8")
    return (
        text.replace("{{项目名}}", name)
        .replace("{{类型}}", TYPE_LABEL[kind])
        .replace("{{日期}}", _dt.date.today().isoformat())
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="建立标准项目骨架")
    ap.add_argument("name", help="项目名（用作文件夹名）")
    ap.add_argument("--type", choices=sorted(TREES), default="film", help="项目类型")
    ap.add_argument("--dir", default=".", help="输出父目录，默认当前目录")
    ap.add_argument("--force", action="store_true", help="目标已存在时继续写入")
    args = ap.parse_args()

    if not ASSETS.is_dir():
        print(f"[错误] 模板目录缺失：{ASSETS}", file=sys.stderr)
        return 2

    parent = Path(args.dir).expanduser().resolve()
    target = parent / args.name

    if target.exists() and any(target.iterdir()) and not args.force:
        print(f"[错误] 目标已存在且非空：{target}\n加 --force 才会继续写入。", file=sys.stderr)
        return 2

    created: list[str] = []
    for rel in TREES[args.type]:
        (target / rel).mkdir(parents=True, exist_ok=True)
        created.append(rel + "/")

    for tpl_name in TEMPLATES[args.type]:
        src = ASSETS / tpl_name
        if not src.exists():
            print(f"[警告] 模板缺失，跳过：{src}", file=sys.stderr)
            continue
        out_name = tpl_name.replace("模板", "")
        dst = target / out_name
        dst.write_text(render(src, args.name, args.type), encoding="utf-8")
        created.append(out_name)

    print(f"项目已建立：{target}")
    for item in created:
        print(f"  + {item}")
    print("\n下一步：填写 制作记录.md 的锁定表，再开始备资产。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
