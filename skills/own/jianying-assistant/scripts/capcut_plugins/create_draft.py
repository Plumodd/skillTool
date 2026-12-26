# -*- coding: utf-8 -*-
"""create_draft 插件: 创建草稿，返回 draft_id(从 draft_url 中切出纯 ID)"""
import os
import requests

BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)
    if isinstance(param_obj, dict):
        width = param_obj.get('width', 1080)
        height = param_obj.get('height', 1920)
    else:
        width = getattr(param_obj, 'width', 1080)
        height = getattr(param_obj, 'height', 1920)

    try:
        width = int(width) if width is not None else 1080
        height = int(height) if height is not None else 1920
    except (ValueError, TypeError):
        width = 1080
        height = 1920

    api_url = f"{BASE_URL}/create_draft"
    try:
        resp = requests.post(api_url, json={"width": width, "height": height}, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') == 0:
                draft_url = data.get('draft_url')
                # 取纯 draft_id：先按 draft_id= 切分，再去掉可能跟在后面的其它查询参数
                draft_id = draft_url.split('draft_id=')[-1].split('&')[0] if draft_url else None
                return {
                    "draft_id": draft_id,   # 仅输出纯 ID
                    "error": None
                }
            else:
                return {
                    "error": f"API 错误: {data.get('message')}",
                    "draft_id": ""
                }
        else:
            return {
                "error": f"HTTP 错误: {resp.status_code}",
                "draft_id": ""
            }
    except Exception as e:
        return {"error": f"网络异常: {str(e)}", "draft_id": ""}
