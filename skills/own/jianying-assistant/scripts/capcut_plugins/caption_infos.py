# -*- coding: utf-8 -*-
"""caption_infos 插件: 文字/字幕转 infos(把 texts + timelines + 样式转成 infos 串，供 add_text 使用)"""
import os
import requests

BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")


def to_serializable(obj):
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
        texts = param_obj.get('texts')
        timelines = param_obj.get('timelines')
        font_size = param_obj.get('font_size')
        keywords = param_obj.get('keywords')
        keyword_color = param_obj.get('keyword_color')
        keyword_font_size = param_obj.get('keyword_font_size')
        in_animation = param_obj.get('in_animation')
        in_animation_duration = param_obj.get('in_animation_duration')
        out_animation = param_obj.get('out_animation')
        out_animation_duration = param_obj.get('out_animation_duration')
        loop_animation = param_obj.get('loop_animation')
        loop_animation_duration = param_obj.get('loop_animation_duration')
        transition = param_obj.get('transition')
        transition_duration = param_obj.get('transition_duration')
    else:
        texts = getattr(param_obj, 'texts', None)
        timelines = getattr(param_obj, 'timelines', None)
        font_size = getattr(param_obj, 'font_size', None)
        keywords = getattr(param_obj, 'keywords', None)
        keyword_color = getattr(param_obj, 'keyword_color', None)
        keyword_font_size = getattr(param_obj, 'keyword_font_size', None)
        in_animation = getattr(param_obj, 'in_animation', None)
        in_animation_duration = getattr(param_obj, 'in_animation_duration', None)
        out_animation = getattr(param_obj, 'out_animation', None)
        out_animation_duration = getattr(param_obj, 'out_animation_duration', None)
        loop_animation = getattr(param_obj, 'loop_animation', None)
        loop_animation_duration = getattr(param_obj, 'loop_animation_duration', None)
        transition = getattr(param_obj, 'transition', None)
        transition_duration = getattr(param_obj, 'transition_duration', None)

    if not texts or not timelines:
        return {"error": "texts 和 timelines 不能为空", "infos": ""}
    if isinstance(texts, str):
        texts = [texts]

    timelines = to_serializable(timelines)

    payload = {"texts": texts, "timelines": timelines}
    if font_size is not None:
        payload["font_size"] = font_size
    if keywords is not None:
        payload["keywords"] = keywords
    if keyword_color is not None:
        payload["keyword_color"] = keyword_color
    if keyword_font_size is not None:
        payload["keyword_font_size"] = keyword_font_size
    if in_animation is not None:
        payload["in_animation"] = in_animation
    if in_animation_duration is not None:
        payload["in_animation_duration"] = in_animation_duration
    if out_animation is not None:
        payload["out_animation"] = out_animation
    if out_animation_duration is not None:
        payload["out_animation_duration"] = out_animation_duration
    if loop_animation is not None:
        payload["loop_animation"] = loop_animation
    if loop_animation_duration is not None:
        payload["loop_animation_duration"] = loop_animation_duration
    if transition is not None:
        payload["transition"] = transition
    if transition_duration is not None:
        payload["transition_duration"] = transition_duration

    api_url = f"{BASE_URL}/caption_infos"
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            return {"infos": data.get("infos"), "error": None}
        else:
            return {"error": f"API 请求失败 ({resp.status_code}): {resp.text}", "infos": ""}
    except Exception as e:
        return {"error": f"网络异常: {str(e)}", "infos": ""}
