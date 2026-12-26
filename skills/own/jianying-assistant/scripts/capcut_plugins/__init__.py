# -*- coding: utf-8 -*-
"""capcut-mate 官方插件本地化模块包

这些模块是用户从 capcut-mate(CapCut Mate 桌面客户端 / 云端) 导出的 Coze 插件的
本地 Python 化版本，handler(inputs) 接口与插件完全一致，内部调用 capcut-mate REST API。

- base url 统一读 CAPCUT_BASE_URL 环境变量(默认云端 jcaigc.cn)，以兼容本机客户端模式
- handler(inputs) 入参兼容 dict 与 object(CustomNamespace) 两种形态，返回 dict

说明: 模块最外层只做 import，不做网络/文件 IO；缺 requests 时由调用方
(scripts/*.py) 的依赖守卫给出可操作指引。
"""
from .create_draft import handler as create_draft_handler
from .video_infos import handler as video_infos_handler
from .caption_infos import handler as caption_infos_handler
from .add_images import handler as add_images_handler
from .add_audios import handler as add_audios_handler
from .add_videos import handler as add_videos_handler
from .add_captions import handler as add_captions_handler  # 即 add_text 插件
from .save_draft import handler as save_draft_handler  # 主流程未使用；create_single_shot 单镜头场景使用
from .create_single_shot import handler as create_single_shot_handler  # 单镜头一键草稿
from .split_audio_timeline import handler as split_audio_timeline_handler  # 音频时间线分割(本地)
from .split_video_timeline import handler as split_video_timeline_handler  # 视频时间线分割(本地)
from .imgs_infos import handler as imgs_infos_handler  # 图片转 infos(入参字段 imgs)
from .audio_infos import handler as audio_infos_handler  # 音频转 infos(入参字段 mp3_urls)
from .bgm_infos import handler as bgm_infos_handler  # BGM一站式: URL字符串+分镜数→按规划时间线构造timelines并转infos
from .effect_infos import handler as effect_infos_handler  # 特效 infos 构造(纯本地)
from .add_effects import handler as add_effects_handler  # 特效加草稿
from .download_draft import handler as download_draft_handler  # 草稿下载到本机剪映目录(纯标准库)

__all__ = [
    "create_draft_handler",
    "video_infos_handler",
    "caption_infos_handler",
    "imgs_infos_handler",
    "audio_infos_handler",
    "bgm_infos_handler",
    "add_images_handler",
    "add_audios_handler",
    "add_videos_handler",
    "add_captions_handler",
    "add_effects_handler",
    "save_draft_handler",
    "create_single_shot_handler",
    "split_audio_timeline_handler",
    "split_video_timeline_handler",
    "effect_infos_handler",
    "download_draft_handler",
]
