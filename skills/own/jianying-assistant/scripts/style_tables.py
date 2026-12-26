# -*- coding: utf-8 -*-
"""画布尺寸 / 标题 / 字幕样式 —— **单表**，中立模块，所有路线共用。

2026-10-02 从 `assemble_draft.py` 抽出。抽出的三个理由：

1. 这几张表是**纯数据**，和「怎么调服务端」没有任何关系，放在服务端主脚本里属于错位；
2. 抽之前 `write_draft.py`（本地直写草稿）要 `import assemble_draft` 才拿得到表，而
   `assemble_draft.py` 依赖 `requests` 且属于服务端路线 —— 一旦部署包裁剪掉服务端脚本
   （如「只装配、不生成」的发布形态），本地直写就只能退回内置兜底表，**两边必然漂移**；
3. 抽成中立模块后两条路线引同一份，`assemble_draft.py` 仍
   `from style_tables import ...`，对外的名字一个都没少 ——
   历史调用方 `from assemble_draft import RESOLUTION_MAP` 依旧可用（向后兼容）。

⚠️ 改这里的表要**同时**改任何另一处分辨率像素表（出图尺寸取自那里），
   两边必须逐项一致；`_tests/test_resolution_map.py` 在守这条关系。
"""

# 分辨率配置: 画布像素尺寸（支持竖屏/横屏/方屏）
#
# 9:16 / 16:9 一律取该档标准短边（480 / 720 / 1080）并按比例精确换算长边，
# 保证画布与横竖屏素材等比——不等比时剪映适配会产生轻微裁切或细黑边。
# 2026-09-15 修正: 原 720p=704x1248(比例 0.5641)、480p=480x864(比例 0.5556)，
# 与精确 9:16(0.5625) 分别偏 0.28% / 1.23%；现 720p=720x1280、480p=480x854。
# 1:1 / 3:4 / 4:3 各档原本即精确，未改动。
RESOLUTION_MAP = {
    "480p": {"9:16": (480, 854), "16:9": (854, 480), "1:1": (640, 640), "3:4": (648, 864), "4:3": (864, 648)},
    "720p": {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (1024, 1024), "3:4": (936, 1248), "4:3": (1248, 936)},
    "1080p": {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1440, 1440), "3:4": (1440, 1920), "4:3": (1920, 1440)},
}
DEFAULT_RESOLUTION = "720p"

DEFAULT_ASPECT_RATIO = "9:16"

# 视频比例「基准字号」表
# ⚠️ 字号**不可**用环境变量覆盖 —— 它们按画布比例硬编码在下面两张表里
#    （见 references/technical-rules.md §6）。历史上曾有 SUBTITLE_FONT_SIZE /
#    SUBTITLE_TRANSFORM_Y 两个环境变量，定义了却从未被引用（被这两张表旁路），
#    2026-09-26 删除以免误导。
# 📌 2026-10-02：**Y 轴已从本表移出**，位置改用下面的位置档位（POSITION_BANDS）表达。
#    目的：让 AI 只需回答「这段字放上/中/下」，坐标换算留在技能内 —— 平台安全区是
#    会随版本变的外部知识，不该让模型去记坐标。旧值（标题 600/550/700、字幕 -600/-550）
#    对应的实际落点已换算并记录在 position_to_transform_y() 的注释里。
ASPECT_RATIO_TITLE_STYLES = {
    "9:16": {"font_size": 16},
    "16:9": {"font_size": 10},
    "3:4": {"font_size": 16},
    "4:3": {"font_size": 12},
    "1:1": {"font_size": 14},
}

# 视频比例默认字幕样式（同样只留基准字号；AI 可用 size 档位在此之上乘 0.8 / 1.0 / 1.25）
ASPECT_RATIO_SUBTITLE_STYLES = {
    "9:16": {"font_size": 11},
    "16:9": {"font_size": 7},
    "3:4": {"font_size": 10},
    "4:3": {"font_size": 8},
    "1:1": {"font_size": 9},
}


