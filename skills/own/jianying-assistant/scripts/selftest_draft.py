# -*- coding: utf-8 -*-
"""剪映草稿格式维护探针 —— 剪映升级后，用它把「发现 → 定位 → 修复」压到最短。

两种用法
--------
    <python> selftest_draft.py --make                  # 生成「全动作探针草稿」（一段一个动作）
    <python> selftest_draft.py --scan                  # 维护扫描：版本 / 桶名表 / 纳管状态 / 明文快照
    <python> selftest_draft.py --scan --json           # 同上，输出一行 JSON

────────────────────────────────────────────────────────────────────────
先说清楚：**能自动做什么、做不到什么**（2026-10-01 与 10-02 两次实测，剪映 11.5.0.14471）
────────────────────────────────────────────────────────────────────────
做不到：
  ✗「剪映一更新就第一时间知道」—— 剪映没有 changelog / API / 公告，物理上不可能。
  ✗「自动读出剪映**主文件**的结构」—— 剪映的主文件 `draft_content.json` / `draft_meta_info.json`
    以及 `.backup/<时间线ID>/*.save.bak` / `*.close.bak` **一律加密**（实测）。
    （早先「剪映把主数据写回明文 draft_info.json」的说法经复核是误判；另外
     `platform.app_version=5.9.0` 本身**也不是**服务端签名 —— pyJianYingDraft 自带模板同样是
     5.9.0 且 `os=windows`，服务端产物是 `os=mac`。）
  ✗「从文件判断用户有没有在剪映里打开过」—— 实测**做不到**：剪映客户端只要在运行，就会
    自动扫描草稿根里的新草稿并**纳管**（建 `Timelines/`、写 sidecar、加密主文件）。
    对照实验：草稿根**之外**用 pyJianYingDraft 新建的草稿 20s 后仍只有 2 个文件且恒明文。
    所以 `draft_settings.real_edit_keys`（未打开的新草稿也是 1）、sidecar 文件齐不齐、
    主文件是否已加密，**都不是**「用户打开过」的判据。

能自动做（都基于剪映留下的**明文**痕迹）：
  ⓪ **`.backup/<时间线ID>/*.load.bak` —— 剪映自己写的明文草稿快照，本脚本 diff 层的有效来源。**
     2026-10-02 实测：它**确实**与我们写入的结构不同（多 5 个段字段
     `enable_adjust_mask / enable_hsl / render_timerange / responsive_layout / source`，
     多素材桶 `placeholder_infos`），可直接对照更新 `draft_format.py`；
     而 `.backup/<ts>_<hash>.load.bak`（根层）与根 `draft_info.json`、`Timelines/*/draft_info.json`
     三处则与我们写入**逐字节相同**（剪映只做原样搬运）。
  ① `Timelines/<id>/template.tmp` —— 剪映自己的模板骨架（明文），带 `new_version` 与
     **该代素材桶名全表** ⇒ 可自动发现「版本代变了 / 桶名表增删了」。**这是最稳的主信号。**
     实测证据：`new_version=69.0.0` 用桶 `masks`；`75.0.0` 删掉 `masks`、改为 `common_mask`
     —— 正是「pyJianYingDraft 按 5.9 写的蒙版在剪映 11.x 不渲染」的结构根因。
     ⚠️ 注意同名不同源：草稿内容里的 `new_version` 实测恒为 `110.0.0`（**来自 pyJianYingDraft
     自带模板** `assets/draft_content_template.json`），与 `template.tmp` 的剪映模板代
     `75.0.0` 不是一个东西，别混用。
  ② `Timelines/` 是否存在 —— 剪映**已纳管**该草稿的可靠信号（pyJianYingDraft 从不创建它）。
  ③ **`.backup/<时间线ID>/*.load.bak` 是剪映自己写的明文草稿快照**（实测结构与我们不同，
     见上「能自动做 ⓪」）⇒ **这是最新、最可靠的结构来源**；脚本会把它与「我们写了什么」
     逐桶 diff（我方内容优先取 `draft_content.json`，它被加密时退回双写的 `draft_info.json`）。

因此标准维护流程是「半自动」：脚本负责发现差异（版本守卫 + 桶名表比对）、给出差异清单；
人只做两件不可替代的事 —— **目视确认效果** 与 **改 `draft_format.py` 表里的值**。
详见 `references/draft-maintenance.md`。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from _deps import JsonArgumentParser, require  # noqa: E402

# pyJianYingDraft 不在 import 期加载（2026-10-02 改）：与 write_draft.py 同一理由 ——
# 缺它时 `--help` 也必须可用（SKILL.md 契约）。真正的加载发生在 main() 解析完参数之后。
import draft_format as DF  # noqa: E402
import write_draft as WD  # noqa: E402

EXIT_OK = 0
EXIT_FINDINGS = 1        # 扫出需要注意的差异（不是崩溃）
EXIT_USAGE = 2
EXIT_DEPS = 3

STATE_PATH = os.path.join(HERE, ".draft_state.json")
PROBE_NAME = "ZZ_直写探针_全动作"
PROBE_SECONDS = 2.5      # 每个动作段的时长

# 剪映「纳管」草稿时写下的 sidecar 文件（明文或固定文件名）。
#
# ⚠️⚠️ 2026-10-02 实测纠正 —— 这**不是「用户打开过」的判据**，别再当判据用：
#   剪映客户端只要在运行，就会**自动扫描草稿根里的新草稿并纳管**（建 Timelines/、
#   写下列 sidecar、把 draft_content.json 加密）。对照实验：在草稿根**之外**用
#   pyJianYingDraft 新建的草稿 20s 后仍只有 draft_content.json + draft_meta_info.json
#   两个文件、且恒为明文；放进草稿根的两份新草稿（用户从未打开）则 6/6 签名文件齐全。
#   ⇒ 命中与否只说明「剪映已纳管」，与用户是否打开、是否目视确认**无关**。
JY_MANAGED_FILES = ("draft_settings", "timeline_layout.json", "draft_cover.jpg",
                    "draft.extra", "attachment_pc_common.json", "performance_opt_info.json")

# 剪映纳管的**可靠**信号：Timelines/ 目录。pyJianYingDraft 从不创建它（见根外对照实验），
# 只有剪映处理过该草稿才会出现。
JY_MANAGED_MARKER = "Timelines"


def log(msg):
    sys.stderr.write("%s\n" % msg)
    sys.stderr.flush()


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def _read_ini(path):
    """读 [Section] key=value 形式的明文 INI（draft_settings 就是这种）。"""
    out = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("[") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


# =========================================================================
# 一、生成全动作探针草稿
# =========================================================================

PROBE_ACTIONS = [
    # (段序号, 说明, plan 里的额外字段)
    ("对照｜什么都不加", {}),
    ("关键帧｜画面左→右位移", {"motion": "pan_right"}),
    ("蒙版｜圆形", {"mask": {"type": "circle", "size": 0.6}}),
    ("滤镜｜高清黑白", {"color": {"filter": "高清黑白", "intensity": 100}}),
    ("蒙版｜星形 + 入场渐显", {"mask": {"type": "星形", "size": 0.6},
                              "animation": {"type": "渐显", "duration": 0.6}}),
    ("淡入淡出｜无入场动画 → 渐显+渐隐动画", {"fade": {"in": 0.4, "out": 0.4},
                              "transition_after": {"type": "叠化", "duration": 0.5}}),
    # 同段已有入场动画 ⇒ 淡入**与淡出都**走 alpha 关键帧（出场渐隐动画会与关键帧撞不透明度）
    ("淡入淡出｜已有入场动画 → 淡入淡出均走alpha关键帧",
     {"animation": {"type": "放大", "duration": 0.6}, "fade": {"in": 0.5, "out": 0.5}}),
]


def _gen_probe_media(work_dir, count, w, h, fps, seconds, warnings):
    """用 ffmpeg 生成自包含的测试素材（纯色 + 序号），避免依赖用户的素材文件。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None, None
    os.makedirs(work_dir, exist_ok=True)
    colors = ["0x1f3a93", "0x117a4b", "0x8e44ad", "0xb9770e", "0x2c3e50", "0x943126"]
    vids = []
    for i in range(count):
        p = os.path.join(work_dir, "probe_%d.mp4" % (i + 1))
        if not os.path.isfile(p):
            cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                   "-f", "lavfi", "-i",
                   "color=c=%s:s=%dx%d:r=%d:d=%.3f" % (colors[i % len(colors)], w, h, fps, seconds),
                   "-vf", "drawtext=text='%d':fontsize=%d:fontcolor=white:"
                          "x=(w-text_w)/2:y=(h-text_h)/2" % (i + 1, int(h / 8)),
                   "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", p]
            r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
            if r.returncode != 0 or not os.path.isfile(p):
                warnings.append("生成探针素材失败（段 %d）：%s" % (i + 1, (r.stderr or "")[-200:]))
                return None, None
        vids.append(p)
    # 一条正弦音，用来验证音频轨也能写入
    audio = os.path.join(work_dir, "probe_tone.wav")
    if not os.path.isfile(audio):
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
               "sine=frequency=440:sample_rate=48000:duration=%.3f" % (seconds * 2),
               "-c:a", "pcm_s16le", audio]
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            warnings.append("生成探针音频失败：%s" % (r.stderr or "")[-200:])
            audio = None
    return vids, audio


