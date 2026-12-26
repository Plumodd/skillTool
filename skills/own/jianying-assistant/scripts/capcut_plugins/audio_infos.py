# -*- coding: utf-8 -*-
"""音频转 infos 插件 (audio_infos)

调 capcut-mate /audio_infos：传 mp3_urls(音频URL列表) + timelines([{start,end}]微秒)
+ volume(默认1.0)，返回 infos 串，供 add_audios 使用。

注意: 输入字段名是 mp3_urls(非 audio_urls)；与 split_audio_timeline(本地算时间线)分工不同——
本插件收已算好的 timelines 转 infos，时间线由 split_audio_timeline / split_video_timeline 产出。
base url 统一读 CAPCUT_BASE_URL 环境变量(默认云端 jcaigc.cn)。
"""
import os
import requests

CAPCUT_BASE_URL = os.environ.get(
    "CAPCUT_BASE_URL",
    "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1",
)


def to_serializable(obj):
    """递归将 CustomNamespace 或类似对象转换为普通 Python 类型"""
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

    # 提取参数（兼容 dict 和 object）
    if isinstance(param_obj, dict):
        mp3_urls = param_obj.get('mp3_urls')
        timelines = param_obj.get('timelines')
        volume = param_obj.get('volume', 1.0)
    else:
        mp3_urls = getattr(param_obj, 'mp3_urls', None)
        timelines = getattr(param_obj, 'timelines', None)
        volume = getattr(param_obj, 'volume', 1.0)

    # 参数校验
    if not mp3_urls or not timelines:
        return {"error": "mp3_urls 和 timelines 不能为空", "infos": ""}

    # 确保 mp3_urls 是列表
    if isinstance(mp3_urls, str):
        mp3_urls = [mp3_urls]

    # 关键修复：将 timelines 转换为普通 Python 类型
    timelines = to_serializable(timelines)

    # 调用官方 API
    api_url = f"{CAPCUT_BASE_URL}/audio_infos"
    payload = {
        "mp3_urls": mp3_urls,
        "timelines": timelines,
        "volume": volume
    }
    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            return {"infos": data.get("infos"), "error": None}
        else:
            return {"error": f"API 请求失败 ({resp.status_code}): {resp.text}", "infos": ""}
    except Exception as e:
        return {"error": f"网络异常: {str(e)}", "infos": ""}
