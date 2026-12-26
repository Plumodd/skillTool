#!/usr/bin/env python3
"""capcut-mate草稿组装脚本 - 视频/图片+字幕+音频轨道组装 (平台通用)

核心逻辑:
1. 轨道选择: 有video_url的分镜走视频轨道, 仅有image_url的走图片轨道
2. TTS音频可选, 两种挂法:
   - 逐段模式(--tts_segments, 推荐): 读上游配音步骤产出的 segments[],
     每段音频 start 取该段自带 start —— **与同镜头字幕段起点一致**;
   - 单段模式(--tts_audio_url, 兼容): 一条音频铺满 0→规划总时长
   无音频则跳过(仅字幕+BGM)
3. BGM音频可选: 有BGM URL则添加, 支持设置音量
4. 分辨率动态适配: 480p/720p(默认)/1080p, 画布尺寸自动匹配

音频时间线铁律: 任何音轨(含TTS/BGM)的段末端都不得越过规划总时长——越界会把画布拉长,
视频轨结束后露黑屏(2026-09-06 教训)。逐段模式对越界段做显式截断并告警。

改造约定(用户拍板): 全量两步 infos 法——所有素材数据必须先调 *_infos 转换,
再 add_* 添加到草稿; 文字走 caption_infos → add_captions(A路径);
主流程不调 save_draft(仅 create_single_shot 单镜头场景使用)。
所有 REST 调用统一走 capcut_plugins 插件模块(base url 读 CAPCUT_BASE_URL)。

时间线说明: 分镜时长来自 storyboard.shots[].duration(秒), 按顺序累加构造
timelines=[{start,end}](微秒)——这是"规划时长", 与 split_*_timeline 插件
(从素材URL解析实际时长)分工不同, 主流程以分镜规划时长为准。

输出 draft_id, 用户可在剪映中二次编辑
"""

import argparse
import json
import sys
import os
import time

# 保证能 import 同目录下的 capcut_plugins 包
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _deps import (  # noqa: E402
    require,
    JsonArgumentParser,
    env_int as _env_int,
    env_float as _env_float,
)

# 画布 / 标题 / 字幕样式表 2026-10-02 起抽到**中立模块** `style_tables.py`
# （纯数据，与「怎么调服务端」无关；本地直写脚本也引同一份，免得两张表漂移）。
# 这里 import 进来是为了**保持对外的名字不变** ——
# 历史调用方 `from assemble_draft import RESOLUTION_MAP` 依旧可用（向后兼容）。
from style_tables import (  # noqa: E402
    ASPECT_RATIO_SUBTITLE_STYLES,
    ASPECT_RATIO_TITLE_STYLES,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_RESOLUTION,
    RESOLUTION_MAP,
    normalize_position,
    position_to_transform_y,
)


def _dominant_position(items, track):
    """服务端 add_captions 一次调用只吃**一个** transform_y ⇒ 整片只能一档位置。

    取这些条目里出现次数最多的档位（都没写就用该轨默认值）；若出现多档，
    第二个返回值为 True，调用方据此告警「要逐段不同位置请走本地直写路」。

    历史：本函数替代了原先写死的 `style["transform_y"]`（表里已移除该列）。
    """
    counts = {}
    for it in items:
        raw = _as_dict(it).get("position")
        if raw:
            v = normalize_position(raw, track)
            counts[v] = counts.get(v, 0) + 1
    if not counts:
        return None, False
    best = max(counts, key=lambda k: counts[k])
    return best, len(counts) > 1

# 插件与第三方依赖的**校验推迟到 main()**，导入失败时先把名字占位为 None：
# 这样在缺 requests / mutagen 的环境里，`--help` 仍能正常打印并以 0 退出
# （沙箱/评测会先跑 --help，缺依赖时让 --help 也失败会被判为「运行不正常」）。
# 真正的失败原因在 main() 里由 require() 给出可操作指引并 exit 3。
try:
    from capcut_plugins import (  # noqa: E402
        create_draft_handler,
        video_infos_handler,
        imgs_infos_handler,
        audio_infos_handler,
        caption_infos_handler,
        add_videos_handler,
        add_images_handler,
        add_audios_handler,
        add_captions_handler,
    )

    _PLUGIN_IMPORT_ERROR = None
except ImportError as _exc:  # 运行时缺 requests / mutagen，或包内文件缺失
    _PLUGIN_IMPORT_ERROR = _exc
    create_draft_handler = video_infos_handler = imgs_infos_handler = None
    audio_infos_handler = caption_infos_handler = add_videos_handler = None
    add_images_handler = add_audios_handler = add_captions_handler = None

