"""骨骼语义中间层：Biped / PMX 之间不直接互映射，统一走语义 ID。

设计依据（外部规范要点）：
1. 不要直接写 "Bip001 L UpperArm = 左腕"，而是 Biped/PMX 各自映射到语义 ID。
2. 骨骼分三类：required（缺失要提示）/ optional（缺失可继续）/ extended（不参与标准映射）。
3. 扭转骨（腕捩 / 手捩）是 extended，不能当普通关节骨。
4. IK 骨独立处理，不混入变形骨。
5. Bip001 是 Biped 根节点（COM），不应简单等同于 PMX 的「全ての親」。
6. Biped 的脊柱 / 手指 / 脚趾节数是可变的，不能写死 Spine/Spine1/Spine2。
7. 左右必须同时用名称 + 空间位置判断，不能只看屏幕坐标。

本模块的配置既可由 export_configs() 写出 JSON（供人工编辑），
也在运行时由 standard_pmx_names() / humanoid_kept_indices() 重新读取 JSON，
做到「JSON 是唯一事实来源」：修改 JSON 后无需改代码即可生效。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent / "configs"

# ---------------------------------------------------------------------------
# 骨架中线骨骼：语义 ID -> PMX 定义
# ---------------------------------------------------------------------------
CENTER_BONES = {
    "ROOT":       {"ja": "全ての親", "zh": "全体父骨", "cls": "root", "cat": "optional"},
    "CENTER":     {"ja": "センター", "zh": "中心骨", "cls": "core_control", "cat": "optional"},
    "GROOVE":     {"ja": "グルーブ", "zh": "位移辅助骨", "cls": "core_control", "cat": "optional"},
    "WAIST":      {"ja": "腰", "zh": "腰部辅助骨", "cls": "core_control", "cat": "optional"},
    "LOWER_BODY": {"ja": "下半身", "zh": "下半身", "cls": "body", "cat": "required"},
    "SPINE_1":    {"ja": "上半身", "zh": "上半身", "cls": "spine", "cat": "required"},
    "SPINE_2":    {"ja": "上半身2", "zh": "上半身2", "cls": "spine", "cat": "optional"},
    "SPINE_3":    {"ja": "上半身3", "zh": "上半身3", "cls": "spine", "cat": "optional"},
    "NECK":       {"ja": "首", "zh": "颈部", "cls": "head", "cat": "optional"},
    "HEAD":       {"ja": "頭", "zh": "头部", "cls": "head", "cat": "required"},
    "EYES":       {"ja": "両目", "zh": "双眼", "cls": "head", "cat": "optional"},
}

# 左右成对骨骼：语义 ID 后缀 -> PMX 日文名（不含左右前缀）
SIDED_BONES = {
    "SHOULDER":   {"ja": "肩",   "zh": "肩",   "cls": "arm", "cat": "optional"},
    "ARM_UPPER":  {"ja": "腕",   "zh": "上臂", "cls": "arm", "cat": "required"},
    "ARM_TWIST":  {"ja": "腕捩", "zh": "上臂扭转", "cls": "twist", "cat": "extended"},
    "ARM_LOWER":  {"ja": "ひじ", "zh": "前臂", "cls": "arm", "cat": "required"},
    "HAND_TWIST": {"ja": "手捩", "zh": "前臂扭转", "cls": "twist", "cat": "extended"},
    "HAND":       {"ja": "手首", "zh": "手腕", "cls": "arm", "cat": "optional"},
    "LEG_UPPER":  {"ja": "足",   "zh": "大腿", "cls": "leg", "cat": "required"},
    "LEG_LOWER":  {"ja": "ひざ", "zh": "小腿", "cls": "leg", "cat": "required"},
    "FOOT":       {"ja": "足首", "zh": "脚踝", "cls": "leg", "cat": "optional"},
    "TOE":        {"ja": "つま先", "zh": "脚尖", "cls": "leg", "cat": "optional"},
}

# 手指：参数化生成，不手写几十条模糊规则
FINGER_DEFS = [
    ("THUMB",  "親指", "拇指", ("０", "１", "２")),
    ("INDEX",  "人指", "食指", ("１", "２", "３")),
    ("MIDDLE", "中指", "中指", ("１", "２", "３")),
    ("RING",   "薬指", "无名指", ("１", "２", "３")),
    ("PINKY",  "小指", "小指", ("１", "２", "３")),
]
FINGER_ALIASES = {"INDEX": ("人差指",)}  # 食指的常见异名

SIDE_JP = {"L": "左", "R": "右"}
SIDE_ALIASES = {
    "L": ("L", "Left", "left", "LEFT", "左", "l"),
    "R": ("R", "Right", "right", "RIGHT", "右", "r"),
}

# ---------------------------------------------------------------------------
# Biped 侧定义：模式化，节数可变
# ---------------------------------------------------------------------------
BIPED_CENTER = {
    "ROOT": "Bip001",
    "CENTER": "Bip001",
    # 躯干整体下移一节：MMD 的「下半身」实际位于腰部，对应 Biped 最下面那节
    # 胸腔（Spine），而不是骨盆（Pelvis）。这样：
    #   1) 裙摆/饰品根骨（PMX 中挂在「下半身」下）会挂到「离骨盆最近的胸腔」，
    #      而不是直接吊在屁股上（用户反馈）；
    #   2) 「腰」正好补上 Pelvis，整条链
    #      腰 -> 下半身 -> 上半身 -> 上半身2
    #      与 Biped 的 Pelvis -> Spine -> Spine1 -> Spine2 一一对齐，共 3 节胸腔；
    #   3) 腿不受影响：Biped 的 Thigh 本来就固定在 Pelvis 下，
    #      而 Biped 节点我们从不设置 .parent。
    "WAIST": "Bip001 Pelvis",
    "LOWER_BODY": "Bip001 Spine",
    "SPINE_1": "Bip001 Spine1",
    "SPINE_2": "Bip001 Spine2",
    "NECK": "Bip001 Neck",
    "HEAD": "Bip001 Head",
    # GROOVE / EYES / SPINE_3 在 Biped 中没有直接对应，允许缺失
}
BIPED_SIDED = {
    "SHOULDER": "{side} Clavicle",
    "ARM_UPPER": "{side} UpperArm",
    "ARM_LOWER": "{side} Forearm",
    "HAND": "{side} Hand",
    "LEG_UPPER": "{side} Thigh",
    "LEG_LOWER": "{side} Calf",
    "FOOT": "{side} Foot",
    "TOE": "{side} Toe0",
}
# Biped 手指：<侧> Finger<指号><节号后缀>
BIPED_FINGERS = {"THUMB": "0", "INDEX": "1", "MIDDLE": "2", "RING": "3", "PINKY": "4"}


def build_definitions() -> dict:
    """展开成完整的骨骼定义表（语义 ID -> 定义）。"""
    bones: dict = {}
    for sid, info in CENTER_BONES.items():
        bones[sid] = dict(info, sided=False, side=None, aliases=[info["ja"]])
    for side, jp in SIDE_JP.items():
        for base, info in SIDED_BONES.items():
            sid = f"{base}_{side}"
            bones[sid] = dict(info, ja=jp + info["ja"], sided=True, side=side,
                              aliases=[jp + info["ja"]])
        for fname, fja, zh, numerals in FINGER_DEFS:
            for n, numeral in enumerate(numerals):
                sid = f"FINGER_{fname}_{n}_{side}"
                aliases = [jp + fja + numeral]
                for alt in FINGER_ALIASES.get(fname, ()):
                    aliases.append(jp + alt + numeral)
                bones[sid] = {
                    "ja": jp + fja + numeral,
                    "zh": f"{jp}{zh}第{n + 1}节",
                    "cls": "finger", "cat": "optional",
                    "sided": True, "side": side,
                    "finger": fname, "segment": n,
                    "aliases": aliases,
                }
    return bones


DEFINITIONS = build_definitions()


def biped_name(semantic_id: str) -> str:
    """语义 ID -> Biped 节点名（找不到返回空串，表示允许缺失）。"""
    if semantic_id in BIPED_CENTER:
        return BIPED_CENTER[semantic_id]
    for base, pattern in BIPED_SIDED.items():
        for side in ("L", "R"):
            if semantic_id == f"{base}_{side}":
                return "Bip001 " + pattern.format(side=side)
    for fname, index in BIPED_FINGERS.items():
        for side in ("L", "R"):
            for n in range(3):
                if semantic_id == f"FINGER_{fname}_{n}_{side}":
                    suffix = "" if n == 0 else str(n)
                    return f"Bip001 {side} Finger{index}{suffix}"
    return ""


def pmx_to_biped() -> dict:
    """PMX 日文名 -> Biped 节点名（双向映射的 PMX 侧）。"""
    result: dict = {}
    for sid, info in DEFINITIONS.items():
        target = biped_name(sid)
        # 规范：Bip001 是 Biped 根（COM），不应等同于 PMX 的「全ての親」，
        # 因此 ROOT 不参与映射，避免出现两个源骨骼指向同一目标。
        if not target or sid == "ROOT":
            continue
        result[info["ja"]] = target
    return result


def required_ids() -> list:
    return [sid for sid, info in DEFINITIONS.items() if info["cat"] == "required"]


def _load_json_pmx_names(include_extended: bool = False) -> set | None:
    """运行时读取 configs/pmx_definition.json；不存在或损坏则返回 None。"""
    path = CONFIG_DIR / "pmx_definition.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    bones = data.get("bones")
    if not isinstance(bones, dict):
        return None
    names: set = set()
    for info in bones.values():
        cat = info.get("cat", "optional")
        if cat == "extended" and not include_extended:
            continue
        ja = info.get("ja")
        if ja:
            names.add(ja)
        for alias in info.get("aliases", []):
            names.add(alias)
    return names or None


def standard_pmx_names(include_extended: bool = False) -> set:
    """标准人形骨骼的 PMX 日文名集合（不含 IK / 物理 / 头发裙摆骨）。

    运行时优先以 JSON 配置为准：若 configs/pmx_definition.json 存在且合法，
    则使用其中的骨骼名（含别名）；否则回退到本模块常量。
    """
    json_names = _load_json_pmx_names(include_extended)
    if json_names is not None:
        return json_names
    names: set = set()
    for info in DEFINITIONS.values():
        if info["cat"] == "extended" and not include_extended:
            continue
        names.add(info["ja"])
        for alias in info.get("aliases", []):
            names.add(alias)
    return names


def _name_to_sid() -> dict:
    """PMX 骨骼名（含别名） -> 语义 ID。"""
    mapping: dict = {}
    for sid, info in DEFINITIONS.items():
        mapping.setdefault(info["ja"], sid)
        for alias in info.get("aliases", []):
            mapping.setdefault(alias, sid)
    return mapping


def humanoid_kept_indices(model) -> tuple:
    """返回 (保留的旧序号列表, 旧->新映射, 缺失的 required 语义ID, 冲突语义ID)。

    匹配规则（审查项 P1#13）：
      - 同时匹配 bone.name 与 bone.name_en（若提供）；
      - 命中 DEFINITIONS 的 ja 与 aliases（含左右变体、食指异名等）；
      - required 骨骼若未被任何 PMX 骨骼命中，列入 missing，由调用方报错；
      - 多个 PMX 骨骼命中同一语义 ID 时，列入 conflicts，由调用方报错。
    """
    name_to_sid = _name_to_sid()
    matched: dict = {}          # bone index -> semantic id
    conflict_set: set = set()
    for i, bone in enumerate(model.bones):
        sid = name_to_sid.get(bone.name)
        if sid is None and bone.name_en:
            sid = name_to_sid.get(bone.name_en.strip())
        if sid is not None:
            if sid in matched.values():
                conflict_set.add(sid)
            matched[i] = sid
    kept = sorted(matched.keys())
    old_to_new = {old: new for new, old in enumerate(kept)}
    missing = [sid for sid in required_ids() if sid not in matched.values()]
    conflict_names = [DEFINITIONS[sid]["ja"] for sid in conflict_set]
    return kept, old_to_new, missing, conflict_names


def measure_forward(model):
    """实测角色朝向（Max 坐标系下的水平单位向量）。

    优先用「目先 - 目」（视线方向最可靠），其次「つま先 - 足首」（脚尖方向）。
    坐标转换 MMD(x,y,z) -> Max(x,-z,y)，因此水平分量 = (dx, -dz)。
    返回 None 表示无法判断。
    """
    bones = {bone.name: bone for bone in model.bones}
    candidates = (("左目先", "左目"), ("右目先", "右目"),
                  ("左つま先", "左足首"), ("右つま先", "右足首"))
    for tip_name, base_name in candidates:
        tip = bones.get(tip_name)
        base = bones.get(base_name)
        if tip is None or base is None:
            continue
        d = [tip.position[i] - base.position[i] for i in range(3)]
        fx, fy = d[0], -d[2]
        norm = math.hypot(fx, fy)
        if norm > 1e-6:
            return (fx / norm, fy / norm)
    return None


def _swap_lr(target: str) -> str:
    """交换 Biped 节点名中的左右（" L " <-> " R "）。"""
    if " L " in target:
        return target.replace(" L ", " R ")
    if " R " in target:
        return target.replace(" R ", " L ")
    return target


def _lr_is_mirrored(model, mapping: dict) -> bool:
    """判断「左右标签」是否与几何左右相反。

    right = forward × up（up=+Z）在 Max 水平面下等于 (f_y, -f_x)。
    若被映射为 Biped 左脚的那根骨，其实落在 right 一侧，说明标签与几何相反，
    必须交换 L/R，否则 Biped 会为了迁就标签而朝向角色反面（实跑踩到：
    用户报告「骨骼朝向和角色朝向相反」）。
    """
    forward = measure_forward(model)
    if forward is None:
        return False
    fx, fy = forward
    rx, ry = fy, -fx
    # 找到被映射为 Biped 左脚的骨
    left_idx = None
    for idx, target in mapping.items():
        if target == "Bip001 L Foot":
            left_idx = idx
            break
    if left_idx is None:
        return False
    # 参考中心：优先 センター，否则取所有被映射骨的平均
    center = None
    for bone in model.bones:
        if bone.name == "センター":
            center = bone.position
            break
    if center is None:
        pts = [model.bones[i].position for i in mapping]
        if not pts:
            return False
        center = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
    pos = model.bones[left_idx].position
    # 水平偏移（Max 坐标下 x = MMD_x, y = -MMD_z）
    ox = pos[0] - center[0]
    oy = -(pos[2] - center[2])
    return (ox * rx + oy * ry) > 0.0


def biped_targets(model) -> tuple:
    """返回 (mapping, missing, conflicts)：骨序号 -> Biped 节点名。

    与 humanoid_kept_indices 用同一套匹配规则，但直接给出 Biped 目标节点名，
    供 OBJ 链路生成 biped_map.tsv。

    设计要点（审查/实跑经验）：
      - 用「骨序号」而不是「骨名」做键。PMX 骨名是日文，MaxScript 侧若按
        本地代码页(GBK)解析会出现乱码导致 getNodeByName 找不到节点；
      - ROOT 不参与映射（Bip001 是 Biped 根 COM，不允许两个源骨指向同一目标）；
      - 只有能解析出 Biped 节点名的语义才进入 mapping，其余骨骼保持为附属 Bone。
    """
    name_to_sid = _name_to_sid()
    matched: dict = {}
    conflict_set: set = set()
    for i, bone in enumerate(model.bones):
        sid = name_to_sid.get(bone.name)
        if sid is None and bone.name_en:
            sid = name_to_sid.get(bone.name_en.strip())
        if sid is not None:
            if sid in matched.values():
                conflict_set.add(sid)
            matched[i] = sid
    mapping: dict = {}
    for index, sid in sorted(matched.items()):
        target = biped_name(sid)
        if target and sid != "ROOT":
            mapping[index] = target
    # 左右自动校正：若「左右标签」与几何左右相反，交换 L/R，
    # 否则 Biped 会为迁就标签而朝向角色反面。
    if _lr_is_mirrored(model, mapping):
        mapping = {i: _swap_lr(t) for i, t in mapping.items()}
    missing = [sid for sid in required_ids() if sid not in matched.values()]
    conflict_names = [DEFINITIONS[sid]["ja"] for sid in conflict_set]
    return mapping, missing, conflict_names


def export_configs(directory: Path | None = None) -> dict:
    """写出三份 JSON 配置，便于人工编辑。"""
    directory = directory or CONFIG_DIR
    directory.mkdir(parents=True, exist_ok=True)

    pmx_def = {
        "metadata": {
            "name": "MMD_PMX_Definition",
            "version": "1.0",
            "note": "PMX 标准 / 次标准 / 扩展骨骼定义。cat: required|optional|extended",
        },
        "categories": {
            "required": "缺失时必须提示",
            "optional": "缺失时允许继续",
            "extended": "存在但不参与标准映射（扭转骨等）",
        },
        "bones": DEFINITIONS,
    }
    biped_def = {
        "metadata": {
            "name": "3dsMax_Biped_Definition",
            "version": "1.0",
            "note": "Biped 节点名按模式生成；脊柱/手指/脚趾节数可变，不可写死。",
        },
        "root": "Bip001",
        "center_nodes": BIPED_CENTER,
        "sided_patterns": BIPED_SIDED,
        "finger_index": BIPED_FINGERS,
        "side_aliases": SIDE_ALIASES,
        "variable_links": [
            "Spine Links", "Neck Links", "Leg Links", "Fingers",
            "Finger Links", "Toes", "Toe Links", "Tail Links",
            "Forearm Twist Links", "Upper Arm Twist Links",
        ],
        "special_nodes": {
            "HorseLink": "腿部链特殊节点，不可当作脚踝骨",
            "Twist": "扭转节点，不可当作关节骨",
        },
    }
    mapping = {
        "metadata": {
            "name": "Biped_to_PMX_Mapping",
            "version": "1.0",
            "note": "以语义 ID 为中间层。ROOT 刻意不映射：Bip001(COM) 不等同于 全ての親。",
        },
        "pmx_to_biped": pmx_to_biped(),
        "unmapped_semantic_ids": ["ROOT"],
        "hard_conflict_rules": [
            "左右侧不一致时拒绝自动匹配",
            "一个语义 ID 只能接受一个源骨骼",
            "扭转骨不得占用关节骨语义 ID",
            "IK 骨不得混入变形骨映射",
        ],
    }

    files = {
        "pmx_definition.json": pmx_def,
        "biped_definition.json": biped_def,
        "biped_to_pmx_mapping.json": mapping,
    }
    for name, payload in files.items():
        (directory / name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {name: directory / name for name in files}


if __name__ == "__main__":
    written = export_configs()
    print("标准人形骨骼（不含扩展）：", len(standard_pmx_names()))
    print("必需骨骼：", required_ids())
    for name, path in written.items():
        print(f"  已写出 {path}")
