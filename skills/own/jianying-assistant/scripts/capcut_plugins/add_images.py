# -*- coding: utf-8 -*-
"""add_images 插件: 把 image_infos(已转好的 infos 串) 加进草稿"""
import os
import requests

BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)
    if isinstance(param_obj, dict):
        draft_id = param_obj.get('draft_id')
        image_infos = param_obj.get('image_infos')
        draft_url = param_obj.get('draft_url')
    else:
        draft_id = getattr(param_obj, 'draft_id', None)
        image_infos = getattr(param_obj, 'image_infos', None)
        draft_url = getattr(param_obj, 'draft_url', None)

    if not image_infos:
        return {"error": "缺少 image_infos 参数", "draft_id": "", "image_ids": [], "segment_ids": [], "segment_infos": [], "track_id": "", "message": ""}
    if not draft_id and not draft_url:
        return {"error": "缺少 draft_id 或 draft_url 参数", "draft_id": "", "image_ids": [], "segment_ids": [], "segment_infos": [], "track_id": "", "message": ""}
    if not draft_url and draft_id:
        draft_url = f"{BASE_URL}/get_draft?draft_id={draft_id}"

    api_url = f"{BASE_URL}/add_images"
    payload = {
        "draft_url": draft_url,
        "image_infos": image_infos
    }
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') == 0:
                return {
                    "draft_id": draft_id,
                    "image_ids": data.get('image_ids', []),
                    "segment_ids": data.get('segment_ids', []),
                    "segment_infos": data.get('segment_infos', []),
                    "track_id": data.get('track_id', ''),
                    "message": data.get('message', '成功'),
                    "error": None
                }
            else:
                return {
                    "error": f"API 错误: {data.get('message')}",
                    "draft_id": draft_id,
                    "image_ids": [],
                    "segment_ids": [],
                    "segment_infos": [],
                    "track_id": "",
                    "message": ""
                }
        else:
            return {
                "error": f"HTTP 错误: {resp.status_code} - {resp.text}",
                "draft_id": draft_id,
                "image_ids": [],
                "segment_ids": [],
                "segment_infos": [],
                "track_id": "",
                "message": ""
            }
    except Exception as e:
        return {
            "error": f"网络异常: {str(e)}",
            "draft_id": draft_id,
            "image_ids": [],
            "segment_ids": [],
            "segment_infos": [],
            "track_id": "",
            "message": ""
        }