# capcut-mate 服务地址(capcut_plugins 内部同样读该环境变量)：
# - 本机桌面客户端（CapCut Mate v2.1.100，能直接读取本地素材文件转 infos）运行时，
#   设 CAPCUT_BASE_URL=http://localhost:<PORT>/openapi/capcut-mate/v1
# - 云端/无客户端环境用默认值（仅收公网 URL 素材，读不了本机文件）
CAPCUT_BASE_URL = os.environ.get("CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1").rstrip("/")
MAX_RETRIES = _env_int("MAX_RETRIES", 2)

# 分辨率配置 / 标题字幕样式表：**已抽到 style_tables.py**（见文件头 import）。
# 那边是中立的单表，本脚本与 write_draft.py 引同一份；要改表改那边，别在这里再抄一份。

US_PER_SEC = 1000000

# ========== 字幕 / 标题样式配置 (可通过环境变量覆盖) ==========
# ⚠️ 字号与 Y 轴**不可**用环境变量覆盖 —— 它们按画布比例硬编码在下方
#    ASPECT_RATIO_*_STYLES 两张表里（见 references/technical-rules.md §6）。
#    历史上曾有 SUBTITLE_FONT_SIZE / SUBTITLE_TRANSFORM_Y 两个环境变量，但定义了
#    从未被引用（被上面两张表旁路），2026-09-26 删除以免误导。
SUBTITLE_COLOR = os.environ.get("SUBTITLE_COLOR", "#ffffff")
SUBTITLE_ALIGNMENT = _env_int("SUBTITLE_ALIGNMENT", 1)  # 1=居中

TITLE_COLOR = os.environ.get("TITLE_COLOR", "#ffffff")
TITLE_ALIGNMENT = _env_int("TITLE_ALIGNMENT", 1)  # 1=居中

# ========== 字体配置 (可通过环境变量覆盖) ==========
# 默认「思源黑体 / Source Han Sans CN」: Adobe 开源字体(SIL OFL), 免费可商用, 规避字体版权风险。
# ⚠️ 取值必须用组装服务字体库中的**精确名**(如 SourceHanSansCN-Regular)。
#    中文名不在库内, 传「思源黑体」会被服务端**静默忽略**并回退默认字体(2026-09-26 实测)。
#    可选: SourceHanSansCN-Regular / -Normal / -Medium / -Light / -Bold
DEFAULT_FONT = os.environ.get("CAPCUT_FONT", "SourceHanSansCN-Regular")

# 标题 / 字幕的按比例样式表：见 style_tables.py（本文件顶部已 import）。
# ⚠️ 字号与 Y 轴**不可**用环境变量覆盖 —— 它们按画布比例硬编码在那两张表里。
#    历史上曾有 SUBTITLE_FONT_SIZE / SUBTITLE_TRANSFORM_Y 两个环境变量，但定义了
#    从未被引用（被那两张表旁路），2026-09-26 删除以免误导。

# ========== 音量配置 (可通过环境变量覆盖, 命令行参数优先级更高) ==========
DEFAULT_BGM_VOLUME = _env_float("BGM_VOLUME", 0.3)
DEFAULT_TTS_VOLUME = _env_float("TTS_VOLUME", 1.0)


# ========== 输入规整与体检 ==========
# 目的：把「承诺容忍却崩溃」和「静默产出坏草稿」两类问题堵在建草稿之前。
# 上游（智能体 / 手写 JSON）很容易写出 title: null、duration: 0、shot_id 是字符串
# 这类"看着像能跑"的输入；组装前必须先体检并规整，否则要么 traceback，要么悄悄
# 产出一份没有画面/时间轴错位的草稿，而调用方只看到 status=success。


def _as_dict(value):
    """把应为对象的字段规整为 dict：非 dict（None / str / list / int）统一返回 {}"""
    return value if isinstance(value, dict) else {}


