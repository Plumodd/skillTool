"""
浏览器应用配置 - 对齐 cowork-agent appProfiles.ts

仅包含 Python 侧需要的字段：可执行文件查找路径、user-data-dir 支持标志、
默认启动参数。
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class BrowserAppPaths:
    """指定平台下的可执行文件候选路径"""
    executable: list[str] = field(default_factory=list)


@dataclass
class BrowserAppProfile:
    name: str
    display_name: str
    # 各平台候选路径
    paths: dict[str, BrowserAppPaths] = field(default_factory=dict)
    # 环境变量名，用户可显式覆盖路径
    executable_env_var: str = ""
    # supports_user_data_dir 语义（注意与 TS 不同）：
    #   Python 侧：True = 启动时传 --user-data-dir，False = 不传（Quark/Qwen 自管理 profile）。
    #   TS 侧：表示该 app 是否"支持" --user-data-dir，实际是否传由 launch 代码判断。
    # 未来对齐 TS 时若改动此字段，需同步 _spawn() 里的判断逻辑。
    supports_user_data_dir: bool = True
    # 启动参数（对齐 cowork-agent appProfiles.ts）
    # default_extra_args：所有 driver 共享
    # qri_extra_args：QRI driver 专用（当前 TS 侧全部为空，仅结构对齐防未来漂移）
    default_extra_args: list[str] = field(default_factory=list)
    qri_extra_args: list[str] = field(default_factory=list)


# ★ 对齐 cowork-agent: packages/agent-capabilities/src/tools/_shared/browser/appProfiles.ts
BROWSER_APP_PROFILES: dict[str, BrowserAppProfile] = {
    "quark": BrowserAppProfile(
        name="quark",
        display_name="Quark",
        paths={
            "darwin": BrowserAppPaths(executable=[
                "/Applications/Quark.app/Contents/MacOS/Quark",
            ]),
            "win32": BrowserAppPaths(executable=[
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Quark", "Application", "Quark.exe"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Quark", "Quark.exe"),
                os.path.join(os.environ.get("ProgramFiles", ""), "Quark", "Quark.exe"),
            ]),
        },
        executable_env_var="QUARK_INSTALL_PATH",
        supports_user_data_dir=False,  # ★ Quark 自管理 profile
        default_extra_args=[],
    ),
    "qwen": BrowserAppProfile(
        name="qwen",
        display_name="Qianwen",
        paths={
            "darwin": BrowserAppPaths(executable=[
                "/Applications/Qianwen.app/Contents/MacOS/Qianwen",
            ]),
            "win32": BrowserAppPaths(executable=[
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Qianwen", "Application", "Qianwen.exe"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Qianwen", "Qianwen.exe"),
                os.path.join(os.environ.get("ProgramFiles", ""), "Qianwen", "Qianwen.exe"),
            ]),
        },
        executable_env_var="QWEN_INSTALL_PATH",
        supports_user_data_dir=False,
        default_extra_args=["--nonchat"],
    ),
    "chrome": BrowserAppProfile(
        name="chrome",
        display_name="Google Chrome",
        paths={
            "darwin": BrowserAppPaths(executable=[
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
            ]),
            "win32": BrowserAppPaths(executable=[
                os.path.join(os.environ.get("ProgramFiles", ""), "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe"),
            ]),
            "linux": BrowserAppPaths(executable=[
                "/usr/bin/google-chrome",
                "/usr/bin/google-chrome-stable",
                "/usr/bin/chromium",
                "/usr/bin/chromium-browser",
            ]),
        },
        executable_env_var="CHROME_INSTALL_PATH",
        supports_user_data_dir=True,
        default_extra_args=[],
    ),
    "edge": BrowserAppProfile(
        name="edge",
        display_name="Microsoft Edge",
        paths={
            "darwin": BrowserAppPaths(executable=[
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            ]),
            "win32": BrowserAppPaths(executable=[
                os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
            ]),
            "linux": BrowserAppPaths(executable=[
                "/usr/bin/microsoft-edge",
                "/usr/bin/microsoft-edge-stable",
            ]),
        },
        executable_env_var="EDGE_INSTALL_PATH",
        supports_user_data_dir=True,
        default_extra_args=[],
    ),
}

# ★ 浏览器优先级，对齐 cowork-agent schema.browser.ts::DEFAULT_BROWSER_APP_PRIORITY = ['chrome', 'edge']
# quark/qwen 依然保留在 BROWSER_APP_PROFILES 中，用户可通过 LOCAL_SDK_BROWSER=quark 或
# LOCAL_SDK_BROWSER_EXECUTABLE 显式选用；默认自动发现只试 chrome / edge。
DEFAULT_BROWSER_PRIORITY = ["chrome", "edge"]


def get_profile(browser_type: str) -> BrowserAppProfile:
    key = (browser_type or "quark").lower()
    if key not in BROWSER_APP_PROFILES:
        raise ValueError(
            f"未知浏览器类型: {browser_type}，支持: {list(BROWSER_APP_PROFILES.keys())}"
        )
    return BROWSER_APP_PROFILES[key]


def find_browser_executable(browser_type: str) -> Optional[str]:
    """
    查找浏览器可执行文件路径。

    顺序：
      1. 环境变量（如 QUARK_INSTALL_PATH）
      2. 平台默认路径列表中第一个存在的
    """
    profile = get_profile(browser_type)

    # 1. 环境变量优先
    if profile.executable_env_var:
        env_path = os.environ.get(profile.executable_env_var, "").strip()
        if env_path and Path(env_path).exists():
            return env_path

    # 2. 平台默认路径
    platform_paths = profile.paths.get(sys.platform)
    if not platform_paths:
        return None

    for path in platform_paths.executable:
        if path and Path(path).exists():
            return path

    # 3. PATH 上按可执行名兜底
    candidates = {"chrome": "chrome", "edge": "msedge", "quark": "Quark", "qwen": "Qianwen"}
    found = shutil.which(candidates.get(browser_type, ""))
    return found


def auto_discover_browser(
    priority: Optional[list[str]] = None,
) -> tuple[Optional[str], Optional[str]]:
    """
    按优先级自动发现已安装的浏览器。

    Returns:
        (browser_type, executable_path)  全部找不到时返回 (None, None)
    """
    priority = priority or DEFAULT_BROWSER_PRIORITY
    for browser_type in priority:
        executable = find_browser_executable(browser_type)
        if executable:
            return browser_type, executable
    return None, None
