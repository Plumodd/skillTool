# -*- coding: utf-8 -*-
"""单镜头一键草稿插件 (create_single_shot)

给定草稿宽高 + 时长 + 可选素材(视频/音频/图片/字幕)，一键创建单镜头草稿。
内部串联: create_draft -> add_videos / add_audios / add_images / add_captions -> save_draft。
素材 infos 串由本插件内联构造(等价 *_infos 插件的输出)，直接喂 add_*。

base url 统一读 CAPCUT_BASE_URL 环境变量(默认云端 jcaigc.cn)，以兼容本机客户端模式。
"""
import os
import requests
import json

CAPCUT_BASE_URL = os.environ.get(
    "CAPCUT_BASE_URL",
    "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1",
)


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)

    # 提取参数（使用 draft_width, draft_height）
    if isinstance(param_obj, dict):
        draft_width = param_obj.get('draft_width', 1080)
        draft_height = param_obj.get('draft_height', 1920)
        duration = param_obj.get('duration')
        video_url = param_obj.get('video_url')
        audio_url = param_obj.get('audio_url')
        img_url = param_obj.get('img_url')
        captions = param_obj.get('captions')
        font_size = param_obj.get('font_size')
        text_color = param_obj.get('text_color')
        text_transform_y = param_obj.get('text_transform_y')
    else:
        draft_width = getattr(param_obj, 'draft_width', 1080)
        draft_height = getattr(param_obj, 'draft_height', 1920)
        duration = getattr(param_obj, 'duration', None)
        video_url = getattr(param_obj, 'video_url', None)
        audio_url = getattr(param_obj, 'audio_url', None)
        img_url = getattr(param_obj, 'img_url', None)
        captions = getattr(param_obj, 'captions', None)
        font_size = getattr(param_obj, 'font_size', None)
        text_color = getattr(param_obj, 'text_color', None)
        text_transform_y = getattr(param_obj, 'text_transform_y', None)

    # 转换为整数
    try:
        width = int(draft_width) if draft_width is not None else 1080
        height = int(draft_height) if draft_height is not None else 1920
    except Exception:
        width, height = 1080, 1920

    # ==================== 1. 创建草稿 ====================
    create_url = f"{CAPCUT_BASE_URL}/create_draft"
    try:
        resp = requests.post(create_url, json={"width": width, "height": height}, timeout=30)
        if resp.status_code != 200:
            return {"error": f"创建草稿失败: HTTP {resp.status_code}", "draft_id": ""}
        data = resp.json()
        if data.get('code') != 0:
            return {"error": f"创建草稿失败: {data.get('message')}", "draft_id": ""}
        draft_url = data.get('draft_url')
        if not draft_url:
            return {"error": "创建草稿返回缺少 draft_url", "draft_id": ""}
        if 'draft_id=' in draft_url:
            draft_id = draft_url.split('draft_id=')[-1].split('&')[0]
        else:
            draft_id = draft_url
    except Exception as e:
        return {"error": f"创建草稿网络异常: {str(e)}", "draft_id": ""}

    # 构建后续接口需要的完整 draft_url
    draft_url_full = f"{CAPCUT_BASE_URL}/get_draft?draft_id={draft_id}"
    api_base = CAPCUT_BASE_URL

    # ==================== 2. 添加素材并保存 ====================
    try:
        # 2.1 添加视频（如果有）
        if video_url:
            if not duration:
                return {"error": "添加视频需要 duration 参数（微秒）", "draft_id": draft_id}
            try:
                duration_int = int(duration)
            except Exception:
                return {"error": "duration 必须是整数（微秒）", "draft_id": draft_id}
            video_infos = json.dumps([{
                "video_url": video_url,
                "start": 0,
                "end": duration_int,
                "volume": 1.0
            }])
            resp = requests.post(f"{api_base}/add_videos", json={
                "draft_url": draft_url_full,
                "video_infos": video_infos
            }, timeout=30)
            if resp.status_code != 200 or resp.json().get('code') != 0:
                return {"error": f"添加视频失败: {resp.text}", "draft_id": draft_id}

        # 2.2 添加音频（如果有）
        if audio_url:
            audio_infos_str = None
            if isinstance(audio_url, str) and audio_url.strip().startswith('['):
                try:
                    test_list = json.loads(audio_url)
                    if isinstance(test_list, list):
                        audio_infos_str = audio_url
                except Exception:
                    pass
            if audio_infos_str is None:
                if not duration:
                    return {"error": "添加音频需要 duration 参数（微秒）", "draft_id": draft_id}
                try:
                    duration_int = int(duration)
                except Exception:
                    return {"error": "duration 必须是整数（微秒）", "draft_id": draft_id}
                audio_infos_str = json.dumps([{
                    "audio_url": audio_url,
                    "start": 0,
                    "end": duration_int,
                    "volume": 1.0
                }])
            resp = requests.post(f"{api_base}/add_audios", json={
                "draft_url": draft_url_full,
                "audio_infos": audio_infos_str
            }, timeout=30)
            if resp.status_code != 200 or resp.json().get('code') != 0:
                return {"error": f"添加音频失败: {resp.text}", "draft_id": draft_id}

        # 2.3 添加图片（如果有）
        if img_url:
            if not duration:
                return {"error": "添加图片需要 duration 参数（微秒）", "draft_id": draft_id}
            try:
                duration_int = int(duration)
            except Exception:
                return {"error": "duration 必须是整数（微秒）", "draft_id": draft_id}
            img_infos = json.dumps([{
                "image_url": img_url,
                "start": 0,
                "end": duration_int
            }])
            resp = requests.post(f"{api_base}/add_images", json={
                "draft_url": draft_url_full,
                "image_infos": img_infos
            }, timeout=30)
            if resp.status_code != 200 or resp.json().get('code') != 0:
                return {"error": f"添加图片失败: {resp.text}", "draft_id": draft_id}

        # 2.4 添加字幕（如果有）
        if captions:
            if not duration:
                return {"error": "添加字幕需要 duration 参数（微秒）", "draft_id": draft_id}
            try:
                duration_int = int(duration)
            except Exception:
                return {"error": "duration 必须是整数（微秒）", "draft_id": draft_id}

            if isinstance(captions, list) and len(captions) > 0:
                caption_list = []
                for item in captions:
                    if hasattr(item, '__dict__'):
                        item = vars(item)
                    try:
                        start_us = int(item.get('start_time', item.get('start', 0)))
                        end_us = int(item.get('end_time', item.get('end', 0)))
                        caption_text = str(item.get('text', ''))
                    except Exception:
                        continue
                    if not caption_text:
                        continue
                    if end_us >= duration_int:
                        end_us = duration_int - 1
                    if end_us <= start_us:
                        continue
                    caption_list.append({
                        "text": caption_text,
                        "start": start_us,
                        "end": end_us
                    })
                if caption_list:
                    captions_json = json.dumps(caption_list)
                else:
                    captions_json = "[]"
            else:
                captions_json = json.dumps([{
                    "text": str(captions),
                    "start": 0,
                    "end": duration_int
                }])

            payload = {
                "draft_url": draft_url_full,
                "captions": captions_json
            }
            if font_size is not None:
                payload["font_size"] = font_size
            if text_color is not None:
                payload["text_color"] = text_color
            if text_transform_y is not None:
                payload["transform_y"] = text_transform_y

            resp = requests.post(f"{api_base}/add_captions", json=payload, timeout=30)
            if resp.status_code != 200 or resp.json().get('code') != 0:
                return {"error": f"添加字幕失败: {resp.text}", "draft_id": draft_id}

        # 2.5 保存草稿
        resp = requests.post(f"{api_base}/save_draft", json={"draft_url": draft_url_full}, timeout=30)
        if resp.status_code != 200 or resp.json().get('code') != 0:
            return {"error": f"保存草稿失败: {resp.text}", "draft_id": draft_id}

        return {"draft_id": draft_id, "error": None, "message": "草稿创建成功"}

    except Exception as e:
        return {"error": f"网络异常: {str(e)}", "draft_id": draft_id}