def _as_text(value):
    """把文本字段规整为 str；None → 空串，其它类型转字符串"""
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def _as_float(value, default=0.0):
    """把数值字段规整为 float；无法转换时回退默认值"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _match_material(material_shots, shot_id):
    """按 shot_id 匹配素材条目，两侧统一转字符串比较。

    storyboard 里写 `1`、materials 里写 `"1"` 是常见形态，用 `==` 直接比会恒为 False
    （int vs str），素材被静默丢弃、轨道为空却仍报成功。字符串归一化后两种写法都能配上。
    """
    target = str(shot_id)
    for material in material_shots:
        if isinstance(material, dict) and str(material.get("shot_id")) == target:
            return material
    return None


def _resolve_tts_enabled(cli_value, storyboard):
    """TTS 开关：命令行 > storyboard.tts_enabled > true（缺省开启）"""
    text = (cli_value or "").strip().lower()
    if text:
        return text in ("true", "1", "yes")
    flag = storyboard.get("tts_enabled", True)
    if isinstance(flag, bool):
        return flag
    return str(flag).strip().lower() in ("true", "1", "yes")


def validate_storyboard(storyboard):
    """组装前体检：不合法直接抛错，绝不产出"看起来成功、实际是坏草稿"的成品。

    拦截：0 镜 / 分镜非对象 / 缺 shot_id / shot_id 重复 / duration 非数字或 ≤ 0。
    返回 (shots, total_duration)；total_duration 为各镜时长之和（整数则不保留小数）。
    """
    if not isinstance(storyboard, dict):
        raise RuntimeError(f"storyboard 顶层不是对象（实际为 {type(storyboard).__name__}）")

    shots = storyboard.get("shots")
    if not isinstance(shots, list) or not shots:
        raise RuntimeError(
            "storyboard.shots 为空：没有分镜就没有任何素材轨，草稿只会得到一块全黑画布。"
            "请先补齐分镜再组装（分镜数来源见 references/interface-contract.md §5.3）。"
        )

    seen = []
    for i, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise RuntimeError(
                f"storyboard.shots[{i}] 不是对象（实际为 {type(shot).__name__}），无法解析"
            )
        sid = shot.get("shot_id")
        if sid is None or (isinstance(sid, str) and not sid.strip()):
            raise RuntimeError(
                f"storyboard.shots[{i}] 缺少 shot_id：素材、字幕、配音三轨都靠它对齐，不能缺"
            )
        seen.append(str(sid))
        duration = shot.get("duration", 5)
        try:
            duration = float(duration)
        except (TypeError, ValueError):
            raise RuntimeError(f"storyboard.shots[{i}].duration={duration!r} 不是数字")
        if duration <= 0:
            raise RuntimeError(
                f"storyboard.shots[{i}].duration={duration} 秒非法：必须 > 0"
                "（0 或负数会把时间轴算坏、连带字幕与音轨全部错位）"
            )

    duplicated = sorted({s for s in seen if seen.count(s) > 1})
    if duplicated:
        raise RuntimeError(
            f"storyboard.shots[].shot_id 有重复值：{', '.join(duplicated)}"
            "（必须唯一，否则素材会被挂到错误的镜头）"
        )

    total = sum(float(s.get("duration", 5)) for s in shots)
    total = int(total) if abs(total - round(total)) < 1e-9 else round(total, 3)
    return shots, total


def _normalize_storyboard(storyboard):
    """把 storyboard 规整成下游可安全消费的形态（返回新 dict，不改原对象）。

    - `title` / `shots[].subtitle` 一律转对象（非对象 → `{}`），`text` 一律转字符串
    - `shots[].duration` 一律转浮点（缺失 → 5.0）
    取值合法性由 validate_storyboard() 负责，这里只做类型收敛，不改变数值。
    """
    normalized = dict(storyboard)
    title = _as_dict(normalized.get("title"))
    normalized["title"] = {
        "start": _as_float(title.get("start", 0), 0.0),
        "end": _as_float(title.get("end", 3), 3.0),
        "text": _as_text(title.get("text")),
    }
    new_shots = []
    for shot in normalized.get("shots", []):
        item = dict(shot)
        item["duration"] = _as_float(item.get("duration", 5), 5.0)
        subtitle = _as_dict(item.get("subtitle"))
        item["subtitle"] = {
            "start": _as_float(subtitle.get("start", 0), 0.0),
            "end": _as_float(subtitle.get("end", 0), 0.0),
            "text": _as_text(subtitle.get("text")),
        }
        new_shots.append(item)
    normalized["shots"] = new_shots
    return normalized


def _run_plugin(handler, inputs, name):
    """调用插件 handler，带重试；返回 error 时抛异常"""
    last_err = None
    for attempt in range(MAX_RETRIES):
        result = handler(inputs)
        if isinstance(result, dict) and result.get("error"):
            last_err = result["error"]
            if attempt < MAX_RETRIES - 1:
                time.sleep(1)
                continue
            raise Exception(f"{name} failed after {MAX_RETRIES} retries: {last_err}")
        return result
    raise Exception(f"{name} failed: {last_err}")


def create_draft(canvas_w, canvas_h):
    """创建草稿: 走 create_draft 插件, 拿纯 draft_id 后拼 get_draft 链接"""
    result = _run_plugin(
        create_draft_handler,
        {"width": canvas_w, "height": canvas_h},
        "create_draft",
    )
    draft_id = result.get("draft_id", "")
    if not draft_id:
        raise Exception(f"create_draft failed: no draft_id in result {result}")
    draft_url = f"{CAPCUT_BASE_URL}/get_draft?draft_id={draft_id}"
    return draft_url, draft_id


def add_videos(draft_url, material_shots, storyboard):
    """添加视频轨道 - 两步法: video_infos 转 infos -> add_videos"""
    shots = storyboard.get("shots", [])
    video_urls = []
    timelines = []
    current_time = 0

    for shot in shots:
        shot_id = shot.get("shot_id")
        duration = shot.get("duration", 5)

        material = _match_material(material_shots, shot_id)
        video_url = material.get("video_url") if material else None

        if video_url:
            start_us = current_time * US_PER_SEC
            end_us = (current_time + duration) * US_PER_SEC
            video_urls.append(video_url)
            timelines.append({"start": start_us, "end": end_us})

        current_time += duration

    if not video_urls:
        print("[WARN] No video URLs found", file=sys.stderr)
        return None

    # Step A: 转 infos
    infos_result = _run_plugin(
        video_infos_handler,
        {"video_urls": video_urls, "timelines": timelines},
        "video_infos",
    )
    infos = infos_result.get("infos")

    # Step B: 加进草稿
    return _run_plugin(
        add_videos_handler,
        {"draft_url": draft_url, "video_infos": infos},
        "add_videos",
    )


def add_images(draft_url, material_shots, storyboard, canvas_w, canvas_h):
    """添加图片轨道 - 两步法: imgs_infos 转 infos -> add_images"""
    shots = storyboard.get("shots", [])
    image_urls = []
    timelines = []
    current_time = 0

    for shot in shots:
        shot_id = shot.get("shot_id")
        duration = shot.get("duration", 5)

        material = _match_material(material_shots, shot_id)
        video_url = material.get("video_url") if material else None
        image_url = material.get("image_url") if material else None

        # 只有当没有视频URL但有图片URL时, 才添加到图片轨道
        if image_url and not video_url:
            start_us = current_time * US_PER_SEC
            end_us = (current_time + duration) * US_PER_SEC
            image_urls.append(image_url)
            timelines.append({"start": start_us, "end": end_us})

        current_time += duration

    if not image_urls:
        print("[WARN] No image-only shots found", file=sys.stderr)
        return None

    # Step A: 转 infos(imgs_infos 入参字段名是 imgs; width/height 为画布尺寸)
    infos_result = _run_plugin(
        imgs_infos_handler,
        {"imgs": image_urls, "timelines": timelines, "width": canvas_w, "height": canvas_h},
        "imgs_infos",
    )
    infos = infos_result.get("infos")

    # Step B: 加进草稿
    return _run_plugin(
        add_images_handler,
        {"draft_url": draft_url, "image_infos": infos},
        "add_images",
    )


def add_title(draft_url, storyboard, total_duration_sec=0.0):
    """添加标题 - 两步法: caption_infos 转 infos -> add_captions(标题样式)

    文字段末端同样不得越过规划总时长（越界会拉长画布 → 视频轨结束后露黑屏），
    超出时截断并告警。
    """
    title = _as_dict(storyboard.get("title"))
    text = _as_text(title.get("text"))
    if not text:
        return None

    aspect_ratio = storyboard.get("aspect_ratio", DEFAULT_ASPECT_RATIO)
    style = ASPECT_RATIO_TITLE_STYLES.get(aspect_ratio, ASPECT_RATIO_TITLE_STYLES[DEFAULT_ASPECT_RATIO])

    start_sec = _as_float(title.get("start", 0), 0.0)
    end_sec = _as_float(title.get("end", 3), 3.0)
    if total_duration_sec and end_sec > total_duration_sec:
        print(f"[WARN] 标题末端 {end_sec}s 越过规划总时长 {total_duration_sec}s，已截断"
              "（文字段越界会拉长画布导致黑屏）", file=sys.stderr)
        end_sec = float(total_duration_sec)

    start_us = int(start_sec * US_PER_SEC)
    end_us = int(end_sec * US_PER_SEC)
    if end_us <= start_us:
        print(f"[WARN] 标题时间窗非法（start={start_sec}s, end={end_sec}s），已跳过标题轨",
              file=sys.stderr)
        return None

    # Step A: 文字转 infos(A路径: caption_infos)
    infos_result = _run_plugin(
        caption_infos_handler,
        {"texts": [text], "timelines": [{"start": start_us, "end": end_us}]},
        "caption_infos(title)",
    )
    infos = infos_result.get("infos")

    # Step B: 加进草稿(样式参数走 add_captions)
    # 注意: add_captions 插件入参字段名是 text_infos(插件内部再序列化为 payload 的 captions)
    return _run_plugin(
        add_captions_handler,
        {
            "draft_url": draft_url,
            "text_infos": infos,
            "text_color": TITLE_COLOR,
            "alignment": TITLE_ALIGNMENT,
            "alpha": 1.0,
            "font": DEFAULT_FONT,
            "font_size": style["font_size"],
            # 位置档位 → transform_y（表里已不再存 Y 轴，改由 style_tables 换算）
            # ⚠️ 带 aspect_ratio：同一档位在横屏/竖屏的落点不同
            "transform_y": position_to_transform_y(title.get("position"), "title", aspect_ratio),
        },
        "add_captions(title)",
    )


def add_captions(draft_url, storyboard):
    """添加解说字幕 - 两步法: caption_infos 转 infos -> add_captions(字幕样式)"""
    shots = storyboard.get("shots", [])
    texts = []
    timelines = []

    aspect_ratio = storyboard.get("aspect_ratio", DEFAULT_ASPECT_RATIO)
    style = ASPECT_RATIO_SUBTITLE_STYLES.get(aspect_ratio, ASPECT_RATIO_SUBTITLE_STYLES[DEFAULT_ASPECT_RATIO])

    current_time = 0
    for shot in shots:
        duration = shot.get("duration", 5)
        subtitle = _as_dict(shot.get("subtitle"))
        text = _as_text(subtitle.get("text"))

        if text:
            start_us = current_time * US_PER_SEC
            end_us = (current_time + duration) * US_PER_SEC
            texts.append(text)
            timelines.append({"start": start_us, "end": end_us})

        current_time += duration

    if not texts:
        return None

    # Step A: 文字转 infos(A路径: caption_infos)
    infos_result = _run_plugin(
        caption_infos_handler,
        {"texts": texts, "timelines": timelines},
        "caption_infos",
    )
    infos = infos_result.get("infos")

    # 位置：服务端 add_captions 一次只吃一个 transform_y ⇒ 整片取「多数档位」
    sub_pos, mixed = _dominant_position([_as_dict(s.get("subtitle")) for s in shots], "subtitle")
    if mixed:
        print("[WARN] 字幕 position 出现多档，服务端路整片只支持一档，已取多数档；"
              "要逐段不同位置请改用本地直写（scripts/write_draft.py）", file=sys.stderr)

    # Step B: 加进草稿(样式参数走 add_captions)
    return _run_plugin(
        add_captions_handler,
        {
            "draft_url": draft_url,
            "text_infos": infos,
            "text_color": SUBTITLE_COLOR,
            "alignment": SUBTITLE_ALIGNMENT,
            "alpha": 1.0,
            "font": DEFAULT_FONT,
            "font_size": style["font_size"],
            "transform_y": position_to_transform_y(sub_pos, "subtitle", aspect_ratio),
        },
        "add_captions",
    )


def add_audio_track(draft_url, audio_url, volume, total_duration_sec):
    """添加音频轨道 - 两步法: audio_infos 转 infos -> add_audios"""
    if not audio_url:
        return None

    end_us = int(total_duration_sec * US_PER_SEC)

    # Step A: 转 infos(audio_infos 入参字段名是 mp3_urls; volume 在转换时传入)
    infos_result = _run_plugin(
        audio_infos_handler,
        {"mp3_urls": [audio_url], "timelines": [{"start": 0, "end": end_us}], "volume": volume},
        "audio_infos",
    )
    infos = infos_result.get("infos")

    # Step B: 加进草稿
    return _run_plugin(
        add_audios_handler,
        {"draft_url": draft_url, "audio_infos": infos},
        "add_audios",
    )


def add_audio_tracks_multi(draft_url, segments, volume, total_duration_sec):
    """逐段挂载TTS音频 - 每段音频铺在自己的时间窗上(起点=同镜头字幕起点)

    segments 元素: {audio_url, start, end}（秒）。
    段末端越过规划总时长时截断并告警——音频段越界会拉长画布导致黑屏。
    """
    mp3_urls = []
    timelines = []
    for i, seg in enumerate(segments):
        audio_url = seg.get("audio_url") or seg.get("url")
        if not audio_url:
            continue
        start = float(seg.get("start", 0))
        end = float(seg.get("end", 0))
        if end <= start:
            print(f"[WARN] TTS段[{i}]时间窗非法(start={start}, end={end})，已跳过", file=sys.stderr)
            continue
        if end > total_duration_sec:
            print(f"[WARN] TTS段[{i}]末端 {end:.3f}s 越过规划总时长 {total_duration_sec}s，"
                  f"已截断到总时长（音频段越界会拉长画布导致黑屏）", file=sys.stderr)
            end = total_duration_sec
        if end <= start:
            continue
        mp3_urls.append(audio_url)
        timelines.append({"start": int(round(start * US_PER_SEC)), "end": int(round(end * US_PER_SEC))})

    if not mp3_urls:
        print("[WARN] TTS逐段模式未得到可用的音频段", file=sys.stderr)
        return None

    print(f"[INFO] TTS segments: {len(mp3_urls)} 段，起点 {[t['start'] // US_PER_SEC for t in timelines]}s",
          file=sys.stderr)

    # Step A: 转 infos(mp3_urls 与 timelines 一一对应)
    infos_result = _run_plugin(
        audio_infos_handler,
        {"mp3_urls": mp3_urls, "timelines": timelines, "volume": volume},
        "audio_infos(segments)",
    )
    infos = infos_result.get("infos")

    # Step B: 加进草稿
    return _run_plugin(
        add_audios_handler,
        {"draft_url": draft_url, "audio_infos": infos},
        "add_audios(segments)",
    )


def main():
    parser = JsonArgumentParser(description="capcut-mate草稿组装脚本")
    parser.add_argument("--materials", required=True, help="素材JSON文件路径")
    parser.add_argument("--storyboard", required=True, help="分镜JSON文件路径")
    parser.add_argument("--tts_audio_url", default="", help="TTS音频URL(单段模式: 一条音频铺满整条时间线)")
    parser.add_argument("--tts_segments", default="",
                        help="TTS逐段JSON路径(上游配音步骤产出, 含 segments[].audio_url/start/end)；"
                             "传了它就优先走逐段挂载，每段起点=同镜头字幕起点")
    parser.add_argument("--tts_enabled", default="",
                        help="是否启用TTS: true/false；留空则读 storyboard.tts_enabled（缺省 true）")
    parser.add_argument("--bgm_url", default="", help="BGM音频URL")
    parser.add_argument("--bgm_volume", type=float, default=DEFAULT_BGM_VOLUME, help="BGM音量(0-2.0)")
    parser.add_argument("--tts_volume", type=float, default=DEFAULT_TTS_VOLUME, help="TTS音量(0-2.0)")
    parser.add_argument("--resolution", default="", choices=["", "480p", "720p", "1080p"],
                        help="画布分辨率: 720p(默认), 480p(省积分), 1080p(高画质)")
    parser.add_argument("--output", required=True, help="输出JSON文件路径")
    args = parser.parse_args()

    # 参数合法后才校验运行环境：--help / 参数错误无需依赖齐全
    require("requests", "mutagen")
    if _PLUGIN_IMPORT_ERROR is not None:
        raise RuntimeError(
            "capcut_plugins 导入失败：%s（该包依赖 requests，时长实测依赖 mutagen）"
            % _PLUGIN_IMPORT_ERROR
        )

    with open(args.materials, "r", encoding="utf-8") as f:
        materials = json.load(f)

    with open(args.storyboard, "r", encoding="utf-8") as f:
        storyboard = json.load(f)

    # ── 先体检：不合法直接报错，绝不"跑完了再给一份坏草稿" ────────────────
    shots, total_duration = validate_storyboard(storyboard)

    # 字段校验：检测未知字段并输出警告
    VALID_STORYBOARD_FIELDS = {"theme_type", "aspect_ratio", "title", "tts_enabled", "generation_mode", "resolution", "video_model", "image_model", "shots", "tts_speaker"}
    # 与 SKILL.md 中 shots 字段定义保持一致 (shot_id, duration, visual_desc, video_prompt, narration, subtitle, custom_image)
    VALID_SHOT_FIELDS = {"shot_id", "duration", "visual_desc", "video_prompt", "narration", "subtitle", "custom_image"}
    VALID_TITLE_FIELDS = {"start", "end", "text"}
    VALID_SUBTITLE_FIELDS = {"start", "end", "text"}

    unknown_storyboard_fields = set(storyboard.keys()) - VALID_STORYBOARD_FIELDS
    if unknown_storyboard_fields:
        print(f"[WARN] 分镜JSON包含未知字段，将被忽略: {unknown_storyboard_fields}", file=sys.stderr)

    # storyboard 顶层 title 校验
    title = storyboard.get("title", {})
    if isinstance(title, dict):
        unknown_title_fields = set(title.keys()) - VALID_TITLE_FIELDS
        if unknown_title_fields:
            print(f"[WARN] storyboard.title包含未知字段，将被忽略: {unknown_title_fields}", file=sys.stderr)
    elif title is not None:
        print(f"[WARN] storyboard.title格式错误，应为对象{{start,end,text}}，实际为: "
              f"{type(title).__name__}；已按「无标题」处理", file=sys.stderr)

    for i, shot in enumerate(shots):
        unknown_shot_fields = set(shot.keys()) - VALID_SHOT_FIELDS
        if unknown_shot_fields:
            print(f"[WARN] 分镜[{i}]包含未知字段，将被忽略: {unknown_shot_fields}", file=sys.stderr)

        subtitle = shot.get("subtitle", {})
        if isinstance(subtitle, dict):
            unknown_subtitle_fields = set(subtitle.keys()) - VALID_SUBTITLE_FIELDS
            if unknown_subtitle_fields:
                print(f"[WARN] 分镜[{i}].subtitle包含未知字段，将被忽略: {unknown_subtitle_fields}", file=sys.stderr)
        elif subtitle is not None:
            print(f"[WARN] 分镜[{i}].subtitle格式错误，应为对象{{start,end,text}}，实际为: "
                  f"{type(subtitle).__name__}；该镜按「无字幕」处理", file=sys.stderr)

    # 消费前统一规整类型（title/subtitle 成对象、文本成字符串、duration 成浮点）
    storyboard = _normalize_storyboard(storyboard)
    shots = storyboard["shots"]

    # 分辨率优先级: 命令行 > storyboard > materials > 默认720p
    # （与画布比例同一口径：storyboard 是规格来源，优先级高于 materials 的产出回声；
    #   此前两者顺序相反，同名参数在两侧取到不同值时会静默走偏）
    resolution = (args.resolution or storyboard.get("resolution", "")
                  or materials.get("resolution", "") or DEFAULT_RESOLUTION)
    if resolution not in RESOLUTION_MAP:
        print(f"[WARN] Invalid resolution '{resolution}', falling back to {DEFAULT_RESOLUTION}", file=sys.stderr)
        resolution = DEFAULT_RESOLUTION

    # 画布比例: storyboard.aspect_ratio > materials.ratio > 默认9:16
    ratio = storyboard.get("aspect_ratio", "") or materials.get("ratio", "9:16")
    if ratio not in RESOLUTION_MAP[resolution]:
        print(f"[WARN] Unsupported ratio '{ratio}', falling back to 9:16", file=sys.stderr)
        ratio = "9:16"

    canvas_w, canvas_h = RESOLUTION_MAP[resolution][ratio]

    tts_enabled = _resolve_tts_enabled(args.tts_enabled, storyboard)
    material_shots = materials.get("shots", [])
    if not isinstance(material_shots, list):
        raise RuntimeError(f"materials.json 的 shots 不是数组（实际为 {type(material_shots).__name__}）")
    material_shots = [m for m in material_shots if isinstance(m, dict)]

    video_count = sum(1 for m in material_shots if m.get("video_url"))
    image_count = sum(1 for m in material_shots if m.get("image_url") and not m.get("video_url"))
    fallback_count = sum(1 for m in material_shots if m.get("fallback"))

    # ── 两条硬拦截：宁可报错，也不要静默交付一份"看不到画面"的草稿 ────────
    if video_count + image_count == 0:
        raise RuntimeError(
            "materials.json 里没有任何可用素材（所有分镜的 video_url / image_url 均为空）："
            "照此组装只会得到一块全黑画布，草稿虽能创建但不可用。"
            "请先排查步骤 2 的素材生成结果（最常见原因：外部引擎 Key 失效导致分镜全部 fallback）。"
        )
    if resolution == "480p":
        native_used = (
            any(m.get("video_engine") == "native" for m in material_shots if m.get("video_url"))
            or any(m.get("image_engine") == "native" for m in material_shots if m.get("image_url"))
        )
        if native_used:
            raise RuntimeError(
                "480p 与原生素材不兼容：原生视频最低 720P，强行组装会得到 480p 画布配更高分辨率的素材。"
                "请改用 --resolution 720p（或 1080p），或换用与画布匹配的素材。"
            )

    print(f"[INFO] Resolution: {resolution} ({canvas_w}x{canvas_h})", file=sys.stderr)
    print(f"[INFO] Videos: {video_count}, Images: {image_count}, Fallback: {fallback_count}, Duration: {total_duration}s", file=sys.stderr)

    # Step 1: 创建草稿
    print(f"[INFO] Creating draft ({canvas_w}x{canvas_h})...", file=sys.stderr)
    draft_url, draft_id = create_draft(canvas_w, canvas_h)
    print(f"[INFO] Draft created: {draft_id}", file=sys.stderr)

    # Step 2: 添加视频轨道 (有视频素材时)
    if video_count > 0:
        print(f"[INFO] Adding video track ({video_count} videos)...", file=sys.stderr)
        add_videos(draft_url, material_shots, storyboard)

    # Step 3: 添加图片轨道 (仅有图片的分镜)
    if image_count > 0:
        print(f"[INFO] Adding image track ({image_count} images)...", file=sys.stderr)
        add_images(draft_url, material_shots, storyboard, canvas_w, canvas_h)

    # Step 4: 添加标题 (使用者给了才加；没给不生成标题轨)
    if _as_text(_as_dict(storyboard.get("title")).get("text")):
        print(f"[INFO] Adding title...", file=sys.stderr)
        add_title(draft_url, storyboard, total_duration)

    # Step 5: 添加字幕
    print(f"[INFO] Adding captions...", file=sys.stderr)
    add_captions(draft_url, storyboard)

    # Step 6: 添加BGM
    if args.bgm_url:
        print(f"[INFO] Adding BGM track (volume={args.bgm_volume})...", file=sys.stderr)
        add_audio_track(draft_url, args.bgm_url, args.bgm_volume, total_duration)

    # Step 7: 添加TTS (可选)
    tts_segments = []
    if tts_enabled and args.tts_segments:
        try:
            with open(args.tts_segments, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception as e:
            raise Exception(f"读取 --tts_segments 失败: {e}")
        tts_segments = payload if isinstance(payload, list) else payload.get("segments", [])
        for w in (payload if isinstance(payload, dict) else {}).get("warnings", []):
            print(f"[WARN] {w}", file=sys.stderr)
        print(f"[INFO] Adding TTS track (逐段模式, {len(tts_segments)} 段, volume={args.tts_volume})...",
              file=sys.stderr)
        added = add_audio_tracks_multi(draft_url, tts_segments, args.tts_volume, total_duration)
        tts_segment_count = len([s for s in tts_segments if s.get("audio_url") or s.get("url")]) if added else 0
    elif tts_enabled and args.tts_audio_url:
        print(f"[INFO] Adding TTS track (单段模式, volume={args.tts_volume})...", file=sys.stderr)
        add_audio_track(draft_url, args.tts_audio_url, args.tts_volume, total_duration)
        tts_segment_count = 1
    else:
        tts_segment_count = 0
        if tts_enabled:
            print(f"[INFO] TTS enabled but no audio provided, skipping TTS track", file=sys.stderr)

    # (主流程不再调 save_draft —— 用户拍板: save_draft 仅 create_single_shot 单镜头场景使用)

    if not tts_enabled:
        tts_mode = "none"
    else:
        tts_mode = "segments" if args.tts_segments else ("single" if args.tts_audio_url else "none")

    result = {
        "draft_id": draft_id,
        "draft_url": draft_url,
        "total_duration_seconds": total_duration,
        "shot_count": len(shots),
        "video_count": video_count,
        "image_count": image_count,
        "fallback_count": fallback_count,
        "resolution": resolution,
        "ratio": ratio,
        "tts_enabled": tts_enabled,
        "tts_mode": tts_mode,
        "tts_segment_count": tts_segment_count,
        "theme_type": storyboard.get("theme_type", "unknown"),
        # 引擎字段取自 materials.json（由上游素材准备步骤写入）。
        # 历史问题：这里曾输出 materials["engine"] —— 该键根本不存在，于是恒为 "unknown"，
        # 而 SKILL.md 步骤 5 汇报「当前引擎」正是取这两个键（契约见 interface-contract.md §9）。
        "image_engine": materials.get("image_engine", "unknown"),
        "video_engine": materials.get("video_engine", "unknown"),
        "image_model": materials.get("image_model", ""),
        "video_model": materials.get("video_model", ""),
    }

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(json.dumps({"status": "success", "draft_id": draft_id, "output_file": args.output}))


def cli():
    """命令行入口：统一退出码与错误输出契约。

    - 成功：stdout 打印 {"status":"success",...}，退出码 0
    - 失败：stdout 打印 {"status":"error","error":"..."}，stderr 打印可读原因，退出码 1

    失败时必须给结构化输出：调用方（智能体 / 评测方 / 流水线）靠这一行判断成败，
    不能让它们去解析 Python traceback。
    """
    try:
        main()
    except SystemExit:
        raise
    except KeyboardInterrupt:
        print(json.dumps({"status": "error", "error": "用户中断"}, ensure_ascii=False))
        print("[ERROR] 已中断", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        print(f"[ERROR] 草稿组装失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(cli())
