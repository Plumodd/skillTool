# -*- coding: utf-8 -*-
"""save_draft 插件 —— DEPRECATED

用户明确说明: 此插件没用、之前一直没用到。落盘仅为完整性保留，
assemble_draft.py 改造时应删除对应的 save_draft 调用，不依赖本模块。
"""
import os
import requests

BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)
    if isinstance(param_obj, dict):
        draft_id = param_obj.get('draft_id')
        draft_url = param_obj.get('draft_url')
    else:
        draft_id = getattr(param_obj, 'draft_id', None)
        draft_url = getattr(param_obj, 'draft_url', None)

    if not draft_id and not draft_url:
        return {"error": "缺少 draft_id 或 draft_url 参数", "success": False, "message": ""}
    if not draft_url and draft_id:
        draft_url = f"{BASE_URL}/get_draft?draft_id={draft_id}"

    api_url = f"{BASE_URL}/save_draft"
    payload = {"draft_url": draft_url}
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') == 0:
                return {
                    "success": True,
                    "message": data.get('message', '保存成功'),
                    "error": None
                }
            else:
                return {
                    "error": f"API 错误: {data.get('message')}",
                    "success": False,
                    "message": ""
                }
        else:
            return {
                "error": f"HTTP 错误: {resp.status_code} - {resp.text}",
                "success": False,
                "message": ""
            }
    except Exception as e:
        return {
            "error": f"网络异常: {str(e)}",
            "success": False,
            "message": ""
        }