# ==================== 标题 / 字幕的「位置」与「字号」档位 ====================
# 设计原则：**坐标不进契约，档位进契约**。
# AI 只决定「放上/中/下」「大/中/小」，具体坐标一律由本模块换算 —— 因为平台安全区
# 是**会变的外部知识**（抖音/视频号改版即变），让模型去记坐标必然记错。

# 位置 = 文字块**垂直中心**距画面顶部的比例。
#
# ⚠️ 口径提醒（2026-10-02 修正）：行业资料说的「字幕基线落在画面高 70~80%」指的是
#    **基线（文字底边）**，而本表存的是**文字块中心**，两者差半个字高（字高 6% 时约差 3%）。
#    行业 70~80% ⇒ 本表口径应为 67~77%。
#
# POSITION_BANDS = **三档通用兜底**（认不出画面比例时用）。取自竖屏口径：
#   · 顶部平台 UI（状态栏/搜索/标题）约占 10%；
#   · 底部平台 UI（文案/音乐条/按钮）约占 20%，三家最严到 25%；
#   · 行业共识「字幕绝不进底部 25%」。
POSITION_BANDS = {"top": 0.20, "center": 0.50, "bottom": 0.75}

# 各比例下的档位落点 —— **这才是默认值**（POSITION_BANDS 只是认不出比例时的兜底）。
#
# 为什么必须按比例分：底部禁区**不是跨比例通用的**。竖屏 9:16 底部叠着文案条/音乐条/
# 按钮（禁区 14~25%），而横屏 16:9 底部只有点一下才出现的播放器控件（约 5~8%），
# 方形 1:1 / 3:4 是「上下各留 10%」的官方边距。原先一套 20%/75% 走四个比例，
# 结果非竖屏文案一律偏高 3~13 个点（详见 `短视频文字位置调研.md`）。
#
# 取值 = 各比例行业区间的中值，逐项来源：
#   9:16 标题 20~35%（典型上方 1/3）→ 0.25 ｜ 文案 67~77% → 0.75
#   16:9 标题 15~30%                  → 0.22 ｜ 文案 82~88% → 0.85
#   1:1  标题 22~32%（Meta 官方 15~85%）→ 0.27 ｜ 文案 78~82% → 0.80
#   3:4  标题 28~33%（小红书上下留 10%）→ 0.30 ｜ 文案 80~85% → 0.82
#   4:3  同 16:9                      → 0.22 ｜ 文案 82~88% → 0.85
# center 恒 0.50：行业**没有**这一档（40~60% 属辅助信息位），保留作折中，不必按比例。
#
# 📌 2026-10-02 用户裁决：3:4 从 0.30 / 0.82 下调为 **0.22 / 0.80**。
#    理由一（标题）：0.30 的来源是小红书**封面图文**的主标题位（1080×1440 下 Y 300~600px，
#      中值 ≈31%），那是静态封面的排版（封面下方还要摆正文与标签）；本技能产出的是**视频**，
#      hook 标题的惯例是更贴上部（与 16:9 的 0.22 对齐）。
#    理由二（文案）：0.82 在**双行**文案时块底到 88.8%，而小红书红线是「上下各留 10%」
#      （即 ≤90%），只剩 1.3 个点余量，偏险；0.80 时双行块底 86.8%，余 3.2 个点。
#    口径提醒：小红书说的「上下各留 10%」是**内容边界红线**，本表存的是**文字块中心**，
#      故 0.22 的块顶（1 行 18% / 2 行 13%）离 10% 红线仍有 3~8 个点，并非"留了 22% 边距"。
#    ⚠️ "3:4" 与 "4:5" 是同一条小红书口径、值本应一致。本次**用户只指定改 3:4**，
#       故 4:5 暂保持 0.30 / 0.82；若后续要统一，两行应同时改。
ASPECT_POSITION_BANDS = {
    "9:16": {"top": 0.25, "center": 0.50, "bottom": 0.75},
    "16:9": {"top": 0.22, "center": 0.50, "bottom": 0.85},
    "4:3": {"top": 0.22, "center": 0.50, "bottom": 0.85},
    "1:1": {"top": 0.27, "center": 0.50, "bottom": 0.80},
    "3:4": {"top": 0.22, "center": 0.50, "bottom": 0.80},
    "4:5": {"top": 0.30, "center": 0.50, "bottom": 0.82},
}

