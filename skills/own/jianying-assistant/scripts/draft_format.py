# -*- coding: utf-8 -*-
"""剪映草稿结构知识表 —— 所有「与剪映版本相关」的常量集中在这一个文件里。

设计目的
--------
剪映没有 API、没有 changelog；它更新后草稿结构可能变，会让写出去的草稿「打开没事、效果全无」。
本文件把这类**易腐知识**（素材桶名 / 启用标记 / 资源 id / 节点附加字段 / 动作落点）全部外置成
一张可读、可 diff 的表。剪映升级导致某动作失效时，修复动作 = 改本文件里的几个值，不动逻辑代码。

事实基础（2026-10-01 实测，剪映 11.5.0.14471）
---------------------------------------------
1. 剪映自己的**模板骨架**是明文，位于 `<某草稿>/Timelines/<timeline_id>/template.tmp`，
   其中 `new_version` 是剪映模板代（本机 = `75.0.0`，旧草稿 = `69.0.0`）。
   它的 `materials` 键集合 = 该版本剪映认可的**素材桶名全表**，是免费、自动、随版本更新的词表。
2. 对照两个模板代可见版本演进：`69` 代用桶 `masks`，`75` 代**删掉 `masks`、改为 `common_mask`**。
   ⇒ 这正是 P0 实测「pyJianYingDraft 写的蒙版在剪映 11.5 不渲染」的结构根因（它按 5.9/6.9 写 `masks`）。
3. 剪映打开并保存草稿后：
   - `draft_content.json` **被加密**（无法读回结构），
   - `draft_meta_info.json` 也被加密，
   - 但会在 `.backup/<时间戳>_<hash>.load.bak` 留一份**明文**快照
     —— 它是「**上一次保存**的内容」（滞后一拍），格式维护的观测窗口见 `references/draft-maintenance.md`。
4. 剪映 11.x 的蒙版正确结构（用户目视实测通过）：
   桶名 `common_mask` + segment `enable_video_mask: true` + 新 `resource_id` + 节点带
   `category/category_name/category_id/text_config`；**不复制资源包也生效**（剪映自己从 Cache 取）。

用法
----
    from draft_format import (select_profile, detect_jianying_profile,
                              build_mask_node, upgrade_masks, validate_buckets)

    prof = select_profile()                       # 按本机剪映模板自动选表
    node = build_mask_node(mid, "circle", size=0.8, profile=prof)
    warnings = upgrade_masks(doc, prof)           # 把 pyJianYingDraft 的旧蒙版升级为档案形态

命令行自检：
    <python> draft_format.py            # 打印本机剪映档案、词表、蒙版表
"""

from __future__ import annotations

import json
import os
import sys

US_PER_SEC = 1000000

# 草稿根：优先环境变量 CAPCUT_MATE_DRAFT_DIR；未设置时由下载脚本自动探测，不在此写死本机路径
DEFAULT_DRAFT_ROOT = os.environ.get("CAPCUT_MATE_DRAFT_DIR") or None


# ===========================================================================
# 一、素材桶名词表（采集自剪映自己的 template.tmp，非人工猜测）
# ===========================================================================

# 剪映 11.x 模板代（new_version=75.0.0）
BUCKET_VOCAB_75 = [
    "ai_text_effects", "ai_translates", "audio_balances", "audio_effects", "audio_fades",
    "audio_pannings", "audio_pitch_shifts", "audio_track_indexes", "audios", "beats",
    "canvases", "chromas", "color_curves", "common_mask", "digital_human_model_dressing",
    "digital_humans", "drafts", "effects", "flowers", "green_screens", "handwrites", "hsl",
    "hsl_curves", "images", "log_color_wheels", "loudnesses", "manual_beautys",
    "manual_deformations", "material_animations", "material_colors", "multi_language_refs",
    "placeholder_infos", "placeholders", "plugin_effects", "primary_color_wheels",
    "realtime_denoises", "shapes", "smart_crops", "smart_relights", "sound_channel_mappings",
    "speeds", "stickers", "tail_leaders", "text_templates", "texts", "time_marks",
    "transitions", "video_effects", "video_radius", "video_shadows", "video_strokes",
    "video_trackings", "videos", "vocal_beautifys", "vocal_separations",
]