def build_probe_plan(vids, audio, w, h, fps, seconds):
    """一段一个动作的探针 plan（便于在剪映里逐项目视定位）。"""
    items, media_items, subtitles = [], [], []
    cursor = 0.0
    for i, (label, raw_extra) in enumerate(PROBE_ACTIONS):
        extra = dict(raw_extra)          # PROBE_ACTIONS 是模块常量，不能就地改
        sid = "v%03d" % (i + 1)
        media_items.append({"id": sid, "type": "video", "path": vids[i], "duration": seconds})
        item = {"index": i, "source_id": sid, "src_in": 0.0, "duration": seconds}
        trans = extra.pop("transition_after", None)
        item.update({k: v for k, v in extra.items() if k != "transition_after"})
        items.append(item)
        subtitles.append({"text": "%d. %s" % (i + 1, label), "start": cursor + 0.1,
                          "end": cursor + seconds - 0.1})
        if trans:
            items[-1]["_probe_transition"] = trans
        cursor += seconds
    transitions = []
    for i, item in enumerate(items):
        tr = item.pop("_probe_transition", None)
        if tr:
            transitions.append({"after_index": i, "type": tr["type"], "duration": tr["duration"]})
    if audio:
        media_items.append({"id": "a001", "type": "audio", "path": audio, "duration": cursor})
    plan = {
        "meta": {"title": PROBE_NAME, "resolution": "720p", "aspect_ratio": "9:16",
                 "fps": fps, "style": "格式探针"},
        "timeline": items,
        "transitions": transitions,
        "overlays": [],
        "audio": {"keep_original": True, "original_volume": 1.0,
                  "bgm": ({"path": audio, "volume": 0.2, "fade_in": 0.5, "fade_out": 0.5}
                          if audio else None)},
        "tts": {"enabled": False, "segments": []},
        "subtitles": subtitles,
        "titles": [{"text": PROBE_NAME, "start": 0.1, "end": 2.0}],
    }
    media_index = {"items": media_items, "summary": {"total_count": len(media_items)}}
    return plan, media_index


