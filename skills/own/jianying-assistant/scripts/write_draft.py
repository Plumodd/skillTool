# -*- coding: utf-8 -*-
"""本地直写剪映草稿 —— 把 `edit_plan.json`（AI 剪辑决策）落成一份剪映能打开、能渲染的草稿。

与 `assemble_draft.py` 的关系
-----------------------------
两者**并行、互不影响**，消费同一份 `edit_plan.json`：
  · `assemble_draft.py` → 走 capcut-mate 服务端，产出剪映 **5.9 结构**草稿（服务端仍在跑时可用）；
  · 本脚本 → **完全本地**，产出剪映 **11.x 结构**草稿（免上传、免服务端、蒙版等高级动作才生效）。
    P0 实测：服务端写的蒙版在剪映 11.5 不渲染（旧桶 `masks`），本脚本按 `common_mask` 写才生效。

为什么以 pyJianYingDraft 为骨架 + JSON 层校准
---------------------------------------------
手写整套字段结构，写错时无法区分「剪映不支持」还是「我写错了」（P0 曾因此误判）。
因此：用该库把结构立住（它的基础结构已被社区大量实测验证），再按 `draft_format.py` 的知识表
把**版本相关**的部分（蒙版桶名/启用标记/resource_id）校准到本机剪映代。

输入
----
  --plan         edit_plan.json（必需）
  --media-index  media_index.json（必需，source_id → 本地文件路径/类型）
可选：
  --draft-root   草稿根目录（缺省：CAPCUT_MATE_DRAFT_DIR → 自动探测剪映草稿目录）
  --name         草稿名（缺省取 plan.meta.title）
  --preset       画质档，缺省取 plan.meta.resolution（480p/720p/1080p）
  --tts-audio-dir  plan 里没写 audio_path 时，到该目录按 tts_seg_N.mp3 序号补
  --allow-replace 同名草稿已存在时覆盖
  --no-advanced  关闭高级动作（蒙版/关键帧/滤镜）——草稿路出问题时的一键降级开关
  --json         只输出一行 JSON（智能体调用时用）

退出码
------
  2 = 参数/输入文件问题    3 = 缺依赖    4 = 素材缺失或不可用    5 = 落盘后自检不通过

用法
----
  <python> write_draft.py --plan <run>/edit_plan.json --media-index <run>/media_index.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from _deps import JsonArgumentParser, env_float, env_int, require  # noqa: E402

import draft_format as DF  # noqa: E402  (同目录)

# pyJianYingDraft **延迟到解析完命令行之后**才导入（2026-10-02 改）。
# 原因：它是重型可选依赖（连带 numpy / pillow / pymediainfo，约 24MB），而 SKILL.md
# 明确承诺「所有脚本 --help 均可用且退出码 0，不要求依赖齐全」。原先在 import 期就
# `require` + `from pyJianYingDraft import ...`，缺包时连 `--help` 都以退出码 3 结束 ——
# 实测确认违背该契约。改为延迟绑定后：没有它也能看帮助、报参数错，真正要写草稿时才提示安装。
_PYJY_NAMES = (
    "AudioMaterial", "AudioSegment", "ClipSettings", "DraftFolder", "FilterType", "FontType",
    "IntroType", "KeyframeProperty", "MaskType", "OutroType", "TextBorder", "TextSegment",
    "TextStyle", "TrackSpec", "TrackType", "TransitionType", "VideoMaterial", "VideoSegment",
    "trange",
)


def _load_pyjY():
    """把 pyJianYingDraft 的符号绑定到本模块命名空间（缺包时 require 给指引并退出 3）。

    绑定后各函数按普通全局名引用（如 `MaskType.圆形`），因此必须在进入写草稿流程前
    调用一次。`main()` 与 `selftest_draft.main()` 都在解析完参数后立即调用。
    """
    require("pyJianYingDraft")
    from pyJianYingDraft import (  # noqa: F401
        AudioMaterial, AudioSegment, ClipSettings, DraftFolder, FilterType, FontType, IntroType,
        KeyframeProperty, MaskType, OutroType, TextBorder, TextSegment, TextStyle, TrackSpec,
        TrackType, TransitionType, VideoMaterial, VideoSegment, trange,
    )
    globals().update({n: v for n, v in locals().items() if n in _PYJY_NAMES})

EXIT_USAGE = 2
EXIT_DEPS = 3
EXIT_ASSET = 4
EXIT_SELFTEST = 5

GENERATOR = "write_draft.py"
FINGERPRINT_NAME = ".ai_draft_meta.json"     # 我们自己的指纹，剪映不认也不读，安全
LOCAL_MARKER = "__LOCAL__"                   # 免上传占位标记，语义同 capcut_plugins/download_draft.py

# ====================== 画布 / 样式（引 style_tables 的单表） ======================
# ⚠️ 刻意从 style_tables 引而不是本地再抄一份：历史上「分辨率双表不同步」踩过坑。
#     2026-10-02 起 style_tables.py 是这几张表的**唯一真身**；assemble_draft.py 只是
#     转发同一份，这里仍保留对它的兜底查找，仅为了兼容还没抽表的旧部署包。
#     两条路都 import 不到（例如极简部署包）才回退内置兜底表，并明确告警。
_FALLBACK_RESOLUTION_MAP = {
    "480p": {"9:16": (480, 854), "16:9": (854, 480), "1:1": (640, 640), "3:4": (648, 864), "4:3": (864, 648)},
    "720p": {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (1024, 1024), "3:4": (936, 1248), "4:3": (1248, 936)},
    "1080p": {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1440, 1440), "3:4": (1440, 1920), "4:3": (1920, 1440)},
}
# 2026-10-02：Y 轴已从这两张表移除（位置改由位置档位表达，按画面比例取落点）；
# 兜底表只留「基准字号」，位置档位另有 _FALLBACK_*POSITION_BANDS 兜底。
_FALLBACK_SUB_STYLES = {"9:16": {"font_size": 11}, "16:9": {"font_size": 7},
                        "3:4": {"font_size": 10}, "4:3": {"font_size": 8},
                        "1:1": {"font_size": 9}}
_FALLBACK_TITLE_STYLES = {"9:16": {"font_size": 16}, "16:9": {"font_size": 10},
                          "3:4": {"font_size": 16}, "4:3": {"font_size": 12},
                          "1:1": {"font_size": 14}}

# 位置档位兜底（与 style_tables.POSITION_BANDS 同值；只有 style_tables 取不到时才用）
_FALLBACK_POSITION_BANDS = {"top": 0.20, "center": 0.50, "bottom": 0.75}
# 各比例档位兜底（与 style_tables.ASPECT_POSITION_BANDS 同值 —— 两处必须一致）
_FALLBACK_ASPECT_POSITION_BANDS = {
    "9:16": {"top": 0.25, "center": 0.50, "bottom": 0.75},
    "16:9": {"top": 0.22, "center": 0.50, "bottom": 0.85},
    "4:3": {"top": 0.22, "center": 0.50, "bottom": 0.85},
    "1:1": {"top": 0.27, "center": 0.50, "bottom": 0.80},
    "3:4": {"top": 0.22, "center": 0.50, "bottom": 0.80},
    "4:5": {"top": 0.30, "center": 0.50, "bottom": 0.82},
}
_FALLBACK_DEFAULT_POSITION = {"subtitle": "bottom", "title": "top"}
_FALLBACK_SIZE_SCALES = {"S": 0.80, "M": 1.00, "L": 1.25}
_FALLBACK_TRANSFORM_Y_UNIT = 1333.33


def _load_style_tables(warnings):
    """取画布/样式表，优先级：`style_tables`（唯一真身）→ `assemble_draft`（旧位置，转发同一份）→ 内置兜底。

    返回 `(resolution_map, subtitle_styles, title_styles, default_resolution)`。
    """
    try:
        from style_tables import (  # type: ignore
            ASPECT_RATIO_SUBTITLE_STYLES as sub, ASPECT_RATIO_TITLE_STYLES as title,
            DEFAULT_RESOLUTION as dres, RESOLUTION_MAP as rmap,
        )
        return rmap, sub, title, dres
    except Exception as exc_first:  # noqa: BLE001 - 只影响取表，不影响写草稿
        pass
    try:
        # 兼容 2026-10-02 之前的部署包（那时表还在 assemble_draft 里）
        from assemble_draft import (  # type: ignore
            ASPECT_RATIO_SUBTITLE_STYLES as sub, ASPECT_RATIO_TITLE_STYLES as title,
            DEFAULT_RESOLUTION as dres, RESOLUTION_MAP as rmap,
        )
        return rmap, sub, title, dres
    except Exception as exc:  # noqa: BLE001
        warnings.append("未能从 style_tables / assemble_draft 取样式表（style_tables：%s；"
                        "assemble_draft：%s），改用内置兜底表 —— 若你已改过比例表，请让两处保持一致"
                        % (exc_first, exc))
        return _FALLBACK_RESOLUTION_MAP, _FALLBACK_SUB_STYLES, _FALLBACK_TITLE_STYLES, "720p"


_ALIAS_FALLBACK = {
    "上": "top", "顶部": "top", "上方": "top", "上部": "top", "upper": "top", "head": "top", "high": "top",
    "中": "center", "中间": "center", "居中": "center", "中部": "center", "middle": "center", "mid": "center",
    "下": "bottom", "底部": "bottom", "下方": "bottom", "下部": "bottom", "lower": "bottom", "foot": "bottom", "low": "bottom",
}
_SIZE_ALIAS_FALLBACK = {"小": "S", "中": "M", "大": "L", "small": "S", "medium": "M", "large": "L"}


def _fb_normalize_position(value, track="subtitle"):
    raw = str(value or "").strip().lower()
    if not raw:
        return _FALLBACK_DEFAULT_POSITION.get(track, "bottom")
    if raw in _FALLBACK_POSITION_BANDS:
        return raw
    return _ALIAS_FALLBACK.get(raw, _FALLBACK_DEFAULT_POSITION.get(track, "bottom"))


def _fb_size_scale(value):
    raw = str(value or "").strip()
    key = raw.upper() if raw.upper() in _FALLBACK_SIZE_SCALES else _SIZE_ALIAS_FALLBACK.get(raw.lower(), "M")
    return _FALLBACK_SIZE_SCALES[key]


def _fb_band_value(band, aspect_ratio=None):
    table = _FALLBACK_ASPECT_POSITION_BANDS.get(str(aspect_ratio or "").strip())
    if table and band in table:
        return table[band]
    return _FALLBACK_POSITION_BANDS[band]


def _fb_position_to_transform_y(position, track="subtitle", aspect_ratio=None):
    p = _fb_band_value(_fb_normalize_position(position, track), aspect_ratio)
    return (1.0 - 2.0 * p) * _FALLBACK_TRANSFORM_Y_UNIT


def _load_layout_api(warnings):
    """取「位置档位 → 坐标」的换算 API，优先级同 `_load_style_tables`。

    返回 `(normalize_position, position_to_transform_y, size_scale)`。
    ⚠️ 必须与 `style_tables` 同源：档位换算一旦两处不同，就会出现「AI 说放下、
    草稿放到中」这种**静默错位**，比直接报错难查得多。
    ⚠️ `position_to_transform_y(position, track, aspect_ratio)` 三参 —— 落点按画面比例
    取（`ASPECT_POSITION_BANDS`），调用时**务必把 ratio 传进去**，否则一律按竖屏口径。
    """
    try:
        from style_tables import (  # type: ignore
            normalize_position, position_to_transform_y, size_scale,
        )
        return normalize_position, position_to_transform_y, size_scale
    except Exception as exc:  # noqa: BLE001 - 只影响取档位，不影响写草稿
        warnings.append("未能从 style_tables 取位置档位表（%s），改用内置兜底 —— "
                        "若你改过 POSITION_BANDS，请让两处保持一致" % exc)
        return _fb_normalize_position, _fb_position_to_transform_y, _fb_size_scale


US_PER_SEC = DF.US_PER_SEC
# 服务端 transform_y 刻度（1333.33 该单位 = 半个画布高）→ pyJianYingDraft 的归一化位移。
# ⚠️ 必须与 `style_tables.TRANSFORM_Y_UNIT` 相同；位置一律经 position_to_transform_y()
#    算出服务端口径后再除本值，不要在别处另写换算。
Y_SCALE = 1333.33

# 转场/滤镜/动画的英文别名 → 剪映中文名（AI 写 plan 时常混用）
TRANSITION_ALIASES = {
    "fade": "叠化", "dissolve": "叠化", "dissolve_in": "叠化", "crossfade": "叠化",
    "white_flash": "闪白", "flash": "闪白", "white": "闪白",
    "black": "黑场", "black_fade": "黑场", "wipe_left": "向左擦除", "wipe_right": "向右擦除",
    "slide_left": "向左滑动", "slide_right": "向右滑动", "zoom": "放大", "none": None,
}
INTRO_ALIASES = {
    "fade_in": "渐显", "fade": "渐显", "zoom_in": "放大", "zoom_out": "缩小",
    "slide_left": "向左滑动", "slide_right": "向右滑动", "none": None,
}
FILTER_ALIASES = {"bw": "高清黑白", "black_white": "高清黑白", "grayscale": "高清黑白", "none": None}

MOTION_PRESETS = {
    # 名称: (起 uniform_scale, 止 uniform_scale, 起 position_x, 止 position_x, 起 position_y, 止 position_y)
    "zoom_in":     (1.0, 1.15, 0.0, 0.0, 0.0, 0.0),
    "zoom_out":    (1.15, 1.0, 0.0, 0.0, 0.0, 0.0),
    "pan_left":    (1.1, 1.1, 0.08, -0.08, 0.0, 0.0),
    "pan_right":   (1.1, 1.1, -0.08, 0.08, 0.0, 0.0),
    "pan_up":      (1.1, 1.1, 0.0, 0.0, -0.08, 0.08),
    "pan_down":    (1.1, 1.1, 0.0, 0.0, 0.08, -0.08),
    "ken_burns":   (1.0, 1.12, -0.03, 0.03, 0.0, 0.0),
}

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".flv", ".m4v", ".rmvb", ".webm", ".wmv"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif"}
AUDIO_EXT = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg"}


def _material_duration_us(path, kind=None):
    """读素材真实时长（微秒）；读不到返回 None。

    ⚠️ 为什么必须有这一层：pyJianYingDraft 在「取用范围超出素材时长」时**直接抛 ValueError**
    （例如 BGM 只有 15s 而视频 30s、或源视频 5s 却要取 6s）。用户素材几乎不可能刚好够长，
    所以统一在这里做收窄 + 明确告警，而不是让它崩掉。
    图片素材会被报成超长（实测 3 小时），因此不会误伤图片段。
    """
    try:
        cls = AudioMaterial if kind == "audio" else VideoMaterial
        return cls(path).duration
    except Exception:  # noqa: BLE001 - 读不到就交给 pyJiangYingDraft 自己判断
        return None


# ====================== 小工具 ======================
def log(msg):
    sys.stderr.write("%s\n" % msg)
    sys.stderr.flush()


def as_dict(v):
    return v if isinstance(v, dict) else {}


def as_list(v):
    return v if isinstance(v, list) else []


def as_float(v, default=0.0):
    try:
        if v is None or v == "":
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _us(seconds):
    """秒 → 微秒（草稿 JSON 的时间单位）。

    ⚠️ 踩过的坑：`pyJianYingDraft.trange(start, duration)` 的**数字**参数被当作**微秒**，
    只有 "3s" 这种**字符串**才按秒解析。所以传秒数必须先乘 1e6，否则草稿里每段都变成
    几微秒（JSON 打开看不出来，剪映里却全是 0 秒片段）。本模块所有时间一律经 `_us()`。
    """
    return int(round(float(seconds) * US_PER_SEC))


def hex_to_rgb(value, default=(1.0, 1.0, 1.0)):
    if not isinstance(value, str):
        return default
    h = value.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return default
    try:
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return default


def safe_draft_name(name):
    """剪映草稿名即目录名，去掉 Windows 非法字符。"""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name or "").strip())
    s = s.strip(" .") or "未命名草稿"
    return s[:80]


def load_json(path, label):
    if not os.path.isfile(path):
        die(EXIT_USAGE, "%s 不存在：%s" % (label, path))
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:  # noqa: BLE001
        die(EXIT_USAGE, "%s 不是合法 JSON：%s（%s）" % (label, path, exc))


def die(code, message, **extra):
    payload = {"status": "error", "error": message, "exit_code": code}
    payload.update(extra)
    print(json.dumps(payload, ensure_ascii=False))
    sys.stderr.write("\n[ERROR] %s\n" % message)
    raise SystemExit(code)


# ====================== 输入解析 ======================
def resolve_canvas(meta, presets, warnings):
    rmap, _sub, _title, default_res = presets
    resolution = str(meta.get("resolution") or meta.get("preset") or default_res)
    if resolution not in rmap:
        warnings.append("未知画质档 %r，回退 %s" % (resolution, default_res))
        resolution = default_res
    ratio = str(meta.get("aspect_ratio") or meta.get("ratio") or "9:16")
    table = rmap[resolution]
    if ratio not in table:
        warnings.append("画质档 %s 不支持比例 %r，回退 9:16" % (resolution, ratio))
        ratio = "9:16"
    w, h = table[ratio]
    fps = int(as_float(meta.get("fps"), 30) or 30)
    if fps <= 0 or fps > 120:
        warnings.append("fps=%r 不合理，回退 30" % meta.get("fps"))
        fps = 30
    return w, h, fps, resolution, ratio


def build_media_map(media_index):
    """media_index.items[] → {id: item}；同时给缺 id 的项按序号补 id。"""
    out = {}
    for i, item in enumerate(as_list(as_dict(media_index).get("items"))):
        if not isinstance(item, dict):
            continue
        mid = item.get("id") or item.get("source_id") or "item%02d" % i
        item = dict(item)
        item["id"] = mid
        out[mid] = item
    return out


def guess_kind(path, hint=None):
    if hint in ("video", "image", "audio"):
        return hint
    ext = os.path.splitext(str(path))[1].lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in VIDEO_EXT:
        return "video"
    return None


def resolve_local_path(value):
    """把 media_index 里的 path / url 字段解析成本机绝对路径；非本地返回 None。

    支持三种写法（与 `capcut_plugins/download_draft.py` 的占位语义一致）：
      · 本机绝对路径
      · `http://local.asset.invalid/__LOCAL__/<url 编码的绝对路径>`（免上传占位）
      · `file://` URL
    公网 URL 返回 None —— 本链路**零网络**，需要联网素材时先用 ingest_media/render_video 落成本地文件。
    """
    if not isinstance(value, str) or not value.strip():
        return None
    v = value.strip()
    if LOCAL_MARKER in v:
        from urllib.parse import unquote
        return os.path.normpath(unquote(v.split(LOCAL_MARKER, 1)[1].lstrip("/")))
    if v.lower().startswith("file://"):
        from urllib.parse import unquote, urlparse
        p = unquote(urlparse(v).path)
        if os.name == "nt" and re.match(r"^/[A-Za-z]:", p):
            p = p[1:]
        return os.path.normpath(p)
    if "://" in v:
        return None
    return os.path.normpath(v)


def _same_file(a, b):
    try:
        return os.path.exists(a) and os.path.samefile(a, b)
    except OSError:
        return False


def stage_assets(plan, media_map, draft_dir, warnings):
    """把用到的素材复制进草稿 `assets/`，返回 {source_id: 草稿内绝对路径}。

    走本地复制而不是 URL 引用：草稿自包含，换机/移动素材不断链，且全程零网络。
    """
    subdirs = {"video": os.path.join(draft_dir, "assets", "videos"),
               "image": os.path.join(draft_dir, "assets", "images"),
               "audio": os.path.join(draft_dir, "assets", "audio")}
    for d in subdirs.values():
        os.makedirs(d, exist_ok=True)

    needed = []
    for item in as_list(plan.get("timeline")):
        if isinstance(item, dict) and item.get("source_id"):
            needed.append(item["source_id"])
    for ov in as_list(plan.get("overlays")):
        if isinstance(ov, dict) and ov.get("source_id"):
            needed.append(ov["source_id"])

    staged, missing, remote = {}, [], []
    for sid in dict.fromkeys(needed):
        item = media_map.get(sid)
        if item is None:
            missing.append("%s（media_index 里没有这个 id）" % sid)
            continue
        raw = item.get("path") or item.get("url") or item.get("local_path")
        local = resolve_local_path(raw)
        if local is None:
            remote.append("%s（%s）" % (sid, raw))
            continue
        if not os.path.isfile(local):
            missing.append("%s（文件不存在：%s）" % (sid, local))
            continue
        kind = guess_kind(local, item.get("type"))
        if kind not in subdirs:
            warnings.append("素材 %s 扩展名无法识别，按视频处理：%s" % (sid, local))
            kind = "video"
        dest_dir = subdirs[kind]
        stem, ext = os.path.splitext(os.path.basename(local))
        target = os.path.join(dest_dir, os.path.basename(local))
        n = 1
        while os.path.exists(target) and not _same_file(target, local):
            target = os.path.join(dest_dir, "%s_%d%s" % (stem, n, ext))
            n += 1
        if not _same_file(target, local):
            shutil.copy2(local, target)
        staged[sid] = target
    return staged, missing, remote


# ====================== 段构建 ======================
def _enum_member(enum_cls, name, aliases=None):
    """按中文名/英文别名/枚举名取枚举成员；取不到返回 None（调用方降级并告警）。"""
    if name is None:
        return None
    key = str(name).strip()
    if aliases:
        mapped = aliases.get(key.lower())
        if mapped is None and key.lower() in aliases:
            return None                     # 显式声明「不要」
        if mapped:
            key = mapped
    for cand in (key, key.replace(" ", "")):
        member = getattr(enum_cls, cand, None)
        if member is not None:
            return member
    return None


def apply_motion(seg, motion, duration, warnings, label):
    """把 motion 预设写成关键帧（缩放/位移）。"""
    if not motion:
        return 0
    if isinstance(motion, str):
        name, params = motion, {}
    elif isinstance(motion, dict):
        name, params = motion.get("type") or motion.get("preset"), motion
    else:
        warnings.append("%s 的 motion 字段类型不支持：%r" % (label, motion))
        return 0
    preset = MOTION_PRESETS.get(str(name))
    if preset is None:
        warnings.append("%s 的 motion=%r 不在预设表里，已跳过（可选：%s）"
                        % (label, name, "/".join(MOTION_PRESETS)))
        return 0
    s0, s1, x0, x1, y0, y1 = preset
    s0 = as_float(params.get("scale_from"), s0)
    s1 = as_float(params.get("scale_to"), s1)
    start, end = "0s", "%.3fs" % max(duration, 0.1)
    n = 0
    if abs(s1 - s0) > 1e-6:
        seg.add_keyframe(KeyframeProperty.uniform_scale, start, s0)
        seg.add_keyframe(KeyframeProperty.uniform_scale, end, s1)
        n += 2
    if abs(x1 - x0) > 1e-6:
        seg.add_keyframe(KeyframeProperty.position_x, start, x0)
        seg.add_keyframe(KeyframeProperty.position_x, end, x1)
        n += 2
    if abs(y1 - y0) > 1e-6:
        seg.add_keyframe(KeyframeProperty.position_y, start, y0)
        seg.add_keyframe(KeyframeProperty.position_y, end, y1)
        n += 2
    return n


def apply_color(seg, color, warnings, label):
    if not color:
        return False
    if isinstance(color, str):
        name, intensity = color, 100.0
    elif isinstance(color, dict):
        if color.get("filter") is None and color.get("name") is None:
            warnings.append("%s 的 color 写了 %s 但没给 filter 名（可用：lut/curves 暂未支持），已跳过"
                            % (label, sorted(color)))
            return False
        name = color.get("filter") or color.get("name")
        intensity = as_float(color.get("intensity"), 100.0)
    else:
        return False
    member = _enum_member(FilterType, name, FILTER_ALIASES)
    if member is None:
        warnings.append("%s 的滤镜 %r 在剪映滤镜表里找不到（未匹配的滤镜不会生效），已跳过" % (label, name))
        return False
    seg.add_filter(member, max(0.0, min(100.0, intensity)))
    return True


def apply_animation(seg, animation, warnings, label):
    if not animation:
        return False
    if isinstance(animation, str):
        name, dur = animation, None
    elif isinstance(animation, dict):
        name = animation.get("type") or animation.get("name")
        dur = animation.get("duration")
    else:
        return False
    member = _enum_member(IntroType, name, INTRO_ALIASES)
    if member is None:
        warnings.append("%s 的入场动画 %r 找不到，已跳过" % (label, name))
        return False
    seg.add_animation(member, duration=("%.3fs" % as_float(dur)) if dur else None)
    return True


# ====================== 画面淡入淡出（⚠️ 与「音频淡化」是两回事） ======================
# ⚠️ 不要改用 `VideoSegment.add_fade`：它的 docstring 是「为视频片段添加**音频**淡入淡出
#    效果, 仅对有音轨的视频片段有效」，写入 `materials.audio_fades` —— **画面毫无变化**。
#    （2026-10-02 用户实测探针草稿「无淡入淡出效果」后定位到此。）
# 画面淡入/淡出在剪映里只有两种原生落点，本函数按此实现：
#   ① 入场动画「渐显」 + 出场动画「渐隐」（= 剪映 UI 的 动画 → 入场/出场，可见可改）
#   ② 不透明度关键帧（`KeyframeProperty.alpha`，1.0 = 完全不透明）
# 默认走 ①；若该段已被 `animation` 占了入场动画，则**淡入与淡出都**退化为 ②，见下。
FADE_MIN_SEC = 0.05          # 短于此值视为噪声，忽略
FADE_MAX_RATIO = 0.45        # 淡入/淡出各不超过段长的这个比例，防止两端挤成一团


def _alpha_fade_in(seg, fin_sec):
    """用不透明度关键帧做画面淡入（0 → 1）。"""
    seg.add_keyframe(KeyframeProperty.alpha, "0s", 0.0)
    seg.add_keyframe(KeyframeProperty.alpha, "%.3fs" % fin_sec, 1.0)


def _alpha_fade_out(seg, fout_sec, dur_sec):
    """用不透明度关键帧做画面淡出（1 → 0）。时间点相对段首。"""
    seg.add_keyframe(KeyframeProperty.alpha, "%.3fs" % max(0.0, dur_sec - fout_sec), 1.0)
    seg.add_keyframe(KeyframeProperty.alpha, "%.3fs" % dur_sec, 0.0)


def apply_visual_fade(seg, fin, fout, dur, intro_taken, warnings, label):
    """给**画面**加淡入淡出：返回落点说明字符串；什么都没做则返回 False。

    参数：`fin`/`fout` = 淡入/淡出秒数；`dur` = 该段时长（秒）；`intro_taken` = 该段
    是否已用 `animation` 指定了入场动画（为真时**淡入与淡出都**走 alpha 关键帧）。

    为什么 `intro_taken` 时淡出也不能用「出场渐隐」动画（2026-10-02 探针第 7 段实测）：
    那样会让「出场渐隐动画」与「alpha 关键帧」两套机制同时作用在**不透明度**这一个属性上，
    观感是「淡出之后画面又全显示」。剪映对二者的仲裁规则**无法从草稿文件层确证**
    （我方三处明文 sha256 相同，剪映自己那份恒加密），所以不做优先级假设，改成
    「同一段只允许一套淡化机制」这一条无歧义规则。
    """
    total = _us(dur)
    fin_us = int(round(max(0.0, fin) * US_PER_SEC))
    fout_us = int(round(max(0.0, fout) * US_PER_SEC))
    cap = int(total * FADE_MAX_RATIO)
    if fin_us > cap or fout_us > cap:
        fin_us, fout_us = min(fin_us, cap), min(fout_us, cap)
        warnings.append("%s 的淡入/淡出超过段长 %.2fs 的 %.0f%%，已各收窄到 %.2fs"
                        % (label, dur, FADE_MAX_RATIO * 100, cap / US_PER_SEC))
    if fin_us < FADE_MIN_SEC * US_PER_SEC:
        fin_us = 0
    if fout_us < FADE_MIN_SEC * US_PER_SEC:
        fout_us = 0

    used = []
    if intro_taken:
        # 该段入场动画槽已被 `animation` 占用 ⇒ 淡入淡出**都**走 alpha 关键帧（理由见 docstring）
        parts = []
        if fin_us:
            _alpha_fade_in(seg, fin_us / US_PER_SEC)
            parts.append("淡入 %.2fs" % (fin_us / US_PER_SEC))
        if fout_us:
            _alpha_fade_out(seg, fout_us / US_PER_SEC, dur)
            parts.append("淡出 %.2fs" % (fout_us / US_PER_SEC))
        used.append("alpha关键帧·%s（该段已有入场动画，故不叠加出场渐隐动画）" % "+".join(parts))
    else:
        if fin_us:
            seg.add_animation(IntroType.渐显, duration=fin_us)
            used.append("淡入=入场动画·渐显 %.2fs" % (fin_us / US_PER_SEC))
        if fout_us:
            seg.add_animation(OutroType.渐隐, duration=fout_us)
            used.append("淡出=出场动画·渐隐 %.2fs" % (fout_us / US_PER_SEC))
    return "｜".join(used) if used else False


def apply_mask(seg, mask, warnings, label):
    """在段上加蒙版。

    这里只负责把段与蒙版引用挂上（用 pyJianYingDraft 的 5.9 语义），**真实结构由
    `draft_format.upgrade_masks` 在 JSON 层校准**（桶名 → common_mask、补 enable_video_mask、
    换 11.x resource_id）——那是本机能渲染的关键，改一处即可维护。
    """
    if not mask:
        return False
    if isinstance(mask, str):
        spec = {"type": mask}
    elif isinstance(mask, dict):
        spec = mask
    else:
        return False
    mtype = DF.normalize_mask_type(spec.get("type") or spec.get("mask_type") or "circle")
    if mtype is None:
        warnings.append("%s 的蒙版类型 %r 不认识，已跳过（可选：%s）"
                        % (label, spec.get("type"), "/".join(sorted(DF.MASK_TYPE_ALIASES))))
        return False
    cn = DF.MASK_DISPLAY_NAME[mtype]
    if not hasattr(MaskType, cn):
        warnings.append("%s 请求的蒙版 %s 在当前 pyJianYingDraft 里没有对应枚举，已跳过" % (label, cn))
        return False
    kwargs = {"size": max(0.05, min(1.0, as_float(spec.get("size"), 0.5))),
              "center_x": as_float(spec.get("center_x"), 0.0),
              "center_y": as_float(spec.get("center_y"), 0.0),
              "rotation": as_float(spec.get("rotation"), 0.0),
              "feather": as_float(spec.get("feather"), 0.0),
              "invert": bool(spec.get("invert", False))}
    if spec.get("rect_width") is not None:
        kwargs["rect_width"] = as_float(spec.get("rect_width"), kwargs["size"])
    if spec.get("round_corner") is not None:
        kwargs["round_corner"] = as_float(spec.get("round_corner"), 0.0)
    seg.add_mask(getattr(MaskType, cn), **kwargs)
    return True


# ====================== 主流程 ======================
def open_draft(plan, presets, opt, warnings):
    """建草稿目录并返回 (script, name, draft_dir, canvas)。

    ⚠️ 顺序很重要：pyJianYingDraft 的 `create_draft` 在同名草稿已存在时会
    `shutil.rmtree` 整个草稿目录，所以必须**先建目录、再复制素材**（stage_assets），
    否则刚复制进去的素材会被清掉。
    """
    meta = as_dict(plan.get("meta"))
    w, h, fps, resolution, ratio = resolve_canvas(meta, presets, warnings)
    name = safe_draft_name(opt.name or meta.get("title") or NAME_FALLBACK)
    draft_root = opt.draft_root
    os.makedirs(draft_root, exist_ok=True)
    draft_dir = os.path.join(draft_root, name)
    if not opt.allow_replace and os.path.isdir(draft_dir):
        die(EXIT_USAGE, "草稿 %r 已存在：%s（确认覆盖请加 --allow-replace）" % (name, draft_dir))
    script = DraftFolder(draft_root).create_draft(name, w, h, fps, allow_replace=True)
    log("[1] 草稿目录：%s（%dx%d@%d，%s %s）" % (draft_dir, w, h, fps, resolution, ratio))
    return script, name, draft_dir, {"w": w, "h": h, "fps": fps, "resolution": resolution, "ratio": ratio}


def fill_draft(script, draft_dir, plan, staged, canvas, presets, opt, warnings):
    """把 edit_plan 的内容写进已建好的草稿（素材此时必须已复制到 draft_dir/assets/）。"""
    _rmap, sub_styles, title_styles, _dres = presets
    _npos, p2y, ssize = _load_layout_api(warnings)
    ratio = canvas["ratio"]
    video_track = script.append_track(TrackSpec(TrackType.video, name="main_video"))
    # 标题与字幕分两条文字轨：剪映同一轨道内的片段不允许时间重叠，
    # 而标题常常与首条字幕同时出现（P1 真实 plan 就是如此）。
    title_track = script.append_track(TrackSpec(TrackType.text, name="titles"))
    text_track = script.append_track(TrackSpec(TrackType.text, name="subtitles"))
    audio_track = script.append_track(TrackSpec(TrackType.audio, name="audio"))

    # ---------- 视频/图片段 ----------
    timeline = [x for x in as_list(plan.get("timeline")) if isinstance(x, dict)]
    if not timeline:
        die(EXIT_USAGE, "edit_plan.timeline 为空，没有可写的镜头")
    transitions = {}
    for tr in as_list(plan.get("transitions")):
        if isinstance(tr, dict) and tr.get("after_index") is not None:
            transitions[int(as_float(tr.get("after_index"), -1))] = tr

    audio_cfg = as_dict(plan.get("audio"))
    keep_original = bool(audio_cfg.get("keep_original", True))
    orig_volume = as_float(audio_cfg.get("original_volume"), 1.0)

    cursor = 0.0
    seg_stats = []
    for i, item in enumerate(timeline):
        sid = item.get("source_id")
        path = staged.get(sid)
        if not path:
            warnings.append("镜头 %d 的素材 %r 未就位，已跳过" % (i, sid))
            continue
        dur = as_float(item.get("duration"), 0.0)
        if dur <= 0:
            dur = 3.0
            warnings.append("镜头 %d 缺 duration，按 3s 处理" % i)
        src_in = as_float(item.get("src_in"), 0.0)
        src_out = item.get("src_out")
        src_dur = as_float(src_out, 0.0) - src_in if src_out is not None else dur
        if src_dur <= 0:
            src_dur = dur
        # 收窄到素材真实长度（图片会被报成超长，不会误伤）
        mat_dur = _material_duration_us(path, guess_kind(path))
        if mat_dur:
            avail = mat_dur - _us(src_in)
            if avail <= 0:
                warnings.append("镜头 %d 的入点 %.2fs 超出素材长度 %.2fs，已改从 0 开始"
                                % (i, src_in, mat_dur / US_PER_SEC))
                src_in, avail = 0.0, mat_dur
            if _us(src_dur) > avail:
                warnings.append("镜头 %d 取用 %.2fs 超出素材可用 %.2fs，已收窄"
                                % (i, src_dur, avail / US_PER_SEC))
                src_dur = avail / US_PER_SEC
            if dur > src_dur + 1e-3:
                warnings.append("镜头 %d 时长 %.2fs 超过可用素材 %.2fs，已收窄为后者"
                                % (i, dur, src_dur))
                dur = src_dur
        vol = as_float(item.get("volume"), orig_volume if keep_original else 0.0)
        seg = VideoSegment(path, trange(_us(cursor), _us(dur)),
                           source_timerange=trange(_us(src_in), _us(src_dur)),
                           volume=max(0.0, min(2.0, vol)))
        got = {"index": i, "source_id": sid, "duration": dur, "start": cursor, "keyframes": 0,
               "filter": False, "animation": False, "mask": False, "fade": False, "transition": None}

        if not opt.no_advanced:
            got["keyframes"] = apply_motion(seg, item.get("motion"), dur, warnings, "镜头 %d" % i)
            got["filter"] = apply_color(seg, item.get("color"), warnings, "镜头 %d" % i)
            got["animation"] = apply_animation(seg, item.get("animation"), warnings, "镜头 %d" % i)
            got["mask"] = apply_mask(seg, item.get("mask"), warnings, "镜头 %d" % i)

        # 画面淡入淡出（不是音频淡化！见 apply_visual_fade 的说明）；属高级效果，随 --no-advanced 一起跳过
        fade = item.get("fade")
        if fade and not opt.no_advanced:
            f = fade if isinstance(fade, dict) else {"in": as_float(fade, 0.3), "out": as_float(fade, 0.3)}
            fin = as_float(f.get("in", f.get("fade_in")), 0.0)
            fout = as_float(f.get("out", f.get("fade_out")), 0.0)
            if fin > 0 or fout > 0:
                got["fade"] = apply_visual_fade(seg, fin, fout, dur, bool(got.get("animation")),
                                                warnings, "镜头 %d" % i)

        tr = transitions.get(i)
        if tr:
            tname = tr.get("type")
            member = _enum_member(TransitionType, tname, TRANSITION_ALIASES)
            if member is None:
                if tname not in (None, "none") and str(tname).lower() not in TRANSITION_ALIASES:
                    warnings.append("镜头 %d 的转场 %r 在剪映转场表里找不到，已跳过" % (i, tname))
            else:
                tdig = as_float(tr.get("duration"), 0.5)
                seg.add_transition(member, duration=("%.3fs" % tdig) if tdig else None)
                got["transition"] = str(tname)

        if _safe_add(script, seg, video_track, "镜头 %d" % i, warnings):
            seg_stats.append(got)
            cursor += dur
    total_duration = cursor
    log("[2] 已写入 %d 个镜头，总时长 %.3fs"
        % (len(seg_stats), total_duration))

    # ---------- 标题 / 字幕 ----------
    tstyle = title_styles.get(ratio, title_styles.get("9:16", {"font_size": 16}))
    sstyle = sub_styles.get(ratio, sub_styles.get("9:16", {"font_size": 11}))
    n_text = 0
    for t in as_list(plan.get("titles")):
        if not isinstance(t, dict) or not str(t.get("text") or "").strip():
            continue
        start = as_float(t.get("start"), 0.0)
        end = as_float(t.get("end"), start + 2.0)
        if end <= start:
            end = start + 2.0
        seg = TextSegment(
            str(t["text"]), trange(_us(start), _us(end - start)),
            font=_font(opt.font),
            # 字号：给了绝对值 font_size 就用它；否则基准字号 × size 档位（S/M/L）
            style=TextStyle(size=as_float(t.get("font_size"), tstyle["font_size"] * ssize(t.get("size"))),
                            color=hex_to_rgb(t.get("color"), (1.0, 1.0, 1.0)), align=1),
            # 位置：position 档位（top/center/bottom）→ 服务端口径 y → pyJY 归一化位移
            # ⚠️ 必须把 ratio 带上：同一档位在不同画面比例下落点不同（详见 style_tables）
            clip_settings=ClipSettings(transform_y=p2y(t.get("position"), "title", ratio) / Y_SCALE),
            border=TextBorder(width=30.0),
        )
        if _safe_add(script, seg, title_track, "标题「%s」" % t["text"], warnings):
            n_text += 1
    n_sub = 0
    for s in as_list(plan.get("subtitles")):
        if not isinstance(s, dict) or not str(s.get("text") or "").strip():
            continue
        start = as_float(s.get("start"), 0.0)
        end = as_float(s.get("end"), start + 2.0)
        if end <= start:
            end = start + 2.0
        seg = TextSegment(
            str(s["text"]), trange(_us(start), _us(end - start)),
            font=_font(opt.font),
            style=TextStyle(size=as_float(s.get("font_size"), sstyle["font_size"] * ssize(s.get("size"))),
                            color=hex_to_rgb(s.get("color"), (1.0, 1.0, 1.0)), align=1),
            clip_settings=ClipSettings(transform_y=p2y(s.get("position"), "subtitle", ratio) / Y_SCALE),
            border=TextBorder(width=30.0),
        )
        if _safe_add(script, seg, text_track, "字幕「%s」" % s["text"], warnings):
            n_sub += 1
    log("[3] 标题 %d 条、字幕 %d 条" % (n_text, n_sub))

    # ---------- 音频：BGM + TTS 旁白 ----------
    n_audio = 0
    bgm = as_dict(audio_cfg.get("bgm"))
    bgm_path = resolve_local_path(bgm.get("path") or bgm.get("url"))
    if bgm_path and os.path.isfile(bgm_path):
        staged.setdefault("__bgm__", _stage_one(bgm_path, os.path.join(draft_dir, "assets", "audio")))
        bgm_len = _us(total_duration)
        bgm_mat = _material_duration_us(staged["__bgm__"], "audio")
        if bgm_mat and bgm_len > bgm_mat:
            warnings.append("BGM 只有 %.2fs，短于视频 %.2fs —— 只铺前段（超出会被剪映拒绝）"
                            % (bgm_mat / US_PER_SEC, total_duration))
            bgm_len = bgm_mat
        seg = AudioSegment(staged["__bgm__"], trange(0, bgm_len),
                           volume=as_float(bgm.get("volume"), 0.3))
        fin, fout = as_float(bgm.get("fade_in"), 0.0), as_float(bgm.get("fade_out"), 0.0)
        if fin > 0 or fout > 0:
            # ⚠️ 这里用 add_fade 是**对的**：BGM 是音频，add_fade 正是音频淡化（写 audio_fades）。
            #    画面淡化不要用它，走 apply_visual_fade。
            try:
                seg.add_fade("%.3fs" % fin, "%.3fs" % fout)
            except Exception:  # noqa: BLE001 - 老版本库没有音频淡化就跳过
                warnings.append("当前 pyJianYingDraft 不支持音频淡化，BGM 淡入淡出已跳过")
        if _safe_add(script, seg, audio_track, "BGM", warnings):
            n_audio += 1
    elif bgm:
        warnings.append("BGM 未就位（%s），已跳过" % (bgm.get("path") or bgm.get("url")))

    tts = as_dict(plan.get("tts"))
    if tts.get("enabled"):
        segs = [x for x in as_list(tts.get("segments")) if isinstance(x, dict)]
        for i, ts in enumerate(segs, 1):
            ap = resolve_local_path(ts.get("audio_path") or ts.get("path"))
            if ap is None and opt.tts_audio_dir:
                cand = os.path.join(opt.tts_audio_dir, "tts_seg_%d.mp3" % i)
                ap = cand if os.path.isfile(cand) else None
            if not ap or not os.path.isfile(ap):
                warnings.append("第 %d 段旁白音频未就位，已跳过（将只有字幕没有配音）" % i)
                continue
            staged.setdefault("__tts%d__" % i, _stage_one(ap, os.path.join(draft_dir, "assets", "audio")))
            start = as_float(ts.get("start"), 0.0)
            end = as_float(ts.get("end"), start + 2.0)
            dur = max(end - start, 0.2)
            tts_len = _us(dur)
            tts_mat = _material_duration_us(staged["__tts%d__" % i], "audio")
            if tts_mat and tts_len > tts_mat:
                warnings.append("第 %d 段旁白音频只有 %.2fs，短于计划的 %.2fs —— 已按音频长度"
                                % (i, tts_mat / US_PER_SEC, dur))
                tts_len = tts_mat
            seg = AudioSegment(staged["__tts%d__" % i], trange(_us(start), tts_len),
                               volume=as_float(ts.get("volume"), as_float(tts.get("volume"), 1.0)))
            if _safe_add(script, seg, audio_track, "第 %d 段旁白" % i, warnings):
                n_audio += 1
    log("[4] 音频轨 %d 段（原声%s）" % (n_audio, "保留" if keep_original else "静音"))

    script.save()
    return {
        "draft_dir": draft_dir, "canvas": [canvas["w"], canvas["h"]], "fps": canvas["fps"],
        "resolution": canvas["resolution"], "ratio": ratio, "total_duration": total_duration,
        "segments": seg_stats, "n_title": n_text, "n_subtitle": n_sub, "n_audio": n_audio,
    }


NAME_FALLBACK = "AI 剪映草稿"


def _safe_add(script, segment, track, label, warnings):
    """加片段；同轨时间重叠等结构问题只告警跳过，不让整条链路挂掉。"""
    try:
        script.add_segment(segment, track)
        return True
    except Exception as exc:  # noqa: BLE001
        warnings.append("%s 未写入（%s）—— 同一轨道内片段不允许时间重叠，已跳过该条" % (label, exc))
        return False


def _stage_one(src, dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(src))
    if not (os.path.exists(dest) and os.path.samefile(src, dest)):
        shutil.copy2(src, dest)
    return dest


def _font(name=None):
    """取字体枚举成员；名字不存在就返回 None（用剪映默认字体，不阻断）。"""
    if not name:
        name = os.environ.get("CAPCUT_FONT", "SourceHanSansCN_Regular")
    for cand in (name, str(name).replace("-", "_"), "SourceHanSansCN_Regular"):
        member = getattr(FontType, cand, None)
        if member is not None:
            return member
    return None


# ====================== JSON 层校准 + 双写 + 指纹 ======================
def calibrate_and_write(draft_dir, draft_name, profile, info, warnings):
    """按结构档案校准蒙版、写双主文件、补全 meta、落指纹。返回自检 dict。"""
    content_path = os.path.join(draft_dir, "draft_content.json")
    with open(content_path, encoding="utf-8") as f:
        doc = json.load(f)

    # 蒙版：pyJianYingDraft 写的是 5.9 结构（masks 桶、无启用标记、旧 resource_id），
    # 这里按本机剪映代校准 —— 不校准的话剪映 11.5 打开后蒙版不渲染（P0 实测）。
    warnings.extend(DF.upgrade_masks(doc, profile))
    unknown, dropped = DF.validate_buckets(doc, profile)
    if dropped:
        warnings.append("草稿用了 %s 代已删除的素材桶 %s —— 剪映会忽略它们"
                        % (profile["key"], ", ".join(dropped)))
    if unknown:
        warnings.append("草稿用了词表外的素材桶 %s（可能是新桶或拼写错误）" % ", ".join(unknown))

    with open(content_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=4)

    # 剪映 6.0+ 主文件名是 draft_info.json；双写以最大化打开成功率
    info_path = os.path.join(draft_dir, "draft_info.json")
    shutil.copy2(content_path, info_path)

    # meta 补全：pyJianYingDraft 模板里 draft_name/fold_path/root_path 都是空串，
    # 而剪映正是靠这几个字段在草稿列表里显示与定位草稿
    meta_path = os.path.join(draft_dir, "draft_meta_info.json")
    meta = {}
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:  # noqa: BLE001
            meta = {}
    mat_size = 0
    for root, _dirs, files in os.walk(os.path.join(draft_dir, "assets")):
        for n in files:
            mat_size += os.path.getsize(os.path.join(root, n))
    now_us = int(time.time() * US_PER_SEC)
    meta.update({
        "draft_name": draft_name,
        "draft_fold_path": draft_dir.replace("\\", "/"),
        "draft_root_path": os.path.dirname(draft_dir).replace("\\", "/"),
        "draft_removable_storage_device": (os.path.splitdrive(draft_dir)[0] or "D:") + "/",
        "draft_timeline_materials_size_": mat_size,
        "tm_draft_create": meta.get("tm_draft_create") or now_us,
        "tm_draft_modified": now_us,
        "tm_duration": int(info["total_duration"] * US_PER_SEC),
    })
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=4)

    # 我们的指纹：记录「本次写入用了哪代结构」，供 selftest_draft.py --scan 做基线 diff
    seged = [s for t in (doc.get("tracks") or []) for s in (t.get("segments") or [])]
    n_kf = sum(len(k.get("keyframe_list") or []) for s in seged for k in (s.get("common_keyframes") or []))
    n_mask_target, n_mask_legacy = DF.mask_bucket_status(doc, profile)
    fingerprint = {
        "generator": GENERATOR,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "draft_name": draft_name,
        "profile_key": profile["key"],
        "profile_label": profile["label"],
        "canvas": list(info["canvas"]), "fps": info["fps"],
        "resolution": info["resolution"], "aspect_ratio": info["ratio"],
        "total_duration": round(info["total_duration"], 3),
        "counts": {
            "segments": len(seged),
            "keyframes": n_kf,
            "masks": n_mask_target,
            "masks_in_legacy_bucket": n_mask_legacy,
            "transitions": len((doc.get("materials") or {}).get("transitions") or []),
            "filters": sum(1 for e in ((doc.get("materials") or {}).get("effects") or [])
                           if isinstance(e, dict) and e.get("type") == "filter"),
            "texts": len((doc.get("materials") or {}).get("texts") or []),
            "audios": len((doc.get("materials") or {}).get("audios") or []),
        },
        "buckets": sorted((doc.get("materials") or {}).keys()),
    }
    with open(os.path.join(draft_dir, FINGERPRINT_NAME), "w", encoding="utf-8") as f:
        json.dump(fingerprint, f, ensure_ascii=False, indent=2)

    return {"fingerprint": fingerprint, "legacy_mask_bucket": n_mask_legacy,
            "unknown_buckets": unknown, "dropped_buckets": dropped}


def main(argv=None):
    presets_warnings = []
    presets = _load_style_tables(presets_warnings)

    ap = JsonArgumentParser(description="本地直写剪映草稿：edit_plan.json → 剪映草稿目录")
    ap.add_argument("--plan", required=True, help="edit_plan.json 路径")
    ap.add_argument("--media-index", required=True, help="media_index.json 路径")
    ap.add_argument("--draft-root", default=None, help="草稿根目录（缺省自动探测剪映草稿目录）")
    ap.add_argument("--name", default=None, help="草稿名（缺省取 plan.meta.title）")
    ap.add_argument("--tts-audio-dir", default=None, help="plan 未写 audio_path 时，按 tts_seg_N.mp3 查找的目录")
    ap.add_argument("--font", default=None, help="字体（缺省 SourceHanSansCN_Regular）")
    ap.add_argument("--allow-replace", action="store_true", help="同名草稿已存在时覆盖")
    ap.add_argument("--no-advanced", action="store_true",
                    help="关闭高级动作（蒙版/关键帧/滤镜/动画）——草稿路出问题时的降级开关")
    ap.add_argument("--json", action="store_true", help="只输出一行 JSON 结果")
    opt = ap.parse_args(argv)

    _load_pyjY()  # 参数解析成功后才加载重型依赖（保证 --help / 参数错误不依赖它）

    warnings = list(presets_warnings)
    plan = load_json(opt.plan, "edit_plan.json")
    media_index = load_json(opt.media_index, "media_index.json")
    if not isinstance(plan, dict):
        die(EXIT_USAGE, "edit_plan.json 顶层必须是对象")

    # 草稿根：CLI > 环境变量 > 复用下载链路的自动探测（含剪映自定义草稿位置）
    draft_root, root_msg = _resolve_draft_root(opt.draft_root, warnings)
    if not draft_root:
        die(EXIT_ASSET, "找不到可写的剪映草稿目录：%s\n提示：用 --draft-root 显式指定，或设环境变量 CAPCUT_MATE_DRAFT_DIR" % root_msg)
    opt.draft_root = draft_root

    media_map = build_media_map(media_index)
    if not media_map:
        die(EXIT_ASSET, "media_index.json 里没有任何 items，先跑 scripts/ingest_media.py")

    # 结构档案：按本机剪映模板代选表（未知新版本会告警但不静默降级）
    profile, evidence = DF.detect_jianying_profile(draft_root)
    warnings.extend(evidence.get("warnings") or [])

    # 顺序固定：建目录 → 落素材 → 写内容 → 校准结构 + 双写
    script, draft_name, draft_dir, canvas = open_draft(plan, presets, opt, warnings)
    staged, missing, remote = stage_assets(plan, media_map, draft_dir, warnings)
    if not staged:
        shutil.rmtree(draft_dir, ignore_errors=True)
        die(EXIT_ASSET, "没有任何素材可用。缺失：%s；公网 URL（本链路不下载）：%s"
            % ("; ".join(missing) or "无", "; ".join(remote) or "无"))
    if missing or remote:
        warnings.append("部分素材未就位 → 缺失：%s ｜ 公网 URL 未下载：%s"
                        % ("; ".join(missing) or "无", "; ".join(remote) or "无"))
    info = fill_draft(script, draft_dir, plan, staged, canvas, presets, opt, warnings)
    result = calibrate_and_write(draft_dir, draft_name, profile, info, warnings)

    fp = result["fingerprint"]
    log("")
    log("=== 结构自检（档案 %s / 剪映模板代 %s）===" % (profile["key"], evidence.get("new_version")))
    log("  %s" % json.dumps(fp["counts"], ensure_ascii=False))
    log("  蒙版桶：%s=%d（旧桶 %s=%d，应为 0）"
        % (profile["mask_bucket"], fp["counts"]["masks"], profile["legacy_mask_bucket"] or "无",
           result["legacy_mask_bucket"]))
    if result["dropped_buckets"]:
        log("  ⚠️ 已废弃桶：%s" % result["dropped_buckets"])
    if result["unknown_buckets"]:
        log("  ⚠️ 词表外桶：%s" % result["unknown_buckets"])
    if missing:
        log("  ⚠️ 素材缺失：%s" % "; ".join(missing))
    if remote:
        log("  ⚠️ 公网 URL 素材（未下载）：%s" % "; ".join(remote))
    for w in warnings:
        log("  [WARN] %s" % w)
    log("")
    log("草稿就绪：%s" % draft_dir)

    print(json.dumps({
        "status": "success",
        "draft_dir": draft_dir,
        "draft_name": draft_name,
        "profile_key": profile["key"],
        "jianying_template_new_version": evidence.get("new_version"),
        "canvas": list(info["canvas"]), "fps": info["fps"],
        "total_duration": round(info["total_duration"], 3),
        "counts": fp["counts"],
        "warnings": warnings,
    }, ensure_ascii=False))
    return 0


def _resolve_draft_root(cli_value, warnings):
    """草稿根解析：复用下载链路（`capcut_plugins/download_draft.py`），不重复实现一套探测。

    优先级：`--draft-root` > 环境变量 `CAPCUT_MATE_DRAFT_DIR` > 自动探测剪映草稿目录
    （含「剪映设置里的自定义草稿位置」，只认当前账户）。
    """
    try:
        sys.path.insert(0, os.path.join(HERE, "capcut_plugins"))
        from download_draft import resolve_target_directory  # type: ignore
        path, msg, _degraded = resolve_target_directory(cli_value, allow_fallback=False)
        return path, msg
    except Exception as exc:  # noqa: BLE001 - 探测模块不可用时逐级降级
        if cli_value:
            os.makedirs(cli_value, exist_ok=True)
            return os.path.abspath(cli_value), "命令行 --draft-root"
        env = os.environ.get("CAPCUT_MATE_DRAFT_DIR")
        if env:
            os.makedirs(env, exist_ok=True)
            return os.path.abspath(env), "环境变量 CAPCUT_MATE_DRAFT_DIR"
        if DF.DEFAULT_DRAFT_ROOT and os.path.isdir(DF.DEFAULT_DRAFT_ROOT):
            warnings.append("草稿根探测模块不可用（%s），改用默认路径" % exc)
            return DF.DEFAULT_DRAFT_ROOT, "默认路径兜底"
        return None, "草稿根探测失败：%s" % exc


if __name__ == "__main__":
    sys.exit(main())
