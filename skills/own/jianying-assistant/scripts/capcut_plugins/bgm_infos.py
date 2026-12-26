# -*- coding: utf-8 -*-
"""BGM 一站式 infos 构造器 (bgm_infos)

用途：把"BGM URL 字符串 + 分镜数"一步转成 add_audios 可用的 infos。
内部直接调 audio_infos_handler，调用方只需再传 draft_id 调 add_audios。

铁律（黑屏教训 2026-09-06）：BGM 时间线只认规划时间线——
    end = 分镜数 × 每镜时长(默认5s) × 1000000 微秒
永不参考素材实测时长(视频轨实测/mutagen/BGM 实际长度)。任何超出规划时间线的
音频段都会把画布拉长，视频轨结束后露黑屏。

入参(兼容 dict 与 object):
    bgm_url: str          BGM 音频 URL(单个字符串；也兼容 mp3_urls 列表)
    shot_count: int       分镜数(必填)，end = shot_count * per_shot_us
    per_shot_us: int      每分镜时长微秒，默认 5000000(5秒)
    volume: float         BGM 音量，默认 0.25(背景档)

返回: {"infos": "<供 add_audios 的 infos 串>", "error": None}
"""
from .audio_infos import handler as audio_infos_handler


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)

    if isinstance(param_obj, dict):
        bgm_url = param_obj.get('bgm_url')
        mp3_urls = param_obj.get('mp3_urls')
        shot_count = param_obj.get('shot_count')
        per_shot_us = param_obj.get('per_shot_us', 5000000)
        volume = param_obj.get('volume', 0.25)
    else:
        bgm_url = getattr(param_obj, 'bgm_url', None)
        mp3_urls = getattr(param_obj, 'mp3_urls', None)
        shot_count = getattr(param_obj, 'shot_count', None)
        per_shot_us = getattr(param_obj, 'per_shot_us', 5000000)
        volume = getattr(param_obj, 'volume', 0.25)

    # URL 归一：bgm_url 字符串优先，兼容 mp3_urls(字符串或列表)
    if not mp3_urls:
        mp3_urls = bgm_url
    if isinstance(mp3_urls, str):
        mp3_urls = [mp3_urls]

    if not mp3_urls:
        return {"error": "bgm_url(或 mp3_urls) 不能为空", "infos": ""}
    if not shot_count:
        return {"error": "shot_count(分镜数) 不能为空——BGM 长度=分镜数×每镜时长，禁止传实测时长", "infos": ""}

    total_us = int(shot_count) * int(per_shot_us)
    # 扁平 timelines(嵌套格式会被 API 参数校验拒绝，实测 2026-09-06)
    timelines = [{"start": 0, "end": total_us}]

    return audio_infos_handler({
        "mp3_urls": mp3_urls,
        "timelines": timelines,
        "volume": volume,
    })
