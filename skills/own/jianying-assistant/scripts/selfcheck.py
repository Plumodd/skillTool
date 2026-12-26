#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视频生成助手 —— 离线自检脚本。

设计约束（务必保持）：
  * 纯标准库，**不导入 requests / mutagen / edge_tts**，也不发起任何网络请求
  * 无需任何 API Key、无需安装剪映，即可运行
  * 通过 -> 打印 "selfcheck: OK" 并 exit 0
  * 有致命缺陷 -> 打印 "selfcheck: FAILED" 并 exit 1

用法：
    python scripts/selfcheck.py            # 结构校验为主，环境问题只告警
    python scripts/selfcheck.py --strict   # 环境问题（缺依赖/无剪映）也算失败
    python scripts/selfcheck.py --json     # 输出机器可读 JSON
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import os
import re
import sys
import sysconfig
from pathlib import Path

# ---------------------------------------------------------------- 常量

SKILL_ROOT = Path(__file__).resolve().parent.parent

# 形态判定：完整形态带 `engines/`（生成引擎），纯装配形态没有 —— 那是零生成守卫的硬边界。
# 刻意用「目录在不在」而不是构建期注入的常量：这样**同一份 selfcheck.py** 在两种形态下
# 都直接可跑，改完源码不用先构建就能自查。
IS_ASSEMBLER = not (SKILL_ROOT / "engines").is_dir()

# 旧版内置题材名（v1.3.3 及更早）。v1.4.0 起技能不再有题材机制，
# 此列表**不参与任何业务逻辑**，仅用于「防回归」检测：确保这些名字没有重新
# 出现在 SKILL.md / 参考文档 / 脚本代码中。
LEGACY_THEME_NAMES = [
    "历史人物",
    "科普知识",
    "情感文案",
    "悬疑故事",
    "国学文化",
    "城市纪实",
    "演示视频",
]

REQUIRED_FRONTMATTER = ["name", "display_name", "description", "version"]
RECOMMENDED_FRONTMATTER = [
    "display_name_en",
    "description_zh",
    "description_en",
    "author",
    "category",
    "allowed-tools",
]

REQUIRED_FILES = [
    "SKILL.md",
    "references/interface-contract.md",
    "references/technical-rules.md",
    "references/spec-template.md",
    "references/example-walkthrough.md",
    "references/troubleshooting.md",
    "references/full-auto-pipeline.md",
    "references/draft-maintenance.md",
    "scripts/selfcheck.py",
    "scripts/style_tables.py",
    "scripts/assemble_draft.py",
    "scripts/download_draft.py",
    "scripts/ingest_media.py",
    "scripts/render_video.py",
    "scripts/draft_format.py",
    "scripts/write_draft.py",
    "scripts/selftest_draft.py",
]

REQUIRED_PLUGINS = [
    "__init__.py",
    "create_draft.py",
    "add_images.py",
    "add_videos.py",
    "add_audios.py",
    "add_captions.py",
    "add_effects.py",
    "imgs_infos.py",
    "video_infos.py",
    "audio_infos.py",
    "bgm_infos.py",
    "caption_infos.py",
    "effect_infos.py",
    "split_audio_timeline.py",
    "split_video_timeline.py",
    "create_single_shot.py",
    "save_draft.py",
    "download_draft.py",
]

TOP_LEVEL_ALLOWED = {
    "SKILL.md",
    "README.md",
    "LICENSE",
    "references",
    "scripts",
    "_icon.png",      # 市场发布图标（技能根唯一允许的静态资源）
    # 运行态：用户偏好（两形态都有，技能运行时写）
    "user_preferences.json",
}
MAX_DEPTH = 2           # 相对技能根的最深层级（scripts/capcut_plugins/x.py == 2）
SKILL_MAX_LINES = 500   # 规范自查：正文应保持精简
MIN_PYTHON = (3, 8)
OPTIONAL_DEPS = ["requests", "mutagen"]
# 路线 B（全自动出片）专用依赖：仅第 ④ 步「本地直写剪映草稿」需要，
# 缺失时第 ③ 步 MP4 渲染与路线 A 全链路均不受影响 —— 故永远只告警、从不判失败。
ROUTE_B_DEPS = ["pyJianYingDraft"]
# 外部程序 ffmpeg / ffprobe 的 pip 供给包（路线 B 的第 ①/③ 步要用）。写成字面量而非
# 从 _deps 取，是为了自检在包内模块导入失败时仍能给出可直接执行的一条命令。
FFMPEG_PIP_PACKAGE = "imageio-ffmpeg"

# --------------------------------------------------------- 零生成守卫的判定表
# 这些产物 / 指纹一旦出现在包里，技能就重新落回「深度合成」服务类目。
# ⚠️ 只在**装配形态**（IS_ASSEMBLER）生效：完整形态本来就要带 engines/ 与生成脚本，
#    对它跑这条会自相矛盾；调用处按 IS_ASSEMBLER 短路，本表在完整形态里备而不用。
FORBIDDEN_PATHS = [
    "engines",
    "model_registry.json",
    "model_config.json",
    "scripts/generate_materials.py",
    "scripts/generate_tts.py",
]

# 生成能力的技术指纹（具体技术名，不是泛词）。本文件自身含这些字面量，扫描时排除自身。
FORBIDDEN_TOKENS = [
    # 语音合成链路
    "edge_tts", "edge-tts", "语音合成",
    # 外部生成引擎
    "dashscope", "volcengine", "volces.com", "ARK_API_KEY", "DASHSCOPE_API_KEY",
    # 平台内置生成工具
    "ImageGen", "VideoGen",
    # 生成脚本 / 模型 id
    "generate_materials", "generate_tts",
    "hunyuan", "kling-v3", "seedream", "seedance",
    "文生图", "图生视频", "文生视频",
]

# description 里不得出现的「生成宣称」词（判定用否定式排除，见 check_skill_md）
BAD_CLAIM_WORDS = ["生成画面", "生成视频", "生成图片", "AI 素材生成", "配音"]


# ---------------------------------------------------------------- 结果收集

class Report:
    def __init__(self) -> None:
        self.rows = []          # (level, name, detail)

    def ok(self, name: str, detail: str = "") -> None:
        self.rows.append(("OK", name, detail))

    def warn(self, name: str, detail: str = "") -> None:
        self.rows.append(("WARN", name, detail))

    def fail(self, name: str, detail: str = "") -> None:
        self.rows.append(("FAIL", name, detail))

    def count(self, level: str) -> int:
        return sum(1 for r in self.rows if r[0] == level)


# ---------------------------------------------------------------- 工具

