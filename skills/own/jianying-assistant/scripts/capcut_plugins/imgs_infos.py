# -*- coding: utf-8 -*-
"""图片转 infos 插件 (imgs_infos)

调 capcut-mate /imgs_infos：传 imgs(图片URL列表) + timelines([{start,end}]微秒)，
可选 width/height/转场(transition/transition_duration)与出入场/循环动画参数，
返回 infos 串，供 add_images 使用。

注意: 输入字段名是 imgs(非 image_urls)；比 video_infos 多转场/动画参数。
base url 统一读 CAPCUT_BASE_URL 环境变量(默认云端 jcaigc.cn)。
"""
import os
import requests

CAPCUT_BASE_URL = os.environ.get(
    "CAPCUT_BASE_URL",
    "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1",
)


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
        imgs = param_obj.get('imgs')
        timelines = param_obj.get('timelines')
        width = param_obj.get('width')
        height = param_obj.get('height')
        transition = param_obj.get('transition')
        transition_duration = param_obj.get('transition_duration')
        in_animation = param_obj.get('in_animation')
        in_animation_duration = param_obj.get('in_animation_duration')
        out_animation = param_obj.get('out_animation')
        out_animation_duration = param_obj.get('out_animation_duration')
        loop_animation = param_obj.get('loop_animation')
        loop_animation_duration = param_obj.get('loop_animation_duration')
    else:
        imgs = getattr(param_obj, 'imgs', None)
        timelines = getattr(param_obj, 'timelines', None)
        width = getattr(param_obj, 'width', None)
        height = getattr(param_obj, 'height', None)
        transition = getattr(param_obj, 'transition', None)
        transition_duration = getattr(param_obj, 'transition_duration', None)
        in_animation = getattr(param_obj, 'in_animation', None)
        in_animation_duration = getattr(param_obj, 'in_animation_duration', None)
        out_animation = getattr(param_obj, 'out_animation', None)
        out_animation_duration = getattr(param_obj, 'out_animation_duration', None)
        loop_animation = getattr(param_obj, 'loop_animation', None)
        loop_animation_duration = getattr(param_obj, 'loop_animation_duration', None)

    if not imgs or not timelines:
        return {"error": "imgs 和 timelines 不能为空", "infos": ""}
    if isinstance(imgs, str):
        imgs = [imgs]

    timelines = to_serializable(timelines)

    payload = {
        "imgs": imgs,
        "timelines": timelines
    }
    if width is not None:
        payload["width"] = width
    if height is not None:
        payload["height"] = height
    if transition is not None:
        payload["transition"] = transition
    if transition_duration is not None:
        payload["transition_duration"] = transition_duration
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

    api_url = f"{CAPCUT_BASE_URL}/imgs_infos"
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            return {"infos": data.get("infos"), "error": None}
        else:
            return {"error": f"API 请求失败 ({resp.status_code}): {resp.text}", "infos": ""}
    except Exception as e:
        return {"error": f"网络异常: {str(e)}", "infos": ""}
