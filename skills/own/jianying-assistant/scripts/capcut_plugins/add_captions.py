# -*- coding: utf-8 -*-
"""add_captions 插件(即 add_text): 把 text_infos 加进草稿作为字幕/标题

注意: 本插件收的字段是 text_infos(转成 captions 串)，与 caption_infos 插件输出的 infos
字段名不同。两者是否为同一格式需在 assemble_draft.py 改写时与用户确认。
"""
import os
import json
import requests

BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)

    if isinstance(param_obj, dict):
        draft_id = param_obj.get('draft_id')
        text_infos = param_obj.get('text_infos')
        draft_url = param_obj.get('draft_url')
        font = param_obj.get('font')
        font_size = param_obj.get('font_size')
        text_color = param_obj.get('text_color')
        border_color = param_obj.get('border_color')
        letter_spacing = param_obj.get('letter_spacing')
        line_spacing = param_obj.get('line_spacing')
        transform_x = param_obj.get('transform_x')
        transform_y = param_obj.get('transform_y')
        alignment = param_obj.get('alignment')
        alpha = param_obj.get('alpha')
        scale_x = param_obj.get('scale_x')
        scale_y = param_obj.get('scale_y')
        style_text = param_obj.get('style_text')
    else:
        draft_id = getattr(param_obj, 'draft_id', None)
        text_infos = getattr(param_obj, 'text_infos', None)
        draft_url = getattr(param_obj, 'draft_url', None)
        font = getattr(param_obj, 'font', None)
        font_size = getattr(param_obj, 'font_size', None)
        text_color = getattr(param_obj, 'text_color', None)
        border_color = getattr(param_obj, 'border_color', None)
        letter_spacing = getattr(param_obj, 'letter_spacing', None)
        line_spacing = getattr(param_obj, 'line_spacing', None)
        transform_x = getattr(param_obj, 'transform_x', None)
        transform_y = getattr(param_obj, 'transform_y', None)
        alignment = getattr(param_obj, 'alignment', None)
        alpha = getattr(param_obj, 'alpha', None)
        scale_x = getattr(param_obj, 'scale_x', None)
        scale_y = getattr(param_obj, 'scale_y', None)
        style_text = getattr(param_obj, 'style_text', None)

    if not text_infos:
        return {"error": "缺少 text_infos 参数", "draft_id": "", "caption_ids": [], "segment_ids": [], "segment_infos": [], "track_id": "", "message": ""}

    if not draft_id and not draft_url:
        return {"error": "缺少 draft_id 或 draft_url 参数", "draft_id": "", "caption_ids": [], "segment_ids": [], "segment_infos": [], "track_id": "", "message": ""}

    if not draft_url and draft_id:
        draft_url = f"{BASE_URL}/get_draft?draft_id={draft_id}"

    # 确保 text_infos 是字符串格式的 JSON 数组
    if isinstance(text_infos, list):
        captions_str = json.dumps(text_infos, ensure_ascii=False)
    elif isinstance(text_infos, str):
        try:
            json.loads(text_infos)
            captions_str = text_infos
        except Exception:
            captions_str = text_infos
    else:
        captions_str = json.dumps(text_infos, ensure_ascii=False)

    payload = {
        "draft_url": draft_url,
        "captions": captions_str   # 官方文档中的字段名是 captions
    }

    if font is not None:
        payload["font"] = font
    if font_size is not None:
        payload["font_size"] = font_size
    if text_color is not None:
        payload["text_color"] = text_color
    if border_color is not None:
        payload["border_color"] = border_color
    if letter_spacing is not None:
        payload["letter_spacing"] = letter_spacing
    if line_spacing is not None:
        payload["line_spacing"] = line_spacing
    if transform_x is not None:
        payload["transform_x"] = transform_x
    if transform_y is not None:
        payload["transform_y"] = transform_y
    if alignment is not None:
        payload["alignment"] = alignment
    if alpha is not None:
        payload["alpha"] = alpha
    if scale_x is not None:
        payload["scale_x"] = scale_x
    if scale_y is not None:
        payload["scale_y"] = scale_y
    if style_text is not None:
        payload["style_text"] = style_text

    api_url = f"{BASE_URL}/add_captions"
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') == 0:
                return {
                    "draft_id": draft_id,
                    "caption_ids": data.get('caption_ids', []),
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
                    "caption_ids": [],
                    "segment_ids": [],
                    "segment_infos": [],
                    "track_id": "",
                    "message": ""
                }
        else:
            return {
                "error": f"HTTP 错误: {resp.status_code} - {resp.text}",
                "draft_id": draft_id,
                "caption_ids": [],
                "segment_ids": [],
                "segment_infos": [],
                "track_id": "",
                "message": ""
            }
    except Exception as e:
        return {
            "error": f"网络异常: {str(e)}",
            "draft_id": draft_id,
            "caption_ids": [],
            "segment_ids": [],
            "segment_infos": [],
            "track_id": "",
            "message": ""
        }
