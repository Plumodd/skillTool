"""库根锚点。

布局：<lib>/skills/<vendor>/<name>/scripts/_paths.py
parents[0] = scripts，parents[1] = 技能名，parents[2] = vendor，
parents[3] = skills，parents[4] = 库根。

脚本需要引用库内 assets / 参考文件时一律走 `lib_root()`，不写绝对路径、
不引用库外目录；用户当场提供的输入文件路径除外（由调用方作为参数显式传入）。
"""

from __future__ import annotations

from pathlib import Path


def lib_root() -> Path:
    return Path(__file__).resolve().parents[4]


def skill_root() -> Path:
    return Path(__file__).resolve().parents[2]
