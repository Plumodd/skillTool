# -*- coding: utf-8 -*-
"""视频时间线分割插件 (split_video_timeline)

输入视频链接列表 links，逐个解析时长（微秒），输出顺序拼接的时间轴。
- timelines: 每段 [{start, end}]（从 0 累加，多素材顺序拼接），单位微秒(μs)
- all_timelines: 整段 [{start: 0, end: total_duration}]

本地计算: 下载视频用 mutagen 解析时长，不出网调 capcut-mate REST。
依赖: requests(下载) + mutagen(解析时长)。
注意: 与 split_audio_timeline 对称，但本插件无域名特判(仅带 UA)，出错时直接 return str(e)(不分索引)。
"""
import requests
import tempfile
import os
from mutagen.mp4 import MP4
from mutagen import File


def get_video_duration(url):
    """获取远程视频时长（微秒）"""
    try:
        resp = requests.get(url, timeout=30, headers={'User-Agent': 'Mozilla/5.0'})
        resp.raise_for_status()
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as f:
            f.write(resp.content)
            temp_path = f.name
        ext = os.path.splitext(url.split('?')[0])[1].lower()
        if ext in ['.mp4', '.m4v', '.mov']:
            video = MP4(temp_path)
            duration_sec = video.info.length
        else:
            video = File(temp_path)
            if video is None or not hasattr(video.info, 'length'):
                raise ValueError("无法获取视频时长")
            duration_sec = video.info.length
        os.unlink(temp_path)
        return int(duration_sec * 1_000_000)
    except Exception as e:
        raise ValueError(f"获取视频时长失败: {str(e)}")


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)

    if isinstance(param_obj, dict):
        links = param_obj.get('links', [])
    elif hasattr(param_obj, 'links'):
        links = param_obj.links
    else:
        return {"error": "缺少 links 参数", "all_timelines": [], "timelines": []}

    if not links:
        return {"error": "links 不能为空", "all_timelines": [], "timelines": []}

    durations = []
    for url in links:
        try:
            dur = get_video_duration(url)
            durations.append(dur)
        except Exception as e:
            return {"error": str(e), "all_timelines": [], "timelines": []}

    total_duration = sum(durations)
    all_timelines = [{"start": 0, "end": total_duration}]

    timelines = []
    current = 0
    for dur in durations:
        start = current
        end = current + dur
        timelines.append({"start": start, "end": end})
        current = end

    return {
        "all_timelines": all_timelines,
        "timelines": timelines,
        "error": None
    }