# 旧模板代（new_version=69.0.0）：注意它用 masks、且没有 common_mask
BUCKET_VOCAB_69 = [
    "audio_balances", "audio_effects", "audio_fades", "audios", "beats", "canvases", "chromas",
    "color_curves", "drafts", "effects", "handwrites", "hsl", "images", "log_color_wheels",
    "manual_deformations", "masks", "material_animations", "placeholders", "plugin_effects",
    "primary_color_wheels", "realtime_denoises", "sound_channel_mappings", "speeds", "stickers",
    "tail_leaders", "text_templates", "texts", "transitions", "video_effects",
    "video_trackings", "videos",
]


# ===========================================================================
# 二、蒙版知识（11.x 正确结构；P0 实测通过）
# ===========================================================================

# 蒙版类型 → (剪映 11.x resource_id, resource_type)
# 旧 5.9 的圆形 id `6791700663249146381` 已废弃，在 11.5 下不渲染。
MASK_RESOURCE_11 = {
    "circle":    ("7356934080102928946", "circle"),
    "rectangle": ("7356934318301647410", "rectangle"),
    "linear":    ("7356933362960831003", "linear"),
    "mirror":    ("7356933823327638042", "mirror"),
    "pentagram": ("7416258989467374091", "pentagram"),   # 星形（旧写法 geometric_shape）
    "heart":     ("7416258912162157068", "heart"),
}

# 旧代（5.9/6.9）resource_id：只在逆向旧草稿时用，写新草稿不要用
MASK_RESOURCE_59 = {
    "circle": ("6791700663249146381", "geometric_shape"),
}

# 中文别名 → 内部类型名（AI 写 edit_plan 时可能用中文）
MASK_TYPE_ALIASES = {
    "圆形": "circle", "circle": "circle",
    "矩形": "rectangle", "长方形": "rectangle", "rectangle": "rectangle",
    "线性": "linear", "linear": "linear",
    "镜面": "mirror", "mirror": "mirror",
    "星形": "pentagram", "五角星": "pentagram", "pentagram": "pentagram", "star": "pentagram",
    "爱心": "heart", "心形": "heart", "heart": "heart",
}

MASK_DISPLAY_NAME = {
    "circle": "圆形", "rectangle": "矩形", "linear": "线性",
    "mirror": "镜面", "pentagram": "星形", "heart": "爱心",
}

# 11.x 原生 mask 节点必须带的分类字段（缺了剪映不认）
MASK_NODE_FIELDS_11 = {
    "type": "mask",
    "category": "video",
    "category_name": "基础",
    "category_id": "jichu",
    "text_config": {"align_type": 15},
}


# ===========================================================================
# 三、结构档案（按剪映模板代选表）
# ===========================================================================

PROFILE_11 = {
    "key": "75",
    "label": "剪映 11.x（本机实测基线，template new_version=75.0.0）",
    "template_new_versions": ["75.0.0"],
    "bucket_vocab": BUCKET_VOCAB_75,
    "mask_bucket": "common_mask",
    "legacy_mask_bucket": "masks",
    "segment_mask_flag": "enable_video_mask",     # 写入 True = 剪映 UI 的「勾选启用蒙版」
    "mask_node_fields": MASK_NODE_FIELDS_11,
    "mask_resource_table": MASK_RESOURCE_11,
    "mask_needs_resource_package": False,         # 实测：剪映自己从 Cache/effect 取，无需随草稿打包
    "keyframe_location": "segment.common_keyframes",
    "filter_location": 'materials.effects[type="filter"]',
    "verified": True,
}

