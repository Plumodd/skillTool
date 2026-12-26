"""
local_browser_sdk - browser-skill 本地浏览器 SDK

设计：
- 与 cowork-agent BrowserUseTool 同源（共用 @public/browser-remote-interface npm 包）
- CDP 端口固定 9200，与 cowork-agent BrowserLauncher.ts 对齐
- 任务级 stdio MCP 子进程隔离（参考 local_sdk_v2）
- 接口与 NewBrowserSDKToolkit 对齐，可被 new_run_task.py 透明替换
"""

from .factory import LocalBrowserSDKFactory
from .toolkit import LocalBrowserSDK
from .config import LocalBrowserSDKConfig

__all__ = [
    "LocalBrowserSDKFactory",
    "LocalBrowserSDK",
    "LocalBrowserSDKConfig",
]
