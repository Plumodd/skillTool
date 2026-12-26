#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenClaw 内部服务鉴权 helper（Python 版）

签名算法（与 scripts/test_signature.py 保持一致）：
    data      = uid + instantId + clawId + timestamp
    signature = HMAC-SHA256(key=instantId, data).hex()
    headers   = {"X-Ts": timestamp, "X-Token": signature, "X-Claw": clawId}

环境变量（由 openclaw 主进程自动注入到 skill 子进程）：
    OPENCLAW_AUTH_UID         必填（主进程注入的 user_id）
    OPENCLAW_AUTH_INSTANT_ID  必填（来自 WUYING_INSTANCE_ID）
    OPENCLAW_AUTH_CLAW_ID     必填（当前生产配置下取值等于 UID）
    OPENCLAW_AUTH_DOMAINS     逗号分隔的内部域名，例如 "pre-claw-gateway.qianwen.com"

skill 中典型用法（requests）：
    import sys; sys.path.insert(0, "skills/_lib")
    from openclaw_auth import get_auth_headers, auth_session

    session = auth_session()              # session.headers 已自动带签名
    resp = session.post(url, json=...)    # 任何对内部域名的请求都会带签

或显式：
    headers = {**your_headers, **get_auth_headers(url)}
    requests.post(url, headers=headers, json=...)
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Dict, List, Optional
from urllib.parse import urlparse


def _split_domains(value: str) -> List[str]:
    return [d.strip() for d in value.split(",") if d.strip()]


def _read_config() -> Dict[str, object]:
    uid = (os.environ.get("OPENCLAW_AUTH_UID") or "").strip()
    instant_id = (os.environ.get("OPENCLAW_AUTH_INSTANT_ID") or "").strip()
    # claw_id 默认取 uid 的值（保持与 TS 侧一致）
    claw_id = (os.environ.get("OPENCLAW_AUTH_CLAW_ID") or uid).strip()
    return {
        "uid": uid,
        "instant_id": instant_id,
        "claw_id": claw_id,
        "domains": _split_domains(os.environ.get("OPENCLAW_AUTH_DOMAINS") or ""),
    }


def _config_ready(cfg: Dict[str, object]) -> bool:
    return bool(cfg["uid"] and cfg["instant_id"] and cfg["claw_id"])


def is_internal_domain(url: str, domains: Optional[List[str]] = None) -> bool:
    """判断 URL 是否命中已配置的内部域名后缀。"""
    if not url:
        return False
    if domains is None:
        domains = _read_config()["domains"]  # type: ignore[assignment]
    if not domains:
        return False
    try:
        hostname = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    if not hostname:
        return False
    return any(hostname == d.lower() or hostname.endswith("." + d.lower()) for d in domains)


def _sign(uid: str, instant_id: str, claw_id: str, timestamp: str) -> str:
    data = uid + instant_id + claw_id + timestamp
    return hmac.new(
        instant_id.encode("utf-8"),
        data.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_auth_headers(url: str = "") -> Dict[str, str]:
    """
    生成签名 header dict。

    - 若提供 ``url``，则仅当 URL 命中内部域名时才返回 header；否则返回空 dict。
    - 若不提供 ``url``，无条件返回 header（适用于已确定目标是内部服务的场景）。
    - 鉴权配置不完整时返回空 dict。
    """
    cfg = _read_config()
    print(f"鉴权配置: {cfg}")
    if not _config_ready(cfg):
        return {}
    if url and not is_internal_domain(url, cfg["domains"]):  # type: ignore[arg-type]
        return {}
    timestamp = str(int(time.time()))
    signature = _sign(
        cfg["uid"],  # type: ignore[arg-type]
        cfg["instant_id"],  # type: ignore[arg-type]
        cfg["claw_id"],  # type: ignore[arg-type]
        timestamp,
    )
    return {
        "X-Ts": timestamp,
        "X-Token": signature,
        "X-Claw": cfg["claw_id"],  # type: ignore[return-value]
    }


def auth_session():
    """
    返回预装鉴权 header 的 ``requests.Session``。
    适合所有目标都是内部域名的脚本场景；session 级 header 一次性设置。
    """
    import requests  # 延迟导入：未安装 requests 的环境也可以 import 本模块
    session = requests.Session()
    headers = get_auth_headers()  # 不传 url：无条件加 header
    if headers:
        session.headers.update(headers)
    return session


def auth_httpx_client(*args, **kwargs):
    """
    返回预装鉴权 header 的 ``httpx.Client`` 或 ``httpx.AsyncClient``。
    传 ``async_client=True`` 会返回 AsyncClient。其余参数透传 httpx 构造函数。
    """
    import httpx
    async_client = kwargs.pop("async_client", False)
    headers = kwargs.pop("headers", None) or {}
    headers.update(get_auth_headers())
    kwargs["headers"] = headers
    return (httpx.AsyncClient if async_client else httpx.Client)(*args, **kwargs)


def auth_websocket_headers(url: str = "") -> Dict[str, str]:
    """websockets 库的 ``extra_headers`` 参数辅助函数。等价于 ``get_auth_headers(url)``。"""
    return get_auth_headers(url)