PROFILE_69 = {
    "key": "69",
    "label": "剪映 6.9 及更早（旧结构：masks 桶、无启用标记）",
    "template_new_versions": ["69.0.0"],
    "bucket_vocab": BUCKET_VOCAB_69,
    "mask_bucket": "masks",
    "legacy_mask_bucket": None,
    "segment_mask_flag": None,
    "mask_node_fields": {},
    "mask_resource_table": MASK_RESOURCE_59,
    "mask_needs_resource_package": True,
    "keyframe_location": "segment.common_keyframes",
    "filter_location": 'materials.effects[type="filter"]',
    "verified": False,
}

PROFILES = {"75": PROFILE_11, "69": PROFILE_69}
DEFAULT_PROFILE_KEY = "75"

# 动作 → 落点（写草稿/校验时查这张表，避免散落在逻辑里）
ACTION_PLACEMENT = {
    "video":       {"segment": "video track segment", "material_bucket": "videos"},
    "image":       {"segment": "video track segment", "material_bucket": "images"},
    "audio":       {"segment": "audio track segment", "material_bucket": "audios"},
    "transition":  {"segment_field": "extra_material_refs", "material_bucket": "transitions"},
    "keyframe":    {"segment_field": "common_keyframes", "note": "顶层 keyframes 8 桶恒空是正常的"},
    "filter":      {"segment_field": "extra_material_refs", "material_bucket": "effects",
                    "note": '镜头级滤镜写在 materials.effects 且 type="filter"；materials.filters 只服务独立滤镜轨'},
    "animation":   {"segment_field": "extra_material_refs", "material_bucket": "material_animations"},
    "mask":        {"segment_field": "enable_video_mask + extra_material_refs", "material_bucket": "common_mask"},
    "text":        {"segment": "text track segment", "material_bucket": "texts"},
    "fade":        {"material_bucket": "audio_fades"},
}


# ===========================================================================
# 四、选表 / 探测
# ===========================================================================

def select_profile(new_version=None, *, strict=False):
    """按**剪映模板代**选结构档案。

    ⚠️ 只接受剪映模板（`template.tmp`）的 `new_version`，形如 `75.0.0` / `69.0.0`。
    注意它**不是**剪映的营销版本号（剪映 11.5 的模板代是 75.0.0），也**不能**和
    pyJianYingDraft 自己写的 `110.0.0` 换算 —— 那是另一套口径，喂进来只会误判，
    所以这种值一律按默认档案处理并告警。

    返回 (profile, [warning...])；未知/异口径**绝不静默**，一定带告警。
    """
    warns = []
    if new_version is None:
        return PROFILES[DEFAULT_PROFILE_KEY], ["未提供剪映模板代，按默认档案 %s 处理" % DEFAULT_PROFILE_KEY]

    raw = str(new_version).strip()
    # 精确命中：模板代字面量（75.0.0）或档案 key（75）
    for prof in PROFILES.values():
        if raw in (prof.get("template_new_versions") or []) or raw == prof["key"]:
            return prof, warns

    major = _major(raw)
    if major is None:
        return PROFILES[DEFAULT_PROFILE_KEY], ["无法解析剪映模板代 %r，按默认档案处理" % (raw,)]

    if major >= 100:
        warns.append(
            "版本号 %s 不是剪映模板代口径（模板代形如 75.0.0）—— 常见来源是 pyJianYingDraft "
            "自己写的 110.0.0。按默认档案 %s 处理；若想按真实代选表，请传本机模板里的 new_version。"
            % (raw, DEFAULT_PROFILE_KEY)
        )
        return PROFILES[DEFAULT_PROFILE_KEY], warns

    known = sorted(int(k) for k in PROFILES)
    if major > max(known):
        warns.append(
            "剪映模板代 %s 高于本表已验证的最高代 %s —— 结构可能已变，本次按 %s 代档案写入。"
            "建议跑 selftest_draft.py --make 生成探针草稿做一次兼容性自检。"
            % (raw, max(known), DEFAULT_PROFILE_KEY)
        )
        return PROFILES[DEFAULT_PROFILE_KEY], warns

    warns.append("剪映模板代 %s 低于本表最低代 %s，按 %s 代旧结构写入"
                 % (raw, min(known), str(min(known))))
    return PROFILES[str(min(known))], warns


