"""
scripts 侧路径配置 —— 单一数据源

所有路径优先读环境变量，回退到相对项目根的默认值。
绝不使用 Path.cwd()。

可配置的环境变量：
  AGENT_PROJECT_ROOT  项目根目录（不填则自动检测）
  AGENT_LOG_DIR       日志根目录
  AGENT_DATA_DIR      数据根目录
  AGENT_WORKSPACE_DIR 工作区目录
  LOCAL_OUTPUT_DIR    MCP/Playwright 输出目录
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


# ── 项目根检测（只跑一次）────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_project_root() -> Path:
    """
    检测项目根目录，优先级：
    1. AGENT_PROJECT_ROOT 环境变量
    2. 向上查找 .env 文件
    3. 固定回退：scripts/utils/paths.py 上推三级
    """
    explicit = os.getenv("AGENT_PROJECT_ROOT", "").strip()
    if explicit:
        p = Path(explicit).resolve()
        if p.is_dir():
            return p

    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / ".env").exists():
            return parent

    # scripts/utils/paths.py → utils → scripts → project_root
    return Path(__file__).resolve().parent.parent.parent


# ── 各功能目录 ────────────────────────────────────────────────────────────────

def get_log_dir() -> Path:
    """日志根目录。AGENT_LOG_DIR 未设置时为 {project_root}/logs"""
    v = os.getenv("AGENT_LOG_DIR", "").strip()
    return Path(v).resolve() if v else get_project_root() / "logs"


def get_data_dir() -> Path:
    """数据根目录。AGENT_DATA_DIR 未设置时为 {project_root}/data"""
    v = os.getenv("AGENT_DATA_DIR", "").strip()
    return Path(v).resolve() if v else get_project_root() / "data"


def get_workspace_dir() -> Path:
    """工作区目录。"""
    v = os.getenv("AGENT_WORKSPACE_DIR", "").strip()
    return Path(v).resolve() if v else get_project_root() / "workspace"


def get_mcp_output_dir() -> Path:
    """MCP/Playwright 输出目录。"""
    v = os.getenv("LOCAL_OUTPUT_DIR", "").strip()
    return Path(v).resolve() if v else get_log_dir() / "playwright-mcp-output"


def get_lib_root() -> Path:
    """库根目录：向上查找含 `skills/` 的目录；找不到则按脚本层级上推 4 级。"""
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir():
            return parent
    return cur.parents[4]


def get_run_id_dir() -> Path:
    """run_id 通道文件目录。

    优先读环境变量 `OPENCLAW_RUN_ID_DIR`；未设置时落到库内
    `output/deep-research/channel`，不写系统临时目录。
    """
    v = os.getenv("OPENCLAW_RUN_ID_DIR", "").strip()
    return Path(v).resolve() if v else get_lib_root() / "output" / "deep-research" / "channel"


def get_browser_send_data_dir() -> Path:
    """浏览器发送数据持久化目录。

    优先读环境变量 `BROWSER_SEND_DATA_DIR`；未设置时落到库内
    `output/deep-research/browser_send_data`。
    """
    v = os.getenv("BROWSER_SEND_DATA_DIR", "").strip()
    return Path(v).resolve() if v else get_lib_root() / "output" / "deep-research" / "browser_send_data"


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
    优先级：AGENT_QRCODE_DIR > {data_dir}/login_qrcode
    """
    v = os.getenv("AGENT_QRCODE_DIR", "").strip()
    return Path(v).resolve() if v else get_data_dir() / "login_qrcode"
