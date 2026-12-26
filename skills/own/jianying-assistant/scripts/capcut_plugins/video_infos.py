# -*- coding: utf-8 -*-
"""video_infos 插件: 视频转 infos(先把 video_urls + timelines 转成 infos 串，再喂 add_videos)"""
import os
import requests

BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")


def to_serializable(obj):
    """递归将 CustomNamespace 转换为普通 Python 类型"""
    if hasattr(obj, '__dict__'):
        return {k: to_serializable(v) for k, v in obj.__dict__.items()}
    elif isinstance(obj, (list, tuple)):
        return [to_serializable(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: to_serializable(v) for k, v in obj.items()}
    else:
        return obj


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)
    if isinstance(param_obj, dict):
        video_urls = param_obj.get('video_urls')
        timelines = param_obj.get('timelines')
        width = param_obj.get('width')
        height = param_obj.get('height')
        mask = param_obj.get('mask')
        volume = param_obj.get('volume', 1.0)
    else:
        video_urls = getattr(param_obj, 'video_urls', None)
        timelines = getattr(param_obj, 'timelines', None)
        width = getattr(param_obj, 'width', None)
        height = getattr(param_obj, 'height', None)
        mask = getattr(param_obj, 'mask', None)
        volume = getattr(param_obj, 'volume', 1.0)

    if not video_urls or not timelines:
        return {"error": "video_urls 和 timelines 不能为空", "infos": ""}
    if isinstance(video_urls, str):
        video_urls = [video_urls]

    timelines = to_serializable(timelines)

    payload = {
        "video_urls": video_urls,
        "timelines": timelines,
        "volume": volume
    }
    if width is not None:
        payload["width"] = width
    if height is not None:
        payload["height"] = height
    if mask is not None:
        payload["mask"] = mask

    api_url = f"{BASE_URL}/video_infos"
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            return {"infos": data.get("infos"), "error": None}
        else:
            return {"error": f"API 请求失败 ({resp.status_code}): {resp.text}", "infos": ""}
    except Exception as e:
        return {"error": f"网络异常: {str(e)}", "infos": ""}