def _major(new_version):
    """取版本串的主数字；非数字返回 None（**不做跨口径换算**）。"""
    if isinstance(new_version, (int, float)):
        return int(new_version)
    if not isinstance(new_version, str):
        return None
    head = new_version.strip().split(".")[0]
    return int(head) if head.isdigit() else None


def scan_jianying_templates(draft_root=None, max_depth=4):
    """扫描草稿根下剪映自己写的明文模板骨架，返回 [{path, new_version, buckets}]。

    只认明文可解析的 `template.tmp`（剪映新建/保存草稿时产生，天然带版本代）。
    `template-2.tmp` 是同一内容的副本，跳过以免重复。
    """
    root = draft_root or DEFAULT_DRAFT_ROOT
    out = []
    if not root or not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        top = os.path.join(root, name)
        if not os.path.isdir(top) or name.startswith("."):
            continue
        for cur, dirs, files in os.walk(top):
            if ".recycle_bin" in cur or ".backup" in cur:
                continue
            if cur[len(top):].count(os.sep) > max_depth:
                dirs[:] = []
                continue
            for fn in files:
                if fn != "template.tmp":
                    continue
                p = os.path.join(cur, fn)
                rec = _read_plain_json(p)
                if not isinstance(rec, dict):
                    continue
                buckets = sorted((rec.get("materials") or {}).keys())
                out.append({
                    "path": p,
                    "draft": name,
                    "new_version": rec.get("new_version"),
                    "bucket_count": len(buckets),
                    "buckets": buckets,
                })
    return out


def detect_jianying_profile(draft_root=None, extra_roots=None):
    """探测本机剪映结构代：取样本里出现次数最多的模板 new_version 为结论。

    先看 `draft_root`，没有样本再看剪映自己的默认草稿根 —— 因为写草稿的目标目录可能
    是个全新目录（例如 `--draft-root` 指向别处），而剪映的模板代应当以**本机剪映**为准。

    返回 (profile, evidence_dict)，evidence 里含词表来源与样本数，便于写进自检报告。
    """
    roots = []
    for r in [draft_root] + list(extra_roots or []) + [os.environ.get("CAPCUT_MATE_DRAFT_DIR"),
                                                       DEFAULT_DRAFT_ROOT]:
        if r and r not in roots:
            roots.append(r)

    samples, used_root = [], None
    for r in roots:
        samples = scan_jianying_templates(r)
        if samples:
            used_root = r
            break
    counts = {}
    for s in samples:
        nv = s.get("new_version")
        if nv:
            counts.setdefault(nv, []).append(s)
    if not counts:
        prof, warns = select_profile(None)
        return prof, {"source": "无剪映模板样本（草稿根为空或剪映未写过）",
                      "new_version": None, "samples": 0, "warnings": warns}

    # 样本最多的那个 new_version 视为本机当前代
    nv = sorted(counts, key=lambda k: -len(counts[k]))[0]
    prof, warns = select_profile(nv)
    return prof, {
        "source": "剪映 template.tmp",
        "new_version": nv,
        "samples": len(counts[nv]),
        "sample_path": counts[nv][0]["path"],
        "scanned_root": used_root,
        "warnings": warns,
    }


def _read_plain_json(path):
    """读明文 JSON；加密/损坏返回 None。"""
    try:
        with open(path, "rb") as f:
            if f.read(1) != b"{":
                return None
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# ===========================================================================
# 五、蒙版节点构造 / 升级
# ===========================================================================

def normalize_mask_type(type_name):
    """中文别名 / 英文名 / MaskType 枚举 → 内部类型名；未知返回 None。"""
    if type_name is None:
        return None
    if hasattr(type_name, "name"):        # pyJianYingDraft 的 MaskType 枚举
        type_name = type_name.name
    key = str(type_name).strip()
    return MASK_TYPE_ALIASES.get(key) or MASK_TYPE_ALIASES.get(key.lower())


