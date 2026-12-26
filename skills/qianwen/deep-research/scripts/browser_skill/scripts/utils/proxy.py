# scripts/utils/proxy.py
"""
清除系统代理环境变量，避免 httpx / websockets / requests 等库
把本地请求（127.0.0.1）发送给代理（如 Privoxy）。
"""

import os

_PROXY_KEYS = [
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
]

_NO_PROXY_HOSTS = "127.0.0.1,localhost,0.0.0.0,::1"


def clear_local_proxy() -> None:
    """
    清除代理环境变量，并设置 NO_PROXY。
    在进程启动最早处调用一次即可，子进程会继承干净的环境。
    """
    removed = []
    for key in _PROXY_KEYS:
        if key in os.environ:
            os.environ.pop(key)
            removed.append(key)

    # 设置 NO_PROXY，即使代理还在也跳过本地地址
    os.environ.setdefault("NO_PROXY", _NO_PROXY_HOSTS)
    os.environ.setdefault("no_proxy", _NO_PROXY_HOSTS)

    if removed:
        import logging
        logging.getLogger(__name__).warning(
            f"[Proxy] 已清除代理环境变量: {removed}，"
            f"NO_PROXY={_NO_PROXY_HOSTS}"
        )