def do_make(out_dir, warnings, name=None):
    """生成探针草稿；返回 (draft_dir, result_dict)。

    所有探针副产品都放在**草稿目录内**的 `_probe/` 下（素材/plan/索引），
    绝不往草稿根目录里丢杂物 —— 那是剪映的地盘。
    """
    name = name or PROBE_NAME
    w, h, fps = 720, 1280, 30
    presets = WD._load_style_tables(warnings)
    prof, evidence = DF.detect_jianying_profile(out_dir)
    warnings.extend(evidence.get("warnings") or [])

    class Opt:
        pass

    opt = Opt()
    opt.draft_root = out_dir
    opt.name = name
    opt.allow_replace = True
    opt.no_advanced = False
    opt.font = None
    opt.tts_audio_dir = None

    # 先 create_draft（它会 rmtree 同名目录），再把探针素材生成进草稿目录内。
    # open_draft 只从 plan 里取 meta，所以这里先给一个最小 plan。
    try:
        script, draft_name, draft_dir, canvas = WD.open_draft({"meta": {"title": name}},
                                                              presets, opt, warnings)
    except (OSError, PermissionError) as exc:
        # 最常见：剪映正开着这份草稿，目录被占用 → rmtree/改名被系统拒绝。
        print(json.dumps({
            "status": "error",
            "error": "无法重建草稿目录 %s：%s" % (os.path.join(out_dir, name), exc),
            "hint": "该草稿名可能正被剪映占用（剪映开着这份草稿）。"
                    "关掉剪映后重跑；或换名字：--name ZZ_直写探针_全动作B",
            "exit_code": EXIT_USAGE,
        }, ensure_ascii=False))
        raise SystemExit(EXIT_USAGE)
    work = os.path.join(draft_dir, "_probe")
    vids, audio = _gen_probe_media(work, len(PROBE_ACTIONS), w, h, fps, PROBE_SECONDS, warnings)
    if not vids:
        shutil.rmtree(draft_dir, ignore_errors=True)
        print(json.dumps({
            "status": "error",
            "error": "无法生成探针素材：需要本机有 ffmpeg（PATH 可命中）。",
            "hint": "安装 ffmpeg 后重跑；或用 write_draft.py 直接写你自己的 edit_plan。",
            "exit_code": EXIT_DEPS,
        }, ensure_ascii=False))
        raise SystemExit(EXIT_DEPS)

    plan, media_index = build_probe_plan(vids, audio, w, h, fps, PROBE_SECONDS)
    plan_path = os.path.join(work, "probe_edit_plan.json")
    mi_path = os.path.join(work, "probe_media_index.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    with open(mi_path, "w", encoding="utf-8") as f:
        json.dump(media_index, f, ensure_ascii=False, indent=2)

    staged, missing, remote = WD.stage_assets(plan, WD.build_media_map(media_index), draft_dir, warnings)
    if missing or remote:
        warnings.append("探针素材未全部就位：缺失 %s；公网 %s" % (missing, remote))
    info = WD.fill_draft(script, draft_dir, plan, staged, canvas, presets, opt, warnings)
    result = WD.calibrate_and_write(draft_dir, draft_name, prof, info, warnings)

    log("")
    log("=== 探针草稿已生成 ===")
    log("  目录：%s" % draft_dir)
    log("  结构档案：%s（剪映模板代 %s）" % (prof["key"], evidence.get("new_version")))
    log("  计数：%s" % json.dumps(result["fingerprint"]["counts"], ensure_ascii=False))
    log("  目视对照表（每段 %ss，从 0s 起顺排）：" % PROBE_SECONDS)
    for i, (label, _e) in enumerate(PROBE_ACTIONS):
        log("    第 %d 段 %5.1f–%5.1fs ｜ %s" % (i + 1, i * PROBE_SECONDS, (i + 1) * PROBE_SECONDS, label))
    log("  ⚠️ 探针素材是 ffmpeg 生成的纯色块 + 序号，用来看「动作有没有生效」，不是成片。")
    log("  下一步：在剪映里打开它 → 逐段确认 → 若有用不上的动作，跑 --scan 拿差异清单。")

    return draft_dir, {
        "status": "success", "draft_dir": draft_dir, "draft_name": draft_name,
        "profile_key": prof["key"], "jianying_template_new_version": evidence.get("new_version"),
        "plan": plan_path, "media_index": mi_path,
        "counts": result["fingerprint"]["counts"],
        "legend": [{"index": i + 1, "start": round(i * PROBE_SECONDS, 2),
                    "end": round((i + 1) * PROBE_SECONDS, 2), "action": lbl}
                   for i, (lbl, _e) in enumerate(PROBE_ACTIONS)],
        "warnings": warnings,
    }


# =========================================================================
# 二、维护扫描
# =========================================================================

def _looks_like_draft(d):
    """草稿形态判定：同时有 tracks(list) 与 materials(dict) 才算。

    必要性（实测）：`.backup/projectBackUp/*.bak` 是 project.json 一类的小文档（~478B，无
    tracks/materials）。不过滤掉的话，它会被当成「一份连我们的桶都没有的快照」，
    刷出 55 个桶的假差异，把真信号淹没。
    """
    return isinstance(d, dict) and isinstance(d.get("tracks"), list) \
        and isinstance(d.get("materials"), dict)


def _brief(items, limit=14):
    """把差异列表压成一行，超长就折叠 —— 防止 55 个桶的差异把真信号淹掉。"""
    items = list(items or [])
    if not items:
        return "无"
    if len(items) <= limit:
        return str(items)
    return "%s …等 %d 项" % (items[:limit], len(items))


def _plain_snapshots(draft_dir):
    """找出剪映留下的**明文**且**草稿形态**的快照（**按内容去重**）。

    本机实测（2026-10-02 复查）的候选位置与性质：
      · `.backup/<ts>_<hash>.load.bak`                  —— 剪映写出的明文快照
      · `.backup/<时间线ID>/<ts>_<hash>.load.bak`        —— **剪映自己的明文快照**：
        结构与我们的写入**不同**（实测多 5 个段字段 `enable_adjust_mask / enable_hsl /
        render_timerange / responsive_layout / source` 与素材桶 `placeholder_infos`），
        这正是维护机制要抓的东西 ⇒ 本层「自动 diff」**是有效的**。
      · `.backup/projectBackUp/*.bak`                   —— project.json，非草稿形态，须过滤
      · `.backup/<时间线ID>/*.save.bak` / `*.close.bak`  —— 实测恒为密文

    ⚠️ **同名重复（2026-10-02 实测纠正）**：剪映会把**同一份**快照在 `.backup/` 根与
    `.backup/<时间线ID>/` **各写一份** —— 实测两处 md5 逐字节相同（文件名里的 hash 即
    内容 md5，实测 `20261002184418_50a4d2….load.bak` 两处同时存在且 md5 一致）。
    若不去重，「明文快照 N 份」会虚高一倍、同一处结构差异会被报两次。
    故此处**按草稿内容去重**，重复副本只登记进 `duplicates`（信息不丢，但不重复参与 diff）。
    """
    out, seen = [], {}
    bk = os.path.join(draft_dir, ".backup")
    if not os.path.isdir(bk):
        return out
    for root, _dirs, files in os.walk(bk):
        for n in sorted(files):
            if not (n.endswith((".bak", ".tmp")) or n == "draft_content.json.bak"):
                continue
            p = os.path.join(root, n)
            d = _read_json(p)
            if not _looks_like_draft(d):
                continue
            # 规范化 JSON 文本作去重键：内容一致即同一份快照（不引入 hashlib 依赖）
            key = json.dumps(d, sort_keys=True, ensure_ascii=False)
            rel = os.path.relpath(p, draft_dir).replace(os.sep, "/")
            if key in seen:
                seen[key]["duplicates"].append(rel)
                continue
            rec = {"path": p, "rel": rel, "size": os.path.getsize(p),
                   "mtime": time.strftime("%m-%d %H:%M:%S", time.localtime(os.path.getmtime(p))),
                   "duplicates": [], "doc": d}
            seen[key] = rec
            out.append(rec)
    return out


def _doc_digest(doc):
    """草稿结构的「形状指纹」：顶层键 / 素材桶 / 段字段 —— 用于与快照 diff。"""
    mats = doc.get("materials") or {}
    segs = [s for t in (doc.get("tracks") or []) for s in (t.get("segments") or [])]
    seg_keys = set()
    for s in segs:
        seg_keys |= set(s.keys())
    return {
        "top_keys": set(doc.keys()),
        "buckets": set(mats.keys()),
        # 只统计**非空**的桶：剪映序列化时会丢掉空数组桶，若拿「全部键」比对，
        # 会把「我们声明了 45 个桶但没往里面放东西」误报成「桶被剪映删了」。
        "buckets_nonempty": {k for k, v in mats.items() if isinstance(v, list) and v},
        "seg_keys": seg_keys,
        "app_version": (doc.get("platform") or {}).get("app_version"),
        "new_version": doc.get("new_version"),
        "n_segments": len(segs),
        "mask_bucket_hit": [b for b in ("masks", "common_mask") if mats.get(b)],
    }


def _scan_our_drafts(root):
    """扫我们自己写过的草稿（以 .ai_draft_meta.json 为准），报告剪映侧的痕迹与差异。"""
    found = []
    if not os.path.isdir(root):
        return found
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        fp_path = os.path.join(d, WD.FINGERPRINT_NAME)
        fp = _read_json(fp_path)
        if not isinstance(fp, dict):
            continue
        rec = {"draft": name, "dir": d, "fingerprint": fp, "findings": [], "notes": [],
               "snapshots": []}

        # 剪映是否纳管过（Timelines/ 是可靠信号；sidecar 只作登记）
        rec["managed_files"] = [f for f in JY_MANAGED_FILES if os.path.isfile(os.path.join(d, f))]
        rec["managed_by_jianying"] = os.path.isdir(os.path.join(d, JY_MANAGED_MARKER))
        if not rec["managed_by_jianying"]:
            rec["notes"].append(
                "剪映尚未纳管（无 Timelines/）→ 说明剪映还没扫到这份草稿；"
                "目视确认也就一定还没做。")

        settings = _read_ini(os.path.join(d, "draft_settings"))
        rec["draft_settings"] = settings
        # ⚠️ 实测纠正：`real_edit_keys` 在**从未被打开**的新草稿上也是 1（剪映纳管时就写），
        #    四份草稿（含两份从未打开）实测全为 1；real_edit_seconds 也只是纳管耗时的十几秒。
        #    ⇒ 不能当「被编辑过」的判据，仅作参考值登记、不做断言。

        content = os.path.join(d, "draft_content.json")
        rec["content_is_plain"] = False
        if os.path.isfile(content):
            rec["content_is_plain"] = isinstance(_read_json(content), dict)
        # ⚠️ 实测纠正：非明文是**常态**（剪映纳管/保存后一律加密），**不等于**用户打开过；
        #    反过来「仍为明文」也不等于没被纳管（要看 Timelines/）。
        #
        # 「我们写了什么」的取法：优先 draft_content.json；它一旦被剪映加密就读不到了，
        # 退回我们**双写**的 draft_info.json（实测仍为明文，且与指纹逐项吻合）。
        # 不这么做的话，diff 层会因为「读不到 ours」而**永久静默**、什么都报不出来。
        ours = None
        for cand in ("draft_content.json", "draft_info.json"):
            doc = _read_json(os.path.join(d, cand))
            if isinstance(doc, dict):
                ours, rec["ours_source"] = doc, cand
                break

        snaps = _plain_snapshots(d)
        rec["plain_snapshot_count"] = len(snaps)
        dup_total = sum(len(s.get("duplicates") or []) for s in snaps)
        if dup_total:
            rec["notes"].append(
                "剪映把同一份快照在 `.backup/` 根与 `.backup/<时间线ID>/` 各写了一份"
                "（实测逐字节相同）—— 已按内容去重，%d 份重复副本不参与差异比对。"
                % dup_total)
        identical = bool(snaps) and isinstance(ours, dict)
        for s in snaps:
            digest = _doc_digest(s["doc"])
            # 用**相对路径**定位快照：`.backup/x.load.bak` 与 `.backup/<id>/x.load.bak`
            # 同名（内容相同、已被上面去重），若只显示 basename 会得到两条无法区分的文本。
            rec["snapshots"].append({"path": s["rel"], "mtime": s["mtime"],
                                     "app_version": digest["app_version"],
                                     "new_version": digest["new_version"],
                                     "n_segments": digest["n_segments"],
                                     "mask_bucket_hit": digest["mask_bucket_hit"]})
            if isinstance(ours, dict):
                a, b = _doc_digest(ours), digest
                only_snap = sorted(b["buckets"] - a["buckets"])
                # 「我方用到但快照里没有」只算**非空**的桶（见 _doc_digest 注释）
                only_ours = sorted(a["buckets_nonempty"] - b["buckets"])
                seg_extra = sorted(b["seg_keys"] - a["seg_keys"])
                if only_snap or seg_extra:
                    identical = False
                    rec["findings"].append(
                        "明文快照 %s 里有我们没写的东西 → 素材桶新增 %s；段字段新增 %s"
                        "（这是**剪映侧**的明文结构样本，可对照评估是否要写进 draft_format.py）"
                        % (s["rel"], _brief(only_snap), _brief(seg_extra)))
                if only_ours:
                    identical = False
                    rec["findings"].append(
                        "我方**用到**、但快照 %s 里没有的素材桶 %s → 若对应效果在剪映里不生效，"
                        "优先查这里（也可能只是剪映序列化时丢了空桶）"
                        % (s["rel"], _brief(only_ours)))
        # 所有命中快照都与我方写入**逐字节相同** ⇒ 这份草稿里没有出现「剪映侧的不同结构」。
        # 此时如实登记为 notes（不影响退出码）：本草稿的自动 diff 拿不到额外信息。
        # 实测对照：探针草稿命中此分支；花园里的小猫则在 `.backup/<时间线ID>/` 里有一份
        # 结构不同的明文快照 → 走上面的 findings 分支。
        if identical:
            rec["notes"].append(
                "命中快照均与我方写入逐字节相同 → 这份草稿里还没有「剪映侧的不同结构」，"
                "自动 diff 拿不到额外信息（不是异常）。")
        found.append(rec)
    return found


def do_scan(root, update_state, warnings):
    findings, report = [], {}

    # ---- ① 版本守卫 ----
    prof, ev = DF.detect_jianying_profile(root)
    warnings.extend(ev.get("warnings") or [])
    cur = ev.get("new_version")
    state = _read_json(STATE_PATH) or {}
    prev = state.get("jianying_template_new_version")
    report["profile"] = {"key": prof["key"], "label": prof["label"],
                         "detected_new_version": cur, "source": ev.get("source"),
                         "samples": ev.get("samples"), "sample_path": ev.get("sample_path")}
    report["version_guard"] = {"previous": prev, "current": cur}
    if cur and prev and cur != prev:
        findings.append("⚠️ 剪映模板代变化：%s → %s。结构可能已变，请跑 --make 生成探针草稿做一次目视自检。"
                        % (prev, cur))
    if update_state and cur:
        history = state.get("history") or []
        if not history or history[-1].get("new_version") != cur:
            history.append({"new_version": cur, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
        state.update({"jianying_template_new_version": cur,
                      "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                      "history": history[-20:]})
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        report["version_guard"]["state_updated"] = True

    # ---- ② 桶名词表比对（剪映的模板词表 vs 我们的档案） ----
    # ⚠️ 必须**只看当前代**的样本：不同代模板的桶表本来就不同（69 代有 masks、75 代删了），
    #    混在一起取并集会误报「剪映新增了 masks」。
    samples = DF.scan_jianying_templates(root)
    cur_samples = [s for s in samples if not cur or s.get("new_version") == cur] or samples
    jy_vocab = set()
    for s in cur_samples:
        jy_vocab |= set(s["buckets"])
    other_gen = {}
    for s in samples:
        nv = s.get("new_version")
        if nv and nv != cur:
            other_gen.setdefault(nv, set()).update(s["buckets"])
    ours_vocab = set(prof["bucket_vocab"])
    added = sorted(jy_vocab - ours_vocab)
    removed = sorted(ours_vocab - jy_vocab)
    report["vocab_check"] = {"jianying_buckets": len(jy_vocab), "profile_buckets": len(ours_vocab),
                            "jianying_added": added, "jianying_removed": removed,
                            "samples": len(cur_samples),
                            "other_generations": {k: len(v) for k, v in other_gen.items()}}
    # ⚠️ 采集不到任何剪映模板样本时（例如草稿根是空目录 / 临时目录 / 剪映还没生成过草稿），
    #    jy_vocab 是空集，逐项相减会得出「档案里 55 个桶全被删、且含我们在用的 ⇒ 高危」的
    #    **假告警**。没有样本 ≠ 桶被删，此时只能说明「这次核对没有依据」，跳过并登记。
    if not jy_vocab:
        report["vocab_check"]["skipped"] = "未采集到剪映模板样本（无 template.tmp）"
        findings.append("桶名核对**已跳过**：在 %s 下没找到任何剪映 template.tmp 样本，"
                        "无法判断桶名表是否变化（这不代表桶被删）。" % root)
    elif added:
        findings.append("剪映模板里出现了档案未收录的素材桶 %s → 可能是新增能力，可评估写入" % added)
    if jy_vocab and removed:
        used = {v for v in ACTION_PLACEMENT_BUCKETS if v in removed}
        findings.append("档案里的桶 %s 在剪映模板中已不存在%s"
                        % (removed, "（其中 %s 是我们正在用的，属高危）" % sorted(used) if used else ""))

    # ---- ③ 我们生成的草稿：打开状态 + 明文快照 diff ----
    drafts = _scan_our_drafts(root)
    report["our_drafts"] = drafts
    for r in drafts:
        for fd in r["findings"]:
            findings.append("[%s] %s" % (r["draft"], fd))

    report["findings"] = findings
    report["exit_code"] = EXIT_FINDINGS if findings else EXIT_OK
    report["status"] = "findings" if findings else "clean"
    report["notes"] = [
        "剪映的**主文件**（draft_content.json / draft_meta_info.json / .save.bak / .close.bak）"
        "恒加密 ⇒ 从主文件读它的结构做不到。",
        "但**明文窗口是存在的**，共三类：① Timelines/*/template.tmp（剪映模板骨架：版本代 + "
        "该代桶名全表，最稳的主信号）；② Timelines/ 目录是否存在（＝剪映已纳管）；"
        "③ .backup/<时间线ID>/*.load.bak（**剪映侧的明文草稿快照**，本脚本靠它与我们的写入 diff）。",
        "「用户有没有在剪映里打开过」**判不出来**（剪映会自动纳管草稿根里的新草稿，"
        "sidecar/加密/real_edit_keys 都不是判据）⇒ 只做 notes 提示，不告警。",
        "定位到差异后，改动只落在 scripts/draft_format.py 的表里。详见 references/draft-maintenance.md。",
    ]

    log("")
    log("=== 维护扫描 ===")
    log("  结构档案：%s（%s）｜剪映模板代：%s（样本 %s）"
        % (prof["key"], prof["label"], cur, ev.get("samples")))
    log("  版本守卫：上次 %s → 本次 %s%s"
        % (prev or "未记录", cur or "未探测到", "  ✅ 已更新记录" if update_state else ""))
    if report["vocab_check"].get("skipped"):
        log("  桶名核对：**跳过**（%s）" % report["vocab_check"]["skipped"])
    else:
        log("  桶名核对：剪映 %d 个 vs 档案 %d 个 ｜ 新增 %s ｜ 消失 %s"
            % (len(jy_vocab), len(ours_vocab), _brief(added), _brief(removed)))
    log("  我们写过的草稿：%d 份" % len(drafts))
    for r in drafts:
        log("    · %s ｜剪映已纳管 %s ｜sidecar %d 项 ｜主文件明文 %s ｜明文快照 %d 份"
            % (r["draft"],
               "是" if r.get("managed_by_jianying") else "否",
               len(r.get("managed_files") or []),
               "是" if r["content_is_plain"] else "否（已加密，属常态）",
               len(r["snapshots"])))
        for nt in r.get("notes") or []:
            log("        ℹ️ %s" % nt)
        for fd in r["findings"]:
            log("        ⚠️ %s" % fd)
    log("")
    if findings:
        log("  共 %d 条需要关注：" % len(findings))
        for i, fd in enumerate(findings, 1):
            log("   %2d) %s" % (i, fd))
        log("")
        log("  下一步：① 目视确认探针草稿效果 → ② 改 scripts/draft_format.py 的表 → ③ 重跑 --make 复验。")
    else:
        log("  未发现异常：结构档案与本机剪映一致，生成过的草稿也没有异常信号。")
    return report


# 我们实际会用到的桶（用于「桶被删除」时判断是否高危）
ACTION_PLACEMENT_BUCKETS = sorted({
    v.get("material_bucket") for v in DF.ACTION_PLACEMENT.values() if v.get("material_bucket")
})


# =========================================================================
# CLI
# =========================================================================

def main(argv=None):
    ap = JsonArgumentParser(description="剪映草稿格式维护探针")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--make", action="store_true", help="生成全动作探针草稿（一段一个动作）")
    # 注意：--name 属选项式参数，必须挂在 ap 上；挂进互斥组会与 --make 互斥而报错
    ap.add_argument("--name", default=None,
                    help="探针草稿名（默认 %s）。同名草稿若正被剪映打开，目录会被占用而无法重建 —— "
                         "换一个名字即可。" % PROBE_NAME)
    g.add_argument("--scan", action="store_true", help="维护扫描：版本代/桶名表/纳管状态/明文快照")
    ap.add_argument("--draft-root", default=None, help="草稿根目录（缺省自动探测剪映草稿目录）")
    ap.add_argument("--json", action="store_true", help="只输出一行 JSON")
    ap.add_argument("--update-state", action="store_true",
                    help="--scan 时把本次探测到的剪映模板代记录到 .draft_state.json（版本守卫的基线）")
    opt = ap.parse_args(argv)

    # 参数解析成功后才加载重型依赖：缺 pyJianYingDraft 时 --help / 参数错误仍正常返回
    require("pyJianYingDraft")
    WD._load_pyjY()  # 必须先绑定：下面调用的 WD.* 内部函数都按全局名引用 pyJY 符号

    if not (opt.make or opt.scan):
        opt.scan = True     # 默认做扫描（最常用）

    warnings = []
    root, src = WD._resolve_draft_root(opt.draft_root, warnings)
    if not root:
        print(json.dumps({"status": "error", "error": "找不到草稿目录：%s" % src,
                          "exit_code": EXIT_USAGE}, ensure_ascii=False))
        return EXIT_USAGE

    if opt.make:
        _draft_dir, result = do_make(root, warnings, opt.name)
        print(json.dumps(result, ensure_ascii=False))
        return EXIT_OK

    report = do_scan(root, opt.update_state, warnings)
    if opt.json:
        slim = dict(report)
        slim["our_drafts"] = [{k: v for k, v in r.items()} for r in report["our_drafts"]]
        print(json.dumps(slim, ensure_ascii=False))
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