def build_mask_node(mask_id, mask_type, *, size=0.5, center_x=0.0, center_y=0.0, rotation=0.0,
                    feather=0.0, invert=False, rect_width=None, round_corner=None, profile=None):
    """按档案构造一个剪映能认的 mask 节点。

    `config` 采用实测过的归一化包围框口径：width/height = 蒙版尺寸（占画面比例）。
    返回 (node_dict, warnings)。
    """
    prof = profile or PROFILES[DEFAULT_PROFILE_KEY]
    mtype = normalize_mask_type(mask_type)
    warns = []
    if mtype is None:
        warns.append("未知蒙版类型 %r，退回圆形" % (mask_type,))
        mtype = "circle"

    table = prof["mask_resource_table"]
    if mtype not in table:
        warns.append("档案 %s 未收录蒙版类型 %s，用圆形代替" % (prof["key"], mtype))
        mtype = "circle"
    rid, rtype = table[mtype]

    w = float(size) if rect_width is None else float(rect_width)
    h = float(size)
    node = {"id": mask_id}
    node.update(prof["mask_node_fields"])
    node["name"] = MASK_DISPLAY_NAME.get(mtype, mtype)
    node["resource_type"] = rtype
    node["resource_id"] = rid
    node["config"] = {
        "aspectRatio": 1.0,
        "centerX": float(center_x),
        "centerY": float(center_y),
        "width": w,
        "height": h,
        "rotation": float(rotation),
        "invert": bool(invert),
        "feather": float(feather),
        "roundCorner": float(round_corner or 0.0),
    }
    return node, warns


def upgrade_masks(doc, profile=None, *, mask_types=None):
    """把草稿里「旧结构蒙版」就地升级为档案要求的形态。

    处理内容（P0 实测的必要项）：
      1. `materials.<旧桶>` → `materials.<档案桶>`（11.x: masks → common_mask）
      2. mask 节点补齐 category / category_name / category_id / text_config 与正确的 resource_id
      3. 引用这些蒙版的 segment 补 `enable_video_mask: true`
      4. 清理档案里已废弃的旧桶（避免同 id 出现在两个桶里）

    参数 mask_types：{mask_id: 类型名}，用于决定 resource_id；缺省时按节点里已有的
    中文 `name` 推测，仍认不出则按圆形处理并在返回值里告警。

    返回 warnings 列表（空 = 无异常）。
    """
    prof = profile or PROFILES[DEFAULT_PROFILE_KEY]
    warns = []
    target = prof["mask_bucket"]
    legacy = prof["legacy_mask_bucket"]
    mats = doc.setdefault("materials", {})

    # 旧桶无论空否都清掉：该代已删除这个桶，留着（即便是空数组）会被结构校验判成「用了废弃桶」
    legacy_items = []
    if legacy and isinstance(mats.get(legacy), list):
        legacy_items = mats.pop(legacy) or []
    target_items = mats.get(target) if isinstance(mats.get(target), list) else []
    pool = list(target_items) + list(legacy_items)
    mats.setdefault(target, target_items)
    if not pool:
        return warns

    mask_types = dict(mask_types or {})
    new_nodes = []
    for node in pool:
        mid = node.get("id")
        if not mid:
            warns.append("丢弃无 id 的蒙版节点")
            continue
        mtype = mask_types.get(mid) or normalize_mask_type(node.get("name")) or \
            normalize_mask_type(node.get("resource_type"))
        if mtype is None:
            warns.append("蒙版 %s 类型未识别（name=%r resource_type=%r），按圆形处理"
                         % (mid, node.get("name"), node.get("resource_type")))
            mtype = "circle"

        cfg = dict(node.get("config") or {})
        size = cfg.get("height") or cfg.get("width") or 0.5
        # 旧结构里 size 可能记在别处，保底 0.5
        built, w2 = build_mask_node(
            mid, mtype,
            size=size,
            center_x=cfg.get("centerX", 0.0),
            center_y=cfg.get("centerY", 0.0),
            rotation=cfg.get("rotation", 0.0),
            feather=cfg.get("feather", 0.0),
            invert=cfg.get("invert", False),
            rect_width=cfg.get("width") or None,
            round_corner=cfg.get("roundCorner"),
            profile=prof,
        )
        warns.extend(w2)
        if node.get("path") and not prof["mask_needs_resource_package"]:
            # 档案说不需要资源包：保留他人写的 path（无害），但不再新造
            built["path"] = node["path"]
        new_nodes.append(built)

    mats[target] = new_nodes
    if legacy:
        mats.pop(legacy, None)

    # 让引用蒙版的 segment 打开启用开关
    flag = prof["segment_mask_flag"]
    if flag:
        ids = {n["id"] for n in new_nodes}
        for seg in _iter_segments(doc):
            refs = set(seg.get("extra_material_refs") or [])
            if refs & ids:
                seg[flag] = True
    return warns


