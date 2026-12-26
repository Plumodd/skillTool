# -*- coding: utf-8 -*-
"""特效 infos 构造插件 (effect_infos) —— 特效两件套之 1/2

纯本地构造器(不出网): 收 effects(特效名列表) + timelines(与 effects 等长的 [{start,end}] 微秒)，
逐条校验后拼成 [{effect_title, start, end}] JSON 串返回 effect_infos，
供配套的 add_effects 插件(2/2)使用。

校验规则: effects 与 timelines 长度必须一致；每条 timeline 必须含整数 start/end 且 end > start。
"""
import json


def handler(inputs):
    param_obj = getattr(inputs, 'input', inputs)

    if isinstance(param_obj, dict):
        effects = param_obj.get('effects', [])
        timelines = param_obj.get('timelines', [])
    else:
        effects = getattr(param_obj, 'effects', [])
        timelines = getattr(param_obj, 'timelines', [])

    if not effects:
        return {"error": "effects 不能为空", "effect_infos": ""}
    if not timelines:
        return {"error": "timelines 不能为空", "effect_infos": ""}
    if len(effects) != len(timelines):
        return {"error": f"effects 长度 ({len(effects)}) 与 timelines 长度 ({len(timelines)}) 不一致", "effect_infos": ""}

    result = []
    for idx, effect_title in enumerate(effects):
        timeline = timelines[idx]
        # 处理 CustomNamespace 或 dict
        if hasattr(timeline, '__dict__'):
            timeline = vars(timeline)
        elif isinstance(timeline, dict):
            pass
        else:
            return {"error": f"第 {idx+1} 个 timelines 元素不是对象", "effect_infos": ""}

        start = timeline.get('start')
        end = timeline.get('end')
        if start is None or end is None:
            return {"error": f"第 {idx+1} 个 timelines 元素缺少 start 或 end", "effect_infos": ""}

        try:
            start = int(start)
            end = int(end)
        except (ValueError, TypeError):
            return {"error": f"第 {idx+1} 个 timelines 元素的 start/end 不是整数", "effect_infos": ""}

        if end <= start:
            return {"error": f"第 {idx+1} 个 timelines 元素的 end 必须大于 start", "effect_infos": ""}

        result.append({
            "effect_title": effect_title,
            "start": start,
            "end": end
        })

    effect_infos_json = json.dumps(result, ensure_ascii=False)
    return {"effect_infos": effect_infos_json, "error": None}
