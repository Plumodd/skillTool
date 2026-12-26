"""库内路径锚定：所有默认输出/配置目录一律落在技能库内部，不引用库外用户目录。

约定布局：<lib>/skills/<vendor>/<name>/scripts/_libpath.py
- lib_root()   技能库根目录（向上找到含 skills/ 子目录的一层）
- skill_root() 本技能根目录（scripts/ 的上一层）
- output_dir() 库内运行时产物目录（日志、下载、浏览器 profile 等）
"""

from __future__ import annotations

import os
from pathlib import Path


def lib_root() -> Path:
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir():
            return parent
    # 兜底：按约定布局上推四层
    return Path(__file__).resolve().parents[4]


def skill_root() -> Path:
    return Path(__file__).resolve().parents[1]


def output_dir(*parts: str) -> Path:
    """库内运行时产物目录：<lib>/output/<family>/<parts...>。"""
    base = lib_root() / "output" / "deep-research"
    for part in parts:
        base = base / part
    return base


def env_path(env_var: str, default: Path) -> Path:
    """环境变量显式指定时优先，否则回落到库内默认目录。"""
    val = os.environ.get(env_var, "").strip()
    return Path(val).resolve() if val else default