def _iter_segments(doc):
    for t in (doc.get("tracks") or []):
        for s in (t.get("segments") or []):
            yield s


# ===========================================================================
# 六、结构校验（供 write_draft / selftest_draft 使用）
# ===========================================================================

def validate_buckets(doc, profile=None):
    """检查草稿用到的素材桶是否都在剪映该版本的词表内。

    返回 (unknown, missing)：unknown = 用了但词表里没有的桶（可能已废弃/拼错）；
    missing = 档案词表里有、草稿里没有的桶（正常，仅统计，不报错）。
    """
    prof = profile or PROFILES[DEFAULT_PROFILE_KEY]
    vocab = set(prof["bucket_vocab"])
    used = set((doc.get("materials") or {}).keys())
    known = set(PROFILES["69"]["bucket_vocab"]) | set(PROFILES["75"]["bucket_vocab"])
    # 语料内已知但不在当前代词表的桶：多为「该代已删除」→ 重点告警
    dropped = sorted(used & (known - vocab))
    unknown = sorted(used - known)
    return unknown, dropped


def mask_bucket_status(doc, profile=None):
    """返回 (目标桶数量, 旧桶数量)，用于自检打印。"""
    prof = profile or PROFILES[DEFAULT_PROFILE_KEY]
    mats = doc.get("materials") or {}
    n_target = len(mats.get(prof["mask_bucket"]) or [])
    n_legacy = len(mats.get(prof["legacy_mask_bucket"]) or []) if prof["legacy_mask_bucket"] else 0
    return n_target, n_legacy


# ===========================================================================
# 命令行：打印本机档案（维护时的第一条命令）
# ===========================================================================

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    root = DEFAULT_DRAFT_ROOT
    if argv and argv[0] not in ("-h", "--help"):
        root = argv[0]

    print("剪映草稿结构档案自检")
    print("  草稿根: %s" % root)
    prof, ev = detect_jianying_profile(root)
    print("  探测来源: %s" % ev["source"])
    print("  剪映模板代: %s（样本 %s 份）" % (ev.get("new_version"), ev.get("samples")))
    if ev.get("sample_path"):
        print("  样本: %s" % ev["sample_path"])
    for w in ev.get("warnings") or []:
        print("  [WARN] %s" % w)
    print("  采用档案: %s —— %s" % (prof["key"], prof["label"]))
    print("  蒙版桶: %s（旧桶 %s）  启用标记: %s  需资源包: %s"
          % (prof["mask_bucket"], prof["legacy_mask_bucket"],
             prof["segment_mask_flag"], prof["mask_needs_resource_package"]))
    print()
    print("  剪映该代素材桶词表（%d 个）:" % len(prof["bucket_vocab"]))
    for i in range(0, len(prof["bucket_vocab"]), 4):
        print("    " + "  ".join("%-24s" % b for b in prof["bucket_vocab"][i:i + 4]))
    print()
    print("  蒙版 resource_id 表:")
    for k, (rid, rt) in prof["mask_resource_table"].items():
        print("    %-10s %-20s %s" % (k, rid, rt))
    print()
    print("  动作落点表:")
    for k, v in ACTION_PLACEMENT.items():
        print("    %-11s %s" % (k, json.dumps(v, ensure_ascii=False)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