# AI 写 plan 时容易混用中英文/近义词，一律归一
POSITION_ALIASES = {
    "上": "top", "顶部": "top", "上方": "top", "上部": "top", "upper": "top", "head": "top", "high": "top",
    "中": "center", "中间": "center", "居中": "center", "中部": "center", "middle": "center", "mid": "center",
    "下": "bottom", "底部": "bottom", "下方": "bottom", "下部": "bottom", "lower": "bottom", "foot": "bottom", "low": "bottom",
}

# 各轨的默认档位：成片惯例是标题在上、字幕在下；AI 不指定时按此走
# （**档位**是默认，具体落点再由 ASPECT_POSITION_BANDS 按比例取 —— 两层分开，
#   好处是「标题在上、字幕在下」这条叙事惯例不随比例变，变的只是坐标。）
DEFAULT_POSITION = {"subtitle": "bottom", "title": "top"}

# 字号档位 = 相对该比例基准字号的倍数。基准仍是上面两张表（不改既有观感，只给
# AI 一个 ±25% 的微调维度）：S 用于长文案/信息密集，L 用于标题与短强调句。
SIZE_SCALES = {"S": 0.80, "M": 1.00, "L": 1.25}
SIZE_ALIASES = {"小": "S", "中": "M", "大": "L", "small": "S", "medium": "M", "large": "L"}
DEFAULT_SIZE = "M"

# 剪映服务端 transform_y 的刻度：1333.33 该单位 = **半个画布高**
TRANSFORM_Y_UNIT = 1333.33

# 字号按**画布高**比例给（不是短边）—— 位置档位也是按画布高定义的，两者同一坐标系
# 才对得齐。下面这张表给的是**实际字形高度**（肉眼看到的那一坨字有多高）占画布高的
# 比例，取值来自行业共识：字幕 6~9% 画面高（TikTok / Reels / Shorts 教程一致口径）。
TARGET_GLYPH_RATIO = {"subtitle": 0.060, "title": 0.080}

# ⚠️ 但 ASS 的 Fontsize 是**em 尺寸**，不等于字形高度：中文字面只占 em 的一部分。
# 2026-10-02 四比例实测标定（`_test_text_position.py`，近白像素包围盒量字高）：
#     字号参数 = 画布高 × 6.02% → 实测字高 4.38%   比值 0.727
#     字号参数 = 画布高 × 7.97% → 实测字高 5.78%   比值 0.725
# 故取 0.726 作为换算系数（em → 字形高）。若换字体（RENDER_FONT）此值会漂，
# 重跑该测试即可重新标定。
GLYPH_HEIGHT_RATIO = 0.726


def normalize_position(value, track="subtitle"):
    """归一位置档位；空值/无法识别 → 该轨默认档位。"""
    raw = str(value or "").strip().lower()
    if not raw:
        return DEFAULT_POSITION.get(track, "bottom")
    if raw in POSITION_BANDS:
        return raw
    return POSITION_ALIASES.get(raw, DEFAULT_POSITION.get(track, "bottom"))


def normalize_size(value):
    """归一字号档位；空值/无法识别 → M。"""
    raw = str(value or "").strip()
    if not raw:
        return DEFAULT_SIZE
    if raw.upper() in SIZE_SCALES:
        return raw.upper()
    return SIZE_ALIASES.get(raw.lower(), DEFAULT_SIZE)


