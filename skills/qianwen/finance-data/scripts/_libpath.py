"""库内路径锚定：所有默认输出目录一律落在技能库内部，不引用库外用户目录。

约定布局：<lib>/skills/<vendor>/<name>/scripts/_libpath.py
"""

from __future__ import annotations

import os
from pathlib import Path


def lib_root() -> Path:
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir():
            return parent
    return Path(__file__).resolve().parents[4]


def skill_root() -> Path:
    return Path(__file__).resolve().parents[1]


def output_dir(*parts: str) -> Path:
    base = lib_root() / "output" / "finance-data"
    for part in parts:
        base = base / part
    return base


def env_path(env_var: str, default: Path) -> Path:
    val = os.environ.get(env_var, "").strip()
    return Path(val).resolve() if val else default
