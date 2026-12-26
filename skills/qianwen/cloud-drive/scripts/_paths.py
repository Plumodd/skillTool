"""库根锚点。

布局：<lib>/skills/<vendor>/<name>/scripts/_paths.py
parents[0] = scripts，parents[1] = 技能名，parents[2] = vendor，
parents[3] = skills，parents[4] = 库根。

脚本引用库内文件一律走 `lib_root()`，不写绝对路径、不引用库外目录；
用户当场提供的 URL / 本地文件路径由调用方作为参数传入。
"""

from __future__ import annotations

from pathlib import Path


def lib_root() -> Path:
    return Path(__file__).resolve().parents[4]


def skill_root() -> Path:
    return Path(__file__).resolve().parents[2]