def _read_text(path: Path) -> str:
    """读文本；**文件缺失时返回空串，而不是抛异常**。

    ⚠️ 2026-09-29 修复（崩溃回归）：此前缺文件会抛 `FileNotFoundError`，让 selfcheck
    以 Python traceback 崩掉、连一行 `[FAIL]` 都打不出来 —— 而脚本契约承诺的是
    「打印 `selfcheck: FAILED` + 逐条缺失原因并 exit 1」。改为返回空串后，缺文件会由
    「必需文件齐全」与各项内容检查正常报出可读的失败行。
    （触发场景：2026-09-29 铁律 ② 反转时新增的防回归扫描会读 `continuity.md`，
    删掉该文件即崩溃，被 `_selfcheck_negative8.py` 用例 ① 检出。）
    """
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _iter_files():
    """遍历技能根下的全部文件（跳过缓存与版本控制目录）"""
    for root, dirs, files in os.walk(SKILL_ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for name in files:
            if name.endswith(".pyc"):
                continue
            yield Path(root) / name


def parse_frontmatter(text: str):
    """解析 SKILL.md 的 YAML frontmatter 顶层键（不依赖 pyyaml）。

    只取顶层 `key: value` / `key:` 形式，够用于校验必填字段是否声明，
    且不会因为 YAML 库缺失而在受限环境里跑不起来。
    """
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    block = text[3:end]
    keys = {}
    for line in block.splitlines():
        if not line or line[0] in " \t#-":
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if m:
            keys[m.group(1)] = m.group(2).strip()
    return keys


# ---------------------------------------------------------------- 各项检查

def check_skill_md(rep: Report) -> None:
    path = SKILL_ROOT / "SKILL.md"
    if not path.is_file():
        rep.fail("SKILL.md 存在", "找不到 %s" % path)
        return
    text = _read_text(path)
    lines = text.count("\n") + 1
    rep.ok("SKILL.md 存在", "%d 行 / %d 字符" % (lines, len(text)))

    fm = parse_frontmatter(text)
    if fm is None:
        rep.fail("frontmatter 可解析", "SKILL.md 未以 `---` 包裹的 YAML 头开始")
        return

    missing = [k for k in REQUIRED_FRONTMATTER if k not in fm]
    if missing:
        rep.fail("frontmatter 必填字段", "缺失: %s" % ", ".join(missing))
    else:
        rep.ok("frontmatter 必填字段", ", ".join(REQUIRED_FRONTMATTER))

    soft = [k for k in RECOMMENDED_FRONTMATTER if k not in fm]
    if soft:
        rep.warn("frontmatter 推荐字段", "未声明: %s" % ", ".join(soft))
    else:
        rep.ok("frontmatter 推荐字段", "%d 项齐全" % len(RECOMMENDED_FRONTMATTER))

    # YAML plain scalar 里出现 ASCII "冒号+空格" 会让 frontmatter 解析失败
    for key in ("description", "description_zh", "description_en", "display_name"):
        val = fm.get(key, "")
        if ": " in val:
            rep.fail("frontmatter 转义风险", "%s 的值含 ASCII 冒号+空格，YAML 解析可能失败" % key)

    if lines > SKILL_MAX_LINES:
        rep.warn(
            "SKILL.md 体量",
            "%d 行，超出建议上限 %d 行；细节应移入 references/" % (lines, SKILL_MAX_LINES),
        )
    else:
        rep.ok("SKILL.md 体量", "%d 行 (上限 %d)" % (lines, SKILL_MAX_LINES))

    # description 是模型决定「该不该触发」的唯一依据，必须足够具体
    desc = fm.get("description", "")
    triggers = (("剪映草稿", "素材", "装配", "剪辑") if IS_ASSEMBLER
                else ("生成视频", "短视频", "剪映草稿"))
    if len(desc) < 40:
        rep.fail("description 有效性", "过短（%d 字符），无法作为自动触发依据" % len(desc))
    elif not any(k in desc for k in triggers):
        rep.warn("description 有效性", "未包含明显触发语（如「%s」）" % triggers[0])
    else:
        rep.ok("description 有效性", "%d 字符，含触发语" % len(desc))

    blob = desc + " " + fm.get("description_zh", "") + " " + fm.get("description_en", "")
    if IS_ASSEMBLER:
        # 装配形态：描述必须保留免责要素，且**绝不能再宣称生成能力** —— 那会把技能
        # 重新拖回深度合成类目。判定用「否定式排除」：「不生成画面」是**正确表述**，
        # 裸串匹配会把它们连同真正的宣称一起打掉（"生成画面" 是 "不生成画面" 的子串）。
        need, tail = ("仅供参考", "权益"), "含「仅供参考」与素材权益提示"
    else:
        # 完整形态：保留 AI 合规要素（生成标注提示 + 免责声明）
        need, tail = ("AI 生成", "仅供参考"), "含 AI 生成标注提示与免责声明"
    missing_comp = [k for k in need if k not in blob]
    if missing_comp:
        rep.warn("description 合规要素", "未出现: %s" % ", ".join(missing_comp))
    else:
        rep.ok("description 合规要素", tail)

    if IS_ASSEMBLER:
        bad_claim = [k for k in BAD_CLAIM_WORDS
                     if re.search(r"(?<![不无])" + re.escape(k), desc)]
        if bad_claim:
            rep.fail("description 无生成宣称",
                     "仍宣称生成能力: %s（与本形态的装配器定位冲突）" % "、".join(bad_claim))
        else:
            rep.ok("description 无生成宣称", "未宣称任何生成能力")

    # 防回归：旧题材枚举不应再出现在 SKILL.md（正文或描述）
    hit = [t for t in LEGACY_THEME_NAMES if t in text]
    if hit:
        rep.warn("题材枚举残留 (SKILL.md)", "仍出现: %s" % ", ".join(hit))
    else:
        rep.ok("题材枚举残留 (SKILL.md)", "无旧题材名")


def check_files(rep: Report) -> None:
    missing = [p for p in REQUIRED_FILES if not (SKILL_ROOT / p).is_file()]
    if missing:
        rep.fail("必需文件齐全", "缺失 %d 项: %s" % (len(missing), ", ".join(missing)))
    else:
        rep.ok("必需文件齐全", "%d 项" % len(REQUIRED_FILES))

    plug_dir = SKILL_ROOT / "scripts" / "capcut_plugins"
    if not plug_dir.is_dir():
        rep.fail("capcut_plugins 目录", "不存在 %s" % plug_dir)
    else:
        miss = [p for p in REQUIRED_PLUGINS if not (plug_dir / p).is_file()]
        if miss:
            rep.fail("capcut_plugins handler", "缺失: %s" % ", ".join(miss))
        else:
            rep.ok("capcut_plugins handler", "%d 项齐全" % len(REQUIRED_PLUGINS))

    # 下面两条是**完整形态**的契约检查：装配形态的契约文件讲的是「素材清单」与
    # 使用者的素材规格，SKILL.md / spec-template 里也没有生成侧锚词，
    # 对它跑这两条只会误报（2026-10-02 双形态改造时实测确认）。
    ic = SKILL_ROOT / "references" / "interface-contract.md"
    if not IS_ASSEMBLER:
        # v1.4.0 核心契约：要件清单必须落到契约文件里
        if not ic.is_file():
            rep.fail("契约文件要件清单", "缺少 references/interface-contract.md")
        elif "要件清单" not in _read_text(ic):
            rep.fail("契约文件要件清单", "interface-contract.md 未含「要件清单」标记")
        else:
            rep.ok("契约文件要件清单", "interface-contract.md 含「要件清单」")

        # 规格模板必须能支撑「使用者填空」——骨架锚词齐全
        spec = SKILL_ROOT / "references" / "spec-template.md"
        if spec.is_file():
            t = _read_text(spec)
            need = ["画风锚", "负面后缀", "分镜数", "授权代笔"]
            miss_kw = [k for k in need if k not in t]
            if miss_kw:
                rep.warn("规格模板骨架", "缺少锚词: %s" % ", ".join(miss_kw))
            else:
                rep.ok("规格模板骨架", "%d 个锚词齐全" % len(need))

    # 文档间的相对 md 链接必须指向真实存在的文件（改名/删除后最容易留下死链）
    ref_dir = SKILL_ROOT / "references"
    docs = [SKILL_ROOT / "SKILL.md"]
    if ref_dir.is_dir():
        docs += sorted(ref_dir.glob("*.md"))
    broken = []
    for md in docs:
        if not md.is_file():
            continue
        for m in re.finditer(r"\]\(([^)#\s]+\.md)\)", _read_text(md)):
            if not (md.parent / m.group(1)).is_file():
                broken.append("%s → %s" % (md.name, m.group(1)))
    if broken:
        rep.warn("文档内部链接", "死链: %s" % "; ".join(broken))
    else:
        rep.ok("文档内部链接", "%d 份文档无死链" % len(docs))

    # 字体默认值：必须传给两处 add_captions（标题 + 解说字幕），且用服务端认得的精确名。
    # 传中文「思源黑体」会被服务端静默忽略并回退剪映默认字体（2026-09-26 实测）。
    asm = SKILL_ROOT / "scripts" / "assemble_draft.py"
    if asm.is_file():
        a = _read_text(asm)
        problems = []
        if '"font": DEFAULT_FONT' not in a:
            problems.append("add_captions 未传 font")
        elif a.count('"font": DEFAULT_FONT') < 2:
            problems.append("font 只传了 %d 处（标题+字幕应为 2 处）" % a.count('"font": DEFAULT_FONT'))
        if "CAPCUT_FONT" not in a or "SourceHanSansCN-Regular" not in a:
            problems.append("DEFAULT_FONT 默认值未指向思源黑体精确名")
        if re.search(r'DEFAULT_FONT\s*=[^\n]*"思源黑体', a):
            problems.append("DEFAULT_FONT 用了中文名（服务端不识别，会被静默忽略）")
        if problems:
            rep.fail("字体默认值 (思源黑体)", "; ".join(problems))
        else:
            rep.ok("字体默认值 (思源黑体)", "标题+字幕各 1 处，取值 SourceHanSansCN-Regular")


def check_depth(rep: Report) -> None:
    deepest = 0
    deep_files = []
    for root, dirs, files in os.walk(SKILL_ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        rel_root = Path(root).relative_to(SKILL_ROOT)
        for name in files:
            if name.endswith(".pyc"):
                continue
            rel = rel_root / name
            depth = len(rel.parts) - 1
            if depth > deepest:
                deepest = depth
            if depth > MAX_DEPTH:
                deep_files.append(str(rel))
    if deep_files:
        rep.fail("目录层级", "超过 %d 层的文件: %s" % (MAX_DEPTH, ", ".join(deep_files[:5])))
    else:
        rep.ok("目录层级", "最深层级 %d (上限 %d)" % (deepest, MAX_DEPTH))

    extra = [
        p.name
        for p in sorted(SKILL_ROOT.iterdir())
        if p.name not in TOP_LEVEL_ALLOWED and not p.name.startswith(".")
    ]
    if extra:
        rep.warn("技能根目录内容", "非预期项（可能影响解析）: %s" % ", ".join(extra))
    else:
        rep.ok("技能根目录内容", "仅白名单项（SKILL.md / references / scripts 等）")


def check_registry(rep: Report) -> None:
    if IS_ASSEMBLER:
        return      # 装配形态不带模型注册表 —— 零生成守卫明确禁止它存在
    reg_path = SKILL_ROOT / "model_registry.json"
    cfg_path = SKILL_ROOT / "model_config.json"

    try:
        reg = json.loads(_read_text(reg_path))
    except Exception as exc:  # noqa: BLE001
        rep.fail("model_registry.json 可解析", str(exc))
        return
    rep.ok("model_registry.json 可解析", "%d 个顶层键" % len(reg))

    for key in ("providers", "aspect_ratios", "resolutions"):
        if key not in reg:
            rep.fail("model_registry 结构", "缺少 `%s`" % key)

    providers = reg.get("providers", {})
    for name in ("ark", "bailian", "edge", "native"):
        if name not in providers:
            rep.fail("providers.%s" % name, "缺少该引擎定义")

    # 音色列表是音色解析的末级兜底，必须非空（native 无 TTS，允许为空）
    for name in ("ark", "bailian", "edge"):
        voices = providers.get(name, {}).get("voices", [])
        if not isinstance(voices, list) or not voices:
            rep.fail("providers.%s.voices" % name, "音色列表为空或非数组（音色兜底依赖它）")
        else:
            rep.ok("providers.%s.voices" % name, "%d 个音色" % len(voices))

    # 防回归：v1.4.0 起不应再有「题材 → 音色」映射
    leftover = [
        n for n in ("ark", "bailian", "edge", "native")
        if "theme_voices" in providers.get(n, {})
    ]
    if leftover:
        rep.warn("theme_voices 已清除", "registry 中仍存在: %s" % ", ".join(leftover))
    else:
        rep.ok("theme_voices 已清除", "无题材→音色映射")

    try:
        cfg = json.loads(_read_text(cfg_path))
        rep.ok("model_config.json 可解析", ", ".join(sorted(cfg.keys())) or "(空对象)")
    except Exception as exc:  # noqa: BLE001
        rep.fail("model_config.json 可解析", str(exc))
        cfg = None

    # 模型 id 交叉校验：config 里的 provider / model 必须在 registry 中真实存在。
    # 历史事故：`video.model` 曾写作 registry 中不存在的 `kling-v3`（真名是 kling-v3-i2v / -t2v）。
    # 因原生路径不发 REST 请求、engines/native.py 全是占位，它**长期无症状** ——
    # 代价是使用者在弹窗里的选择信息丢失（读不出 i2v 还是 t2v），切外部引擎时才会炸。
    if isinstance(cfg, dict):
        cap_pairs = (("image", "image_models"), ("video", "video_models"), ("tts", "tts_models"))
        bad_ids = []
        for cap_key, list_key in cap_pairs:
            slot = cfg.get(cap_key)
            if not isinstance(slot, dict):
                continue
            prov = slot.get("provider")
            model = str(slot.get("model") or "").strip()
            if not prov:
                continue
            if prov not in providers:
                bad_ids.append("%s.provider=%s（registry 无此引擎）" % (cap_key, prov))
                continue
            ids = [
                m.get("id") for m in providers[prov].get(list_key, [])
                if isinstance(m, dict) and m.get("id")
            ]
            if not model:
                continue
            if not ids:
                bad_ids.append("%s.model=%s（%s 不提供该能力）" % (cap_key, model, prov))
            elif model not in ids:
                bad_ids.append("%s.model=%s（%s 可选：%s）" % (cap_key, model, prov, " / ".join(ids)))
        if bad_ids:
            rep.fail("model id 与 registry 一致", "；".join(bad_ids))
        else:
            rep.ok("model id 与 registry 一致", "provider / model 均可在 registry 中解析")

    # 桌面/市场安装后运行时生成，包内允许不存在
    pref = SKILL_ROOT / "user_preferences.json"
    if pref.is_file():
        try:
            json.loads(_read_text(pref))
            rep.ok("user_preferences.json 可解析", "存在且合法")
        except Exception as exc:  # noqa: BLE001
            rep.fail("user_preferences.json 可解析", str(exc))


def check_no_generation(rep: Report) -> None:
    """★ 零生成能力守卫 —— 本形态的核心边界。

    本形态定位是「素材装配器」：画面与音频一律由使用者提供，技能只做时间轴、字幕、
    轨道与草稿打包。一旦包内重新出现生成链路（生图 / 生视频 / 语音合成），技能就会
    重新落入「深度合成」服务类目 —— 那不是换个类目能绕开的。故把这条边界做成可自动
    验证的守卫：**文件级 + 代码级 + 文本级**三重扫描。
    """
    present = [p for p in FORBIDDEN_PATHS if (SKILL_ROOT / p).exists()]
    if present:
        rep.fail("生成链路已移除 (文件)", "仍存在生成链路的目录/文件: %s" % ", ".join(present))
    else:
        rep.ok("生成链路已移除 (文件)", "engines/ 与生成脚本、模型配置均不存在")

    self_path = Path(__file__).resolve()
    hits = []
    for path in _iter_files():
        if path.resolve() == self_path:      # 本文件自身就装着 FORBIDDEN_TOKENS 字面量
            continue
        if path.suffix not in (".py", ".md", ".json"):
            continue
        text = _read_text(path)
        for kw in FORBIDDEN_TOKENS:
            if kw in text:
                hits.append("%s(%s)" % (path.relative_to(SKILL_ROOT).as_posix(), kw))
    if hits:
        rep.fail("生成链路已移除 (代码/文档)",
                 "仍出现生成能力指纹: %s" % ", ".join(sorted(set(hits))[:6]))
    else:
        rep.ok("生成链路已移除 (代码/文档)", "%d 项生成指纹全库零命中" % len(FORBIDDEN_TOKENS))

    # 依赖表也不得再要求语音合成包（连 "edge" 字样都不许留）
    deps = _read_text(SKILL_ROOT / "scripts" / "_deps.py")
    if "edge" in deps.lower():
        rep.fail("依赖表已去语音合成", "_deps.py 仍引用语音合成依赖")
    else:
        rep.ok("依赖表已去语音合成", "仅 requests / mutagen / pyJianYingDraft")


def check_no_theme_residue(rep: Report) -> None:
    """防回归：v1.4.0 起不再有题材机制，检查旧题材名与旧函数是否残留。

    只做纯文本读取，不导入三方库、不发网络请求 —— 无网/无依赖环境不会误报。
    """
    refs = [
        "references/interface-contract.md",
        "references/technical-rules.md",
        "references/spec-template.md",
        "references/example-walkthrough.md",
    ]
    hits = []
    for rel in refs:
        p = SKILL_ROOT / rel
        if not p.is_file():
            continue
        t = _read_text(p)
        found = [n for n in LEGACY_THEME_NAMES if n in t]
        if found:
            hits.append("%s (%s)" % (rel, "/".join(found)))
    if hits:
        rep.warn("参考文档题材残留", "; ".join(hits))
    else:
        rep.ok("参考文档题材残留", "%d 份参考文档均无旧题材名" % len(refs))

    # 音色链不得再依赖题材
    tts = SKILL_ROOT / "scripts" / "generate_tts.py"
    if tts.is_file():
        bad = [k for k in ("resolve_voice_for_theme", "theme_voices") if k in _read_text(tts)]
        if bad:
            rep.warn("音色链去题材", "generate_tts.py 仍引用: %s" % ", ".join(bad))
        else:
            rep.ok("音色链去题材", "无题材依赖")

    eng = SKILL_ROOT / "engines" / "__init__.py"
    if eng.is_file() and "resolve_voice_for_theme" in _read_text(eng):
        rep.warn("engine 去题材", "engines/__init__.py 仍定义 resolve_voice_for_theme")
    elif eng.is_file():
        rep.ok("engine 去题材", "无题材依赖")

    # theme_type 键名必须保留（assemble_draft.py 白名单 + 输出引用，删了会破坏兼容）
    asm = SKILL_ROOT / "scripts" / "assemble_draft.py"
    if asm.is_file():
        if "theme_type" in _read_text(asm):
            rep.ok("theme_type 键名保留", "assemble_draft.py 仍含 theme_type（兼容所需）")
        else:
            rep.warn("theme_type 键名保留", "assemble_draft.py 已找不到 theme_type（键名应保留）")


def check_resolution_sync(rep: Report) -> None:
    """画布尺寸与出图尺寸定义在两处，必须逐项一致。

    2026-10-02 起画布表移到了 `scripts/style_tables.py`（中立单表，两路共用）；
    更早的包还在 `scripts/assemble_draft.py` 里，故按「新位置优先、旧位置兜底」解析。
    """
    new_loc = SKILL_ROOT / "scripts" / "style_tables.py"
    a = new_loc if new_loc.is_file() else SKILL_ROOT / "scripts" / "assemble_draft.py"
    b = SKILL_ROOT / "engines" / "base.py"
    if not (a.is_file() and b.is_file()):
        return

    def grab(path: Path, var: str):
        """截出 `VAR = { ... }` 的平衡花括号字面量，并用 ast 解析成 Python 对象。"""
        text = _read_text(path)
        m = re.search(re.escape(var) + r"\s*=\s*\{", text)
        if not m:
            return None
        start = m.end() - 1
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return ast.literal_eval(text[start : i + 1])
                    except Exception:  # noqa: BLE001
                        return None
        return None

    left = grab(a, "RESOLUTION_MAP")
    right = grab(b, "RESOLUTION_PIXELS")
    if left is None or right is None:
        rep.fail("分辨率映射", "未能解析 RESOLUTION_MAP / RESOLUTION_PIXELS（须为字面量字典）")
        return
    if left != right:
        diff = sorted(
            k for k in set(left) | set(right) if left.get(k) != right.get(k)
        )
        rep.fail(
            "分辨率映射一致性",
            "%s 与 engines/base.py 取值不一致，差异档位: %s" % (a.name, ", ".join(diff)),
        )
    else:
        rep.ok(
            "分辨率映射一致性",
            "%d 档分辨率 × %d 比例逐项一致"
            % (len(left), len(next(iter(left.values()))) if left else 0),
        )


def check_behavior(rep: Report) -> None:
    """行为级自检 —— 结构检查全绿 ≠ 真能拦住坏输入。

    直接按文件路径加载 `assemble_draft.py`（缺 requests / mutagen 也能加载：脚本内部
    已把插件导入失败降级为占位），调用其纯函数验证关键防呆行为与契约字段。
    """
    import importlib.util

    asm = SKILL_ROOT / "scripts" / "assemble_draft.py"
    if not asm.is_file():
        return

    spec = importlib.util.spec_from_file_location("_vg_selfcheck_asm", asm)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # noqa: BLE001
        rep.fail("组装脚本可加载", "按路径加载 assemble_draft.py 失败：%s" % exc)
        return

    # 1) 坏输入必须被体检拦下（这些输入会产出"能打开但没法用"的草稿）
    bad_inputs = [
        ({}, "0 镜"),
        ({"shots": []}, "空 shots"),
        ({"shots": [{"shot_id": 1, "duration": 0}]}, "duration=0"),
        ({"shots": [{"shot_id": 1, "duration": -3}]}, "duration 负数"),
        ({"shots": [{"shot_id": 1}, {"shot_id": 1}]}, "shot_id 重复"),
        ({"shots": [{"duration": 5}]}, "缺 shot_id"),
        ({"shots": ["not-a-dict"]}, "分镜非对象"),
        ({"shots": [{"shot_id": 1, "duration": "五秒"}]}, "时长非数字"),
    ]
    leaked = []
    for storyboard, label in bad_inputs:
        try:
            mod.validate_storyboard(storyboard)
            leaked.append(label)
        except Exception:  # noqa: BLE001 - 这里期待抛错
            pass
    if leaked:
        rep.fail("组装输入体检", "以下坏输入未被拦下（会产出坏草稿）: %s" % ", ".join(leaked))
    else:
        rep.ok("组装输入体检", "%d 类坏输入全部拦截" % len(bad_inputs))

    # 2) 合法不等长分镜：总时长 = 各镜之和（不是"镜数 × 固定秒数"）
    try:
        shots, total = mod.validate_storyboard(
            {"shots": [{"shot_id": 1, "duration": 4}, {"shot_id": "2", "duration": 6.5}]}
        )
        if len(shots) == 2 and abs(total - 10.5) < 1e-6:
            rep.ok("组装总时长", "不等长分镜求和 = 10.5s")
        else:
            rep.fail("组装总时长", "期望 2 镜 10.5s，实得 %d 镜 %s" % (len(shots), total))
    except Exception as exc:  # noqa: BLE001
        rep.fail("组装总时长", "合法输入被判非法：%s" % exc)

    # 3) 素材 shot_id：int 与 str 必须能互相匹配（否则素材被静默丢弃、轨道为空却报成功）
    try:
        m1 = mod._match_material([{"shot_id": "1", "video_url": "u"}], 1)
        m2 = mod._match_material([{"shot_id": 1, "video_url": "u"}], "1")
        m3 = mod._match_material([{"shot_id": 2, "video_url": "u"}], 1)
        if m1 and m2 and not m3:
            rep.ok("素材 shot_id 匹配", "int / str 双向可匹配，且不误匹配")
        else:
            rep.fail("素材 shot_id 匹配", "int 与 str 形态匹配异常（素材会被静默丢弃）")
    except Exception as exc:  # noqa: BLE001
        rep.fail("素材 shot_id 匹配", str(exc))

    # 4) title / subtitle 写成 null 或字符串不再崩（此前"承诺容忍却崩溃"）
    try:
        norm = mod._normalize_storyboard(
            {"title": None, "shots": [{"shot_id": 1, "duration": "5", "subtitle": "纯文本"}]}
        )
        good = (
            isinstance(norm["title"], dict)
            and norm["title"]["text"] == ""
            and isinstance(norm["shots"][0]["subtitle"], dict)
            and isinstance(norm["shots"][0]["duration"], float)
        )
        if good:
            rep.ok("title/subtitle 类型容错", "null / 字符串输入已规整，不崩")
        else:
            rep.fail("title/subtitle 类型容错", "非对象输入未被正确规整")
    except Exception as exc:  # noqa: BLE001
        rep.fail("title/subtitle 类型容错", str(exc))

    # 5) TTS 开关可来自 storyboard（此前 storyboard.tts_enabled 在白名单里却从不读取）
    try:
        cases = [
            (mod._resolve_tts_enabled("", {}), True, "缺省 true"),
            (mod._resolve_tts_enabled("false", {}), False, "命令行 false"),
            (mod._resolve_tts_enabled("", {"tts_enabled": False}), False, "storyboard false"),
            (mod._resolve_tts_enabled("true", {"tts_enabled": False}), True, "命令行优先"),
        ]
        bad = [label for got, want, label in cases if got != want]
        if bad:
            rep.fail("TTS 开关解析", "不符合预期: %s" % ", ".join(bad))
        else:
            rep.ok("TTS 开关解析", "命令行 / storyboard / 缺省 三路覆盖正确")
    except Exception as exc:  # noqa: BLE001
        rep.fail("TTS 开关解析", str(exc))

    # 6) 模块级裸 int()/float() 解析环境变量会让 --help 也退不出 0
    risky = []
    for rel in ("scripts/assemble_draft.py", "scripts/generate_materials.py",
                "scripts/generate_tts.py", "engines/ark.py", "engines/bailian.py"):
        p = SKILL_ROOT / rel
        if not p.is_file():
            continue
        for line in _read_text(p).splitlines():
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*=\s*(int|float)\(os\.environ", line):
                risky.append("%s: %s" % (rel, line.strip()))
    if risky:
        rep.fail("环境变量安全解析", "模块级裸解析（写坏即 --help 失败）: %s" % "; ".join(risky))
    else:
        rep.ok("环境变量安全解析", "全部走 env_int / env_float 安全读取")

    asm_src = _read_text(asm)

    # 7) 契约字段：draft_result 必须输出 image_engine / video_engine（曾误写不存在的 engine 键）
    missing_keys = [k for k in ("image_engine", "video_engine")
                    if '"%s": materials.get(' % k not in asm_src]
    if missing_keys:
        rep.fail("draft_result 引擎字段", "缺少: %s（SKILL.md 汇报引擎取这两个字段）" % ", ".join(missing_keys))
    else:
        rep.ok("draft_result 引擎字段", "image_engine / video_engine 均输出")

    # 8) 混合引擎：凭证必须按能力分别判定（一家缺 Key 不能把两家都废掉）
    gm = SKILL_ROOT / "scripts" / "generate_materials.py"
    if gm.is_file():
        gm_src = _read_text(gm)
        need = ["image_ok = image_engine.api_key is not None",
                "video_ok = video_engine.api_key is not None"]
        if all(n in gm_src for n in need):
            rep.ok("混合引擎降级", "图片 / 视频凭证分别判定，缺一方不牵连另一方")
        else:
            rep.fail("混合引擎降级", "未按能力分别判定凭证（一家缺 Key 会让两家全废）")

    # 9) 音色链四级可生效：包内 model_config.json 不能预置 tts.voice（预置则 tts_speaker 永不生效）
    try:
        cfg = json.loads(_read_text(SKILL_ROOT / "model_config.json"))
        if isinstance(cfg.get("tts"), dict) and cfg["tts"].get("voice"):
            rep.warn("音色链可继承", "包内 model_config.json 预置了 tts.voice，storyboard.tts_speaker 将永不生效")
        else:
            rep.ok("音色链可继承", "tts.voice 未预置，四级音色链均可生效")
    except Exception:  # noqa: BLE001 - model_config 解析失败由 check_registry 报
        pass

    # 10) 公网临时托管必须已彻底移除（代码层面不得留任何上传路径）
    #     本文件自身含这些词作为检查用的字面量，必须排除，否则自我误报。
    banned = ["tmpfiles", "file.io", "litterbox", "0x0.st", "TTS_UPLOAD_PUBLIC", "upload_audio"]
    code_hits = []
    for root, dirs, files in os.walk(SKILL_ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for name in files:
            if not name.endswith(".py"):
                continue
            path = Path(root) / name
            if path.resolve() == Path(__file__).resolve():
                continue
            text = _read_text(path)
            for kw in banned:
                if kw in text:
                    code_hits.append("%s(%s)" % (path.relative_to(SKILL_ROOT).as_posix(), kw))
    if code_hits:
        rep.fail("公网临时托管已移除", "代码中仍有上传路径痕迹: %s" % ", ".join(code_hits[:5]))
    else:
        rep.ok("公网临时托管已移除", "全部 .py 均无第三方托管上传路径")

    # 11) 下载成功判定：success 必须与失败计数挂钩（检查真正的守卫语句，而不是注释）
    dl = SKILL_ROOT / "scripts" / "capcut_plugins" / "download_draft.py"
    if dl.is_file():
        if re.search(r"if\s+[^\n]*failure_count", _read_text(dl)):
            rep.ok("下载成功判定", "success 仅在 failure_count 为 0 时成立")
        else:
            rep.fail("下载成功判定", "success 未与失败计数挂钩（全部下载失败仍会报成功）")

    # 12) 480p 与原生组合必须被拦（原生视频最低 720P），检查守卫条件本身
    if re.search(r'resolution\s*==\s*["\']480p["\']', asm_src) and "480p 与原生素材不兼容" in asm_src:
        rep.ok("480p 原生守卫", "组装阶段拦截「480p + 原生」组合")
    else:
        rep.fail("480p 原生守卫", "未见 480p 与原生组合的校验（会产出画布与素材不匹配的草稿）")

    # 13) 画风锚不得含画质等级 —— 分辨率是独立易变参数（3 档，最高 1080p），
    #     而锚要求**逐字复用**：把易变参数冻进常数里，换分辨率时锚即失效。
    #     只检查"锚的定义位置"（菜单表格第 3 列 / 示例锚 / 规格单写法示例），
    #     避免误伤各文件里"❌ 别这么写"的反面说明。
    quality_re = re.compile(
        r"[0-9]{1,2}\s*[Kk](?![A-Za-z])|[0-9]{3,4}\s*[Pp](?![A-Za-z])|超高清|超高画质|极高画质|蓝光画质|超清画质"
    )
    anchor_bad = []

    sp = SKILL_ROOT / "references" / "style-presets.md"   # (a) 候选菜单表格的锚列
    if sp.is_file():
        for lineno, line in enumerate(_read_text(sp).splitlines(), 1):
            if not line.lstrip().startswith("|"):
                continue
            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cols) < 3:
                continue
            for m in re.finditer(r"`([^`]+)`", cols[2]):
                if quality_re.search(m.group(1)):
                    anchor_bad.append("style-presets.md:%d %s" % (lineno, m.group(1)))

    ew = SKILL_ROOT / "references" / "example-walkthrough.md"  # (b) 示例锚（一律带 [示例] 前缀）
    if ew.is_file():
        for lineno, line in enumerate(_read_text(ew).splitlines(), 1):
            for m in re.finditer(r"\[示例\]([^\"`\n]{1,240})", line):
                if quality_re.search(m.group(1)):
                    anchor_bad.append("example-walkthrough.md:%d" % lineno)

    st = SKILL_ROOT / "references" / "spec-template.md"   # (c) 规格单里的写法示例
    if st.is_file():
        for lineno, line in enumerate(_read_text(st).splitlines(), 1):
            if "画风锚" not in line:
                continue
            for m in re.finditer(r"「([^」]+)」", line):
                if quality_re.search(m.group(1)):
                    anchor_bad.append("spec-template.md:%d %s" % (lineno, m.group(1)))

    if anchor_bad:
        rep.fail(
            "画风锚无画质等级",
            "锚里出现画质等级（不生效且换分辨率即失效）: %s" % "; ".join(anchor_bad[:5]),
        )
    else:
        rep.ok("画风锚无画质等级", "菜单 / 示例 / 规格单三处锚均无画质等级")

    # ---- 以下是**完整形态**专属的创作侧规则检查（14~18：模型选型引导 / 运镜口径 /
    #      负面模板 / 跨镜连贯 / 基础框架原则），依赖生成侧 4 份 reference 与 SKILL.md
    #      的创作措辞。装配形态没有这些文件，也没有"创作"这回事，跑到这里收工。
    if IS_ASSEMBLER:
        return

    # 14) 模型选型引导（面向不懂技术的使用者）：
    #     registry 是给机器看的字典，照搬模型名 + 参数提问，结果必然是
    #     「不知道怎么选」或「随便点一个」——后者要真金白银（Seedance 1.5 Pro 约 ¥0.6/秒，是 Fast 的 5 倍）。
    #     只校验规则本体是否在位，以及 SKILL.md 是否仍指向它（断链 = 规则读不到）。
    mc = SKILL_ROOT / "references" / "model-choice.md"
    mc_rules = ("默认不问模型", "禁止出现模型技术名", "选项不超过 3 个实质项", "授权用推荐")
    if not mc.is_file():
        rep.fail("模型选型引导", "缺少 references/model-choice.md（模型名会直接抛给使用者）")
    else:
        mc_src = _read_text(mc)
        gone = [k for k in mc_rules if k not in mc_src]
        if gone:
            rep.fail("模型选型引导", "规则缺失: %s" % "、".join(gone))
        elif not re.search(r"\]\(references/model-choice\.md\)", _read_text(SKILL_ROOT / "SKILL.md")):
            rep.fail("模型选型引导", "SKILL.md 未链接 model-choice.md（规则读不到）")
        else:
            rep.ok("模型选型引导", "4 条规则在位 + SKILL.md 已挂链")

    # 15) 默认不写运镜（2026-09-28 定案：模型自带镜头运动 —— 同日对照实测，同图同 prompt
    #     仅差"轻微跟随"四字，运动量 1.84 vs 2.21，不写并未更差；而慢的真正根因是
    #     动作密度 + 首帧取顶点，见铁律 ⑩ ⑪。故旧"每镜必选一个运镜"的强制被推翻）。
    #     校验：默认不写已写明 + 词表仍留存（使用者点名才取）+ 禁止叠加仍在
    #          + 首帧起点铁律 + 旧强制表述已清除 + SKILL.md 口径同步。
    trp = SKILL_ROOT / "references" / "technical-rules.md"
    if not trp.is_file():
        rep.fail("默认不写运镜", "缺少 references/technical-rules.md")
    else:
        tr_src = _read_text(trp)
        need = ["动作镜用", "氛围镜用", "动作起点", "节拍", "快速推近", "急速摇镜", "不含任何运镜"]
        gone = [k for k in need if k not in tr_src]
        stale = [k for k in ("每镜从运镜词表中", "每镜只选一个", "每镜只给一种主运动") if k in tr_src]
        # 规则本体必须落在铁律 ③ 的标题上 —— 只认散落在正文里的同名字符串会被交叉引用骗过
        rule_ok = bool(re.search(r"^###\s*③\s*默认不写运镜", tr_src, re.M))
        if gone:
            rep.fail("默认不写运镜", "technical-rules.md 缺要素: %s" % "、".join(gone))
        elif not rule_ok:
            rep.fail("默认不写运镜", "铁律 ③ 标题未写明「默认不写运镜」（规则本体缺失）")
        elif "禁止叠加" not in tr_src:
            rep.fail("默认不写运镜", "未写明「禁止叠加」运镜（画面撕裂铁律丢失）")
        elif stale:
            rep.fail("默认不写运镜", "仍残留旧「每镜必选一个运镜」强制表述: %s" % "、".join(stale))
        elif "这十三条" not in tr_src:
            rep.fail("默认不写运镜", "铁律条数口径丢失（technical-rules.md 应写「这十三条」）")
        else:
            sk_src = _read_text(SKILL_ROOT / "SKILL.md")
            if "默认不含运镜" not in sk_src:
                rep.fail("默认不写运镜", "SKILL.md 未同步「默认不含运镜」")
            elif "单一运镜" in sk_src:
                rep.fail("默认不写运镜", "SKILL.md 仍残留「单一运镜」旧表述")
            elif "通用技术铁律 **13 条**" not in sk_src:
                rep.fail("默认不写运镜", "SKILL.md 资源索引未同步为「通用技术铁律 **13 条**」")
            else:
                rep.ok("默认不写运镜", "默认不写运镜 + 词表留存 + 禁止叠加 + 首帧起点 均在位")

    # 16) 负面提示词模板（2026-09-28 新增：负面后缀此前只有"人物无清晰正脸"一条，
    #     而那正是被实拍证伪的强制规避 —— 现改为「通用底线自动附加 + 人物/物品场景档可选」）。
    #     校验：模板库在位（人物 5 档 + 物品 5 档）+ 铁律 ① 改为"不靠躲"并挂链
    #          + 生效态的旧强制（`- 人物只出现…`）已清除 + 各文档旧口径已清净。
    #     2026-09-29 追加：铁律 ② 由「AI 生成文字必乱码 → 画面不写字」**反转为
    #         「画面文字：可以写」**（实测 8 汉字 + 英文 + 数字全部写对、零乱码）。
    #         故同时校验 ② 已反转 + 通用底线已改为防伪影版 + 全库无旧断言残留。
    ntp = SKILL_ROOT / "references" / "negative-templates.md"
    tr_src = _read_text(SKILL_ROOT / "references" / "technical-rules.md")
    # ⚠️ 铁律 ① 只在**这一段内**判"生效态" —— technical-rules.md 下方留存着
    #    "旧版曾强制…已废止"的历史记录，对整个文件做裸串匹配会被它骗过
    #    （同类"匹配过宽"坑已第 4 次踩，务必保持段内匹配）。
    m1 = re.search(r"^###\s*①.*?(?=^###\s*②)", tr_src, re.M | re.S)
    rule1 = m1.group(0) if m1 else ""
    if not ntp.is_file():
        rep.fail("负面提示词模板", "缺少 references/negative-templates.md")
    elif not rule1:
        rep.fail("负面提示词模板", "technical-rules.md 里找不到铁律 ① 段落")
    else:
        nt_src = _read_text(ntp)
        need_nt = ["通用负面底线", "P1", "P2", "P3", "P4", "P5",
                   "O1", "O2", "O3", "O4", "O5"]
        gone_nt = [k for k in need_nt if k not in nt_src]
        rule1_gone = [k for k in ("不靠躲", "景别", "negative-templates.md") if k not in rule1]
        sk_src = _read_text(SKILL_ROOT / "SKILL.md")
        # 2026-09-29：铁律 ② 反转校验 —— ⚠️ 必须**段内匹配**：② 段里刻意保留了
        #   旧版原文的引述（"AI 生成文字必乱码"），对整个文件做裸串扫描会被它骗过
        #   （同类"匹配过宽"坑已第 6 次踩）。
        m2 = re.search(r"^###\s*②.*?(?=^###\s*③)", tr_src, re.M | re.S)
        rule2 = m2.group(0) if m2 else ""
        rule2_title_ok = bool(re.search(r"^###\s*②\s*画面文字[：:]\s*\*\*可以写\*\*", tr_src, re.M))
        # 2026-09-29 追加：② 必须写明「字体可指定」且**说清是靠特征不靠名字**（模型不能加载字体文件）
        rule2_font_ok = ("字体可指定" in rule2 and "不能加载字体文件" in rule2
                         and "阿里巴巴普惠体" in rule2)
        rule2_ban = re.findall(r"^-\s[^\n]*不写字[^\n]*$", rule2, re.M)
        ban_phrase = ("AI 生成文字必乱码", "写汉字必然乱码", "生成模型写汉字必然乱码",
                      "画面中不出现任何文字、数字、图表、字幕")
        ban_files = []
        for rel in ("SKILL.md", "references/interface-contract.md", "references/spec-template.md",
                    "references/example-walkthrough.md", "references/negative-templates.md",
                    "references/continuity.md"):
            _s = _read_text(SKILL_ROOT / rel)
            if any(k in _s for k in ban_phrase):
                ban_files.append(rel)
        stale_files = []
        for rel in ("SKILL.md", "references/interface-contract.md",
                    "references/spec-template.md", "references/example-walkthrough.md"):
            if "无清晰正脸" in _read_text(SKILL_ROOT / rel):
                stale_files.append(rel)
        if gone_nt:
            rep.fail("负面提示词模板", "模板库缺要素: %s" % "、".join(gone_nt))
        elif rule1_gone:
            rep.fail("负面提示词模板", "铁律 ① 缺要素: %s" % "、".join(rule1_gone))
        elif re.search(r"^\s*-\s*人物只出现", rule1, re.M):
            rep.fail(
                "负面提示词模板",
                "铁律 ① 仍残留生效态的「人物只出现背影/剪影/局部」强制（2026-09-28 已被实拍证伪）",
            )
        elif not re.search(r"\]\(references/negative-templates\.md\)", sk_src):
            rep.fail("负面提示词模板", "SKILL.md 未链接 negative-templates.md（规则读不到）")
        elif "通用负面底线" not in sk_src:
            rep.fail("负面提示词模板", "SKILL.md 编译公式未改为「通用负面底线」")
        elif not rule2_title_ok:
            rep.fail("负面提示词模板", "铁律 ② 未反转为「画面文字：可以写」（仍是旧禁令）")
        elif not rule2_font_ok:
            rep.fail("负面提示词模板", "铁律 ② 缺「字体可指定：靠特征不靠名字」条目（含普惠体范例）")
        elif rule2_ban:
            rep.fail("负面提示词模板", "铁律 ② 生效条款仍残留「不写字」禁令: %s" % rule2_ban[0][:40])
        elif "无乱码、无错字、无伪文字" not in nt_src:
            rep.fail("负面提示词模板", "通用负面底线未改为防伪影版（无乱码/错字/伪文字）")
        elif "画面中不出现任何文字、数字、图表、字幕" in nt_src:
            rep.fail("负面提示词模板", "通用负面底线仍残留旧「不出现任何文字」压制表述")
        elif ban_files:
            rep.fail("负面提示词模板",
                     "以下文件仍残留废止的「AI 生成文字必乱码」旧断言: %s" % "、".join(ban_files))
        elif stale_files:
            rep.fail(
                "负面提示词模板",
                "以下文件仍残留废止的「无清晰正脸」: %s" % "、".join(stale_files),
            )
        else:
            rep.ok(
                "负面提示词模板",
                "人物 5 档 + 物品 5 档 + 通用底线在位；铁律① 已改为「不靠躲」；"
                "铁律② 可写字 + 字体可控（靠特征）；旧口径已清净",
            )

    # 17) 跨镜连贯与人物一致性（2026-09-29 新增：多镜片子"像不像同一部片"取决于
    #     人物 / 场景 / 商品三者的一致性。旧版本把「人物设定卡」埋在示例文件的
    #     "可选进阶技法"小节里，跨镜一致性只能靠临场发挥 ⇒ 现提升为标准动作，
    #     并连同连贯三档、锁死纪律、口播边界独立成文件 continuity.md）。
    #     校验：三档在位 + 设定卡三类 + 锁死纪律 + 口播边界 + 铁律① 挂链。
    ctp = SKILL_ROOT / "references" / "continuity.md"
    tr_src = _read_text(SKILL_ROOT / "references" / "technical-rules.md")
    sk_src = _read_text(SKILL_ROOT / "SKILL.md")
    if not ctp.is_file():
        rep.fail("跨镜连贯", "缺少 references/continuity.md")
    else:
        ct_src = _read_text(ctp)
        need_ct = ["A 软衔接", "B 图编辑延续", "C 尾帧硬衔接", "hunyuan-image-alpha-edit",
                   "ffmpeg", "人物设定卡", "场景设定卡", "商品设定卡",
                   "五条锁死纪律", "lip sync", "数字人口播",
                   # 2026-09-29 新增（鼠标拿反事故）：商品卡必填（含单镜）+ 朝向/持握 + 形象档 + 单调提示
                   "人物形象档", "持握接触点", "朝向", "含单镜", "单调"]
        gone_ct = [k for k in need_ct if k not in ct_src]
        # ⚠️ 规则本体必须匹配**铁律标题**、链接必须匹配**链接目标** ——
        #    technical-rules.md 正文里散落着 "continuity.md" 字样（铁律 ①⑫ 两处引用），
        #    对整个文件做裸串匹配会被它骗过（"匹配过宽"坑已第 5 次踩）。
        rule12_ok = bool(re.search(r"^###\s*⑫\s*跨镜连贯", tr_src, re.M))
        m1b = re.search(r"^###\s*①.*?(?=^###\s*②)", tr_src, re.M | re.S)
        rule1b = m1b.group(0) if m1b else ""
        # ⚠️ 铁律 ⑬ 是"商品卡必填"的规则本体，同样必须匹配**铁律标题**
        rule13_ok = bool(re.search(r"^###\s*⑬\s*实物必须先落", tr_src, re.M))
        # 商品卡触发条件必须写明"含单镜" —— 旧版写"2 镜以上"，单镜直接跳过（2026-09-29 拿反事故根因）
        single_shot_ok = "含单镜" in ct_src
        stale_trigger = bool(re.search(
            r"出现在\s*\*\*2\s*镜以上\*\*[^\n]*就必须先写设定卡", ct_src))
        if gone_ct:
            rep.fail("跨镜连贯", "continuity.md 缺要素: %s" % "、".join(gone_ct))
        elif not rule12_ok:
            rep.fail("跨镜连贯", "technical-rules.md 缺铁律 ⑫「跨镜连贯」（规则本体缺失）")
        elif not rule13_ok:
            rep.fail("跨镜连贯", "technical-rules.md 缺铁律 ⑬「实物必须先落商品设定卡」（规则本体缺失）")
        elif not single_shot_ok:
            rep.fail("跨镜连贯", "continuity.md 未写明商品卡触发条件「含单镜」（单镜会被跳过）")
        elif stale_trigger:
            rep.fail("跨镜连贯", "continuity.md 仍残留旧触发条件「2 镜以上才写设定卡」（单镜事故根因）")
        elif "标准动作" not in rule1b:
            rep.fail("跨镜连贯", "铁律 ① 未把人物设定卡写成「标准动作」（仍是可选技法）")
        elif not re.search(r"\]\(continuity\.md\)", rule1b):
            rep.fail("跨镜连贯", "铁律 ① 未挂链 continuity.md（设定卡读不到）")
        elif not re.search(r"\]\(references/continuity\.md\)", sk_src):
            rep.fail("跨镜连贯", "SKILL.md 未链接 continuity.md")
        else:
            rep.ok("跨镜连贯", "三档 + 设定卡三类（含单镜触发）+ 人物形象档 + 单调提示 + 铁律⑬ 均在位")

    # 18) 基础框架原则 + 用户优先（2026-09-29 新增）：技能定位收敛为「只做基础框架」，
    #     使用者意见为最高优先级 —— 这是**元原则**，优先于包内其余一切条款，
    #     故必须三处同在：SKILL.md 定位段 + SKILL.md 权限表 #2 + interface-contract 元原则段。
    #     ⚠️ 判定用「修改意见永远优先」而非带主语的完整句 —— 定位段写的是"使用者的修改意见永远优先"，
    #        权限表写的是"用户修改意见永远优先"，两者主语不同，短串才两处都命中。
    sk_loc = re.search(r"\*\*定位\*\*：.{0,900}", sk_src)
    sk_loc_txt = sk_loc.group(0) if sk_loc else ""
    icp = SKILL_ROOT / "references" / "interface-contract.md"
    ic_src = _read_text(icp) if icp.is_file() else ""
    miss_fw = [k for k in ("只提供基础框架", "修改意见永远优先") if k not in sk_loc_txt]
    if miss_fw:
        rep.fail("基础框架原则", "SKILL.md 定位段缺: %s" % "、".join(miss_fw))
    elif not re.search(r"^\|\s*2\s*\|\s*\*\*用户修改意见永远优先\*\*", sk_src, re.M):
        rep.fail("基础框架原则", "SKILL.md 权限表 #2 未改为「用户修改意见永远优先」")
    elif "技能只做基础框架" not in ic_src:
        rep.fail("基础框架原则", "interface-contract.md 缺「技能只做基础框架」元原则")
    elif "使用者的修改意见永远优先" not in ic_src:
        rep.fail("基础框架原则", "interface-contract.md 缺「使用者修改意见永远优先」元原则")
    elif "物理限制" not in sk_loc_txt:
        rep.fail("基础框架原则", "SKILL.md 未写明用户优先的边界（物理限制不可协商）")
    else:
        rep.ok("基础框架原则", "「只做基础框架 + 用户意见永远优先」三处同在（定位段 / 权限表 / 契约元原则）")


def _install_cmd(packages) -> str:
    """拼安装命令；优先用 _deps 的统一实现（带国内镜像），取不到时退回最朴素的写法。

    ⚠️ 必须**动态拼**而不是硬编码：形态 2 剥离 FULL-ONLY 块后 OPTIONAL_DEPS 里没有
    edge-tts，硬编码字符串会把形态 2 不需要的包报给用户（2026-10-02 修的就是这个）。
    """
    try:
        from _deps import pip_install_command
        return pip_install_command(list(packages))
    except Exception:  # noqa: BLE001 - 自检不该因取不到工具函数而中断
        return "python -m pip install " + " ".join(packages)


def _external_tools():
    """用**包内脚本自己的探测链**找 ffmpeg/ffprobe。

    返回 (ffmpeg, ffprobe_or_ffmpeg, is_ffprobe_fn)。

    刻意复用 ingest_media / render_video 的探测函数而不是在这里重写 shutil.which：
    自检要回答的问题是「脚本实际跑起来能不能找到 ffmpeg」，包括 pip 装的
    imageio-ffmpeg 兜底是否生效。任何异常都吞掉 —— 探测失败不该让自检崩。
    """
    try:
        import importlib
        render = importlib.import_module("render_video")
        ingest = importlib.import_module("ingest_media")
        ff, probe, _d = render.find_ffmpeg()
        tool, _dd = ingest.find_ffprobe()
        return ff or tool, probe, getattr(render, "is_ffprobe", None)
    except Exception:  # noqa: BLE001
        return None, None, None


def check_env(rep: Report, strict: bool) -> None:
    level = rep.fail if strict else rep.warn

    if sys.version_info < MIN_PYTHON:
        rep.fail(
            "Python 版本",
            "%d.%d.%d 低于要求的 %d.%d"
            % (sys.version_info[:3] + MIN_PYTHON[:2]),
        )
    else:
        rep.ok("Python 版本", "%d.%d.%d" % sys.version_info[:3])

    absent = []
    for mod in OPTIONAL_DEPS:
        try:
            __import__(mod)
        except Exception:  # noqa: BLE001
            absent.append(mod)
    if absent:
        level(
            "第三方依赖",
            "未安装: %s —— 步骤 2/3/4 会降级或中断；步骤 5（草稿下载）不受影响。"
            "安装命令: %s" % (", ".join(absent), _install_cmd(OPTIONAL_DEPS)),
        )
    else:
        rep.ok("第三方依赖", ", ".join(OPTIONAL_DEPS))

    absent_b = []
    for mod in ROUTE_B_DEPS:
        try:
            __import__(mod)
        except Exception:  # noqa: BLE001
            absent_b.append(mod)
    if absent_b:
        rep.warn(
            "路线 B 依赖",
            "未安装: %s —— 仅「全自动出片」第 ④ 步（本地直写剪映草稿）不可用；"
            "第 ③ 步 MP4 渲染与路线 A 全链路不受影响。"
            "安装命令: %s" % (", ".join(absent_b), _install_cmd(ROUTE_B_DEPS)),
        )
    else:
        rep.ok("路线 B 依赖", ", ".join(ROUTE_B_DEPS))

    # 外部程序 ffmpeg / ffprobe（2026-10-02 新增检查项）
    # 「全自动出片」第 ① 步（探测素材）与第 ③ 步（渲 MP4）依赖它们，而它们**不在 pip
    # 体系里** —— 过去这是整条链路唯一必须由用户手工安装的环节，而且自检还查不到：
    # 用户会看到「自检全绿」，然后在第 ① 步撞墙。现在 pip 的 imageio-ffmpeg 自带 ffmpeg，
    # 缺了也能自动补齐，所以这里只告警，并把可直接执行的命令给出来。
    ff, probe, is_ffprobe_fn = _external_tools()
    if ff:
        detail = "ffmpeg=%s" % os.path.basename(ff)
        if probe and is_ffprobe_fn and is_ffprobe_fn(probe):
            detail += " ｜ ffprobe=%s" % os.path.basename(probe)
        else:
            detail += " ｜ 无 ffprobe：素材探测改走 ffmpeg stderr 解析（duration 精度 0.01s）"
        rep.ok("外部程序 ffmpeg", detail)
    else:
        rep.warn(
            "外部程序 ffmpeg",
            "未找到 ffmpeg —— 「全自动出片」第 ① 步（探测素材）/ 第 ③ 步（渲 MP4）"
            "会以退出码 3 中断；草稿链路不受影响。可由 agent 自动安装（免管理员权限、"
            "不需配 PATH）：%s" % _install_cmd([FFMPEG_PIP_PACKAGE]),
        )

    roots = []
    if sys.platform == "darwin":
        roots += [
            Path.home() / "Movies" / "JianyingPro",
            Path.home() / "Movies" / "CapCut",
        ]
    else:
        local = os.environ.get("LOCALAPPDATA")
        if local:
            roots += [Path(local) / "JianyingPro", Path(local) / "CapCut"]
    found = [str(p) for p in roots if p.is_dir()]
    if found:
        rep.ok("剪映安装痕迹", ", ".join(found[:2]))
    else:
        level(
            "剪映安装痕迹",
            "未检测到剪映；步骤 5 会降级导出到 ./capcut_draft_output/（exit 0，不中断）",
        )

    rep.ok("运行环境", "%s / %s" % (sys.platform, sysconfig.get_platform()))


# ---------------------------------------------------------------- 入口

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="视频生成助手 离线自检（无需网络、无需 API Key、无需剪映）"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="环境类问题（缺第三方依赖 / 未装剪映）也判为失败",
    )
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    parser.add_argument("--quiet", action="store_true", help="只输出结论行")
    args = parser.parse_args(argv)

    rep = Report()
    check_skill_md(rep)
    check_files(rep)
    check_depth(rep)
    check_registry(rep)
    if IS_ASSEMBLER:            # 完整形态带生成链路，跑零生成守卫会自相矛盾
        check_no_generation(rep)
    check_no_theme_residue(rep)
    check_resolution_sync(rep)
    check_behavior(rep)
    check_env(rep, args.strict)

    ok_n, warn_n, fail_n = rep.count("OK"), rep.count("WARN"), rep.count("FAIL")

    if args.json:
        payload = {
            "status": "ok" if (fail_n == 0 and (warn_n == 0 or not args.strict)) else "failed",
            "ok": ok_n,
            "warnings": warn_n,
            "failures": fail_n,
            "checks": [{"level": lv, "name": n, "detail": d} for lv, n, d in rep.rows],
        }
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    else:
        if not args.quiet:
            sys.stdout.write("jianying-assistant selfcheck  (%s)\n" % SKILL_ROOT)
            sys.stdout.write("-" * 72 + "\n")
            for lv, name, detail in rep.rows:
                sys.stdout.write("[%-4s] %-34s %s\n" % (lv, name, detail))
            sys.stdout.write("-" * 72 + "\n")

        if fail_n:
            sys.stdout.write("selfcheck: FAILED  (%d failed, %d warnings)\n" % (fail_n, warn_n))
        elif warn_n:
            sys.stdout.write("selfcheck: OK  (%d warnings)\n" % warn_n)
        else:
            sys.stdout.write("selfcheck: OK\n")

    return 1 if fail_n else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
