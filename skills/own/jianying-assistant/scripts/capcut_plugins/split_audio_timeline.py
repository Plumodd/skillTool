# -*- coding: utf-8 -*-
"""音频时间线分割插件 (split_audio_timeline)

输入音频链接列表 links，逐个解析时长（微秒），输出顺序拼接的时间轴。
- timelines: 每段 [{start, end}]（从 0 累加，多素材顺序拼接），单位微秒(μs)
- all_timelines: 整段 [{start: 0, end: total_duration}]

本地计算: 下载音频用 mutagen 解析时长，不出网调 capcut-mate REST。
依赖: requests(下载) + mutagen(解析时长)。
域名特判: vlabvod.com(剪映)仅带 UA；其他(火山/豆包)带 Referer/Origin=coze.cn 防盗链头。
"""
import requests
import tempfile
import os
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen import File


def get_audio_duration(url):
    """获取远程音频时长（微秒），根据域名动态选择请求头"""
    try:
        # 根据域名选择请求头
        if 'vlabvod.com' in url:
            # 剪映链接：只用 User-Agent
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/<REDACTED_IP> Safari/537.36',
            }
        else:
            # 其他链接（如火山/豆包）：使用防盗链请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/<REDACTED_IP> Safari/537.36',
                'Accept': 'audio/mpeg,audio/*;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Referer': 'https://www.coze.cn/',
                'Origin': 'https://www.coze.cn',
            }

        resp = requests.get(url, timeout=30, headers=headers)
        resp.raise_for_status()  # 如果状态码非200，抛出HTTPError

        # 保存临时文件
        with tempfile.NamedTemporaryFile(suffix='.tmp', delete=False) as f:
            f.write(resp.content)
            temp_path = f.name

        # 根据扩展名选择解析器
        ext = os.path.splitext(url.split('?')[0])[1].lower()
        if ext in ['.mp3']:
            audio = MP3(temp_path)
        elif ext in ['.mp4', '.m4a', '.m4b']:
            audio = MP4(temp_path)
        else:
            audio = File(temp_path)
            if audio is None or not hasattr(audio.info, 'length'):
                raise ValueError("无法解析音频时长")
        duration_sec = audio.info.length
        os.unlink(temp_path)
        return int(duration_sec * 1_000_000)
    except requests.exceptions.HTTPError as e:
        # 捕获HTTP错误，返回状态码和响应内容前200字符
        detail = resp.text[:200] if hasattr(resp, 'text') else ''
        raise ValueError(f"HTTP {resp.status_code}: {detail}")
    except requests.exceptions.RequestException as e:
        raise ValueError(f"网络请求失败: {str(e)}")
    except Exception as e:
        raise ValueError(f"获取音频时长失败: {str(e)}")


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
    for idx, url in enumerate(links):
        try:
            dur = get_audio_duration(url)
            durations.append(dur)
        except Exception as e:
            return {
                "error": f"第 {idx+1} 个链接解析失败: {str(e)}",
                "all_timelines": [],
                "timelines": []
            }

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
