# -*- coding: utf-8 -*-
"""特效加草稿插件 (add_effects) —— 特效两件套之 2/2

调 capcut-mate /add_effects：传 draft_url(由 draft_id 拼 get_draft 链接) + effect_infos
(effect_infos 构造器的输出 JSON 串)，返回 effect_ids/segment_ids/track_id。

容错: effect_infos 若为无效 JSON 字符串则按单个特效名包装(默认 0~3s)；
list/tuple 直接序列化；其他类型包成单元素列表。
base url 统一读 CAPCUT_BASE_URL 环境变量(默认云端 jcaigc.cn)。
"""
import os
import requests
import json

CAPCUT_BASE_URL = os.environ.get(
    "CAPCUT_BASE_URL",
    "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1",
)


def handler(inputs):
    # ---------- 1. 安全提取参数 ----------
    if hasattr(inputs, 'input'):
        param_obj = inputs.input
    else:
        param_obj = inputs

    def to_primitive(obj):
        if isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        if isinstance(obj, (list, tuple)):
            return [to_primitive(item) for item in obj]
        if isinstance(obj, dict):
            return {k: to_primitive(v) for k, v in obj.items()}
        if hasattr(obj, '__dict__'):
            return to_primitive(obj.__dict__)
        try:
            return dict(obj)
        except Exception:
            return str(obj)

    params = to_primitive(param_obj)

    draft_id = params.get('draft_id')
    effect_infos = params.get('effect_infos')

    # ---------- 2. 参数校验 ----------
    if not effect_infos:
        return {
            "error": "缺少 effect_infos 参数",
            "draft_id": "",
            "effect_ids": [],
            "segment_ids": [],
            "track_id": "",
            "message": ""
        }

    if not draft_id:
        return {
            "error": "缺少 draft_id 参数",
            "draft_id": "",
            "effect_ids": [],
            "segment_ids": [],
            "track_id": "",
            "message": ""
        }

    # ---------- 3. 构建 draft_url ----------
    draft_url = f"{CAPCUT_BASE_URL}/get_draft?draft_id={draft_id}"

    # ---------- 4. 处理 effect_infos，确保为 JSON 字符串 ----------
    # 如果传入的是字符串，直接使用（需要验证是否为有效JSON）
    if isinstance(effect_infos, str):
        try:
            # 验证是否为有效JSON
            json.loads(effect_infos)
            effect_infos_str = effect_infos
        except Exception:
            # 如果无效，假设是单个特效名称，包装成合法结构
            effect_infos_str = json.dumps([{"effect_title": effect_infos, "start": 0, "end": 3000000}], ensure_ascii=False)
    elif isinstance(effect_infos, (list, tuple)):
        # 如果是数组，序列化为字符串
        effect_infos_str = json.dumps(effect_infos, ensure_ascii=False)
    else:
        # 其他类型（如单个字典），转为列表再序列化
        effect_infos_str = json.dumps([effect_infos], ensure_ascii=False)

    # ---------- 5. 调用 API ----------
    api_url = f"{CAPCUT_BASE_URL}/add_effects"
    payload = {
        "draft_url": draft_url,
        "effect_infos": effect_infos_str
    }

    try:
        resp = requests.post(api_url, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') == 0:
                return {
                    "draft_id": draft_id,
                    "effect_ids": data.get('effect_ids', []),
                    "segment_ids": data.get('segment_ids', []),
                    "track_id": data.get('track_id', ''),
                    "message": data.get('message', '成功'),
                    "error": None
                }
            else:
                return {
                    "error": f"API 错误: {data.get('message')}",
                    "draft_id": draft_id,
                    "effect_ids": [],
                    "segment_ids": [],
                    "track_id": "",
                    "message": ""
                }
        else:
            return {
                "error": f"HTTP 错误: {resp.status_code} - {resp.text[:200]}",
                "draft_id": draft_id,
                "effect_ids": [],
                "segment_ids": [],
                "track_id": "",
                "message": ""
            }
    except Exception as e:
        return {
            "error": f"网络异常: {str(e)}",
            "draft_id": draft_id,
            "effect_ids": [],
            "segment_ids": [],
            "track_id": "",
            "message": ""
        }