def size_scale(value):
    """字号档位 → 倍数。"""
    return SIZE_SCALES[normalize_size(value)]


def band_value(band, aspect_ratio=None):
    """档位 → 落点比例（文字块中心 / 画面高）。

    先查该比例自己的表（`ASPECT_POSITION_BANDS`），认不出比例或该比例表里没有这个
    档位，才回落通用的 `POSITION_BANDS`。**认不出比例回落到竖屏口径** —— 宁可偏保守
    也不抛错，位置错一档的代价远小于整条链路中断。
    """
    table = ASPECT_POSITION_BANDS.get(str(aspect_ratio or "").strip())
    if table and band in table:
        return table[band]
    return POSITION_BANDS[band]


def position_to_transform_y(position, track="subtitle", aspect_ratio=None):
    """位置档位 → 剪映（服务端 add_captions）的 transform_y。

    唯一依据：`pyJianYingDraft/segment.py` 中 `ClipSettings.transform_y` 的 docstring ——
    「垂直位移, 单位为半个画布高 …… 参考: 剪映导入的字幕似乎取此值为 -0.8」。
    由此：
        文字中心距顶比例 P ⇒ 相对画面中心的位移 = (0.5 - P) 个画布高
                           = (1 - 2P) 个「半画布高」
        transform_y = (1 - 2P) × 1333.33        （负值向下）
    校验（9:16）：P=0.25 → +666.7 ｜ P=0.50 → 0.0 ｜ P=0.75 → -666.7。

    与 2026-10-02 之前的硬编码值对照（均按上式反算）：
        标题 +600 → P 27.5%（9:16）、+550 → 29.4%（16:9）、+700 → 23.75%（3:4）
        字幕 -600 → P 72.5%（9:16）、-550 → 70.6%（3:4 / 1:1）
    即：旧字幕本就在推荐区间内，旧标题偏中、不够「顶部」。

    `aspect_ratio` 省略时按 `POSITION_BANDS`（竖屏口径）算 —— 调用方**应尽量传**，
    否则横屏/方形的文案会偏高 3~13 个点。
    """
    p = band_value(normalize_position(position, track), aspect_ratio)
    return (1.0 - 2.0 * p) * TRANSFORM_Y_UNIT


def ass_position_tag(position, track, canvas_w, canvas_h, aspect_ratio=None):
    """位置档位 → ASS **内联覆盖标签**（不含外层花括号）。

    为什么用 `\\pos` 而不是 Style 里的 Alignment+MarginV：ASS 的 Style 是**整条轨
    共用**的，而位置要能**逐条不同**（同一支片子里标题在上、字幕在下、个别镜头
    还要避让主体）。`\\pos` 可在每条 Dialogue 上单独覆盖，是最直接的表达。

    `\\an5` = 文字块中心对准 pos 点（水平、垂直都居中），所以 pos 直接取「文字块
    中心」的目标像素位置，不必再按字高折算边距。
    """
    cy = band_value(normalize_position(position, track), aspect_ratio) * canvas_h
    return "\\an5\\pos(%d,%d)" % (int(round(canvas_w / 2.0)), int(round(cy)))


def ass_font_px(track, canvas_h, size="M"):
    """ASS Fontsize（像素）= 画布高 × (目标字形高 / em→字形高系数) × 档位倍数。

    即：对外用「字要多大」（TARGET_GLYPH_RATIO，观感口径），对内换算成 libass 需要的
    em 尺寸 —— 否则会像 2026-10-02 之前那样，参数写着 6% 画面高、实际只有 4.4%。
    """
    want = TARGET_GLYPH_RATIO.get(track, TARGET_GLYPH_RATIO["subtitle"])
    return int(round(canvas_h * (want / GLYPH_HEIGHT_RATIO) * size_scale(size)))
