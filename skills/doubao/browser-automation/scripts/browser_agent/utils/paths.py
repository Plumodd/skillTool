"""
scripts 侧路径配置 —— 单一数据源（库内自包含版）

所有可写目录默认锚定本技能目录内的 ``.var/`` 子目录；
需要跨进程共享位置时优先读环境变量，绝不使用 ``Path.cwd()``，也不写库外目录。

可配置的环境变量：
  AGENT_PROJECT_ROOT  库根目录（不填则按文件位置自动检测）
  AGENT_LOG_DIR       日志根目录
  AGENT_DATA_DIR      数据根目录
  AGENT_WORKSPACE_DIR 工作区目录
  LOCAL_OUTPUT_DIR    MCP/Playwright 输出目录
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


def _detect_lib_root() -> Path:
    """从本文件位置向上检测库根：同时含 ``skills`` 目录与 ``agentskill.md`` 的祖先。"""
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir() and (parent / "agentskill.md").exists():
            return parent
    # 回退：按已知层级上推（utils → browser_agent → scripts → skill → vendor → skills → 库根）
    return cur.parents[6]


@lru_cache(maxsize=1)
def get_lib_root() -> Path:
    """库根目录。优先级：AGENT_PROJECT_ROOT 环境变量 > 自动检测。"""
    explicit = os.getenv("AGENT_PROJECT_ROOT", "").strip()
    if explicit:
        p = Path(explicit).resolve()
        if p.is_dir():
            return p
    return _detect_lib_root()


@lru_cache(maxsize=1)
def get_skill_dir() -> Path:
    """本技能目录（browser-automation）。"""
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "SKILL.md").exists():
            return parent
    return cur.parents[3]


def get_var_dir() -> Path:
    """技能内可变数据根目录：``<skill>/.var``。"""
    return get_skill_dir() / ".var"


# ── 各功能目录 ────────────────────────────────────────────────────────────────

def get_log_dir() -> Path:
    """日志根目录。AGENT_LOG_DIR 未设置时为 ``.var/logs``。"""
    v = os.getenv("AGENT_LOG_DIR", "").strip()
    return Path(v).resolve() if v else get_var_dir() / "logs"


def get_data_dir() -> Path:
    """数据根目录。AGENT_DATA_DIR 未设置时为 ``.var/data``。"""
    v = os.getenv("AGENT_DATA_DIR", "").strip()
    return Path(v).resolve() if v else get_var_dir() / "data"


def get_workspace_dir() -> Path:
    """工作区目录。AGENT_WORKSPACE_DIR 未设置时为 ``.var/workspace``。"""
    v = os.getenv("AGENT_WORKSPACE_DIR", "").strip()
    return Path(v).resolve() if v else get_var_dir() / "workspace"


def get_mcp_output_dir() -> Path:
    """MCP/Playwright 输出目录。"""
    v = os.getenv("LOCAL_OUTPUT_DIR", "").strip()
    return Path(v).resolve() if v else get_var_dir() / "mcp-output"


def get_service_log_file() -> Path:
    return get_log_dir() / "browser_service.log"


def get_run_task_log_file() -> Path:
    return get_log_dir() / "run_task.log"


def ensure(path: Path) -> Path:
    """确保目录存在，返回路径本身，方便链式调用"""
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_qrcode_dir() -> Path:
    """
    二维码图片存储目录。
    优先级：AGENT_QRCODE_DIR > ``.var/data/login_qrcode``
    """
    v = os.getenv("AGENT_QRCODE_DIR", "").strip()
    return Path(v).resolve() if v else get_data_dir() / "login_qrcode"
