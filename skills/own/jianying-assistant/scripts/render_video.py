# -*- coding: utf-8 -*-
"""本地渲染出片 —— 读 `edit_plan.json`，用 FFmpeg 合成可直接发布的 MP4。

用途（全自动剪辑链路 Stage ③④）：
    edit_plan.json（AI 剪辑决策） + 素材
        → 本脚本 → 成片 MP4（H.264 + AAC + faststart）

为什么不用剪映导出：
    · 剪映专业版无官方 API，GUI 控件在 7+ 已隐藏（本机 11.5.0.14471 实测）
    · 《剪映专业版用户协议》3.1.1/3.1.3 禁止插件外挂接入与反向工程
    · 本机 ffmpeg 已实测具备 libass / libfreetype / libx264 / aac / libmp3lame
      与 subtitles/ass/concat/amix/overlay/xfade/zoompan/scale 全部滤镜

流程（分步执行，每步一个 ffmpeg 调用，便于定位失败与单独重试）：
    ① 逐段规整  统一像素/帧率(CFR)/音轨(48k 立体声，无音轨补静音)  → work/norm_*.mp4
    ② 拼接      无转场→concat 一次成型；有转场→链式 xfade+acrossfade
    ③ 字幕      生成 ASS 后烧录（标题/字幕，样式按画布比例）
    ④ 混音      原声 + TTS(adelay 对齐) + BGM(音量/淡入出) → amix
    ⑤ 输出      H.264 + AAC + +faststart

用法：
    python scripts/render_video.py --edit-plan <edit_plan.json> --output <成片.mp4> \
        [--media-index media_index.json] [--work-dir <目录>] [--keep-work] [--dry-run]

契约：
    · 成功：stdout 打印 {"status":"ok", "output": <路径>, ...}，退出码 0
    · 失败：stdout 打印 {"status":"error", "error": <说明>}，退出码 2/3/4/5
      （2=参数/契约错误，3=缺 ffmpeg，4=素材缺失，5=渲染失败）
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _deps import JsonArgumentParser, env_int  # noqa: E402
from _deps import ffmpeg_missing_help, imageio_ffmpeg_exe, is_ffprobe  # noqa: E402
import style_tables as _ST  # noqa: E402

EXIT_OK = 0
EXIT_PLAN = 2
EXIT_NO_FFMPEG = 3
EXIT_NO_MEDIA = 4
EXIT_RENDER = 5

# ========== 画布像素表（兜底用；优先读 edit_plan.meta.width/height） ==========
# 2026-10-02：本文件原先自带**第三份**拷贝，现统一从共享层 `style_tables` 取。
# 同一张表曾在多个脚本里各写一份，代价是
# 「改一处漏两处」（历史上已踩过分辨率双表不同步），共享层才是唯一真身。
RESOLUTION_MAP = _ST.RESOLUTION_MAP
DEFAULT_RESOLUTION = _ST.DEFAULT_RESOLUTION
DEFAULT_ASPECT_RATIO = "9:16"
DEFAULT_FPS = 30
DEFAULT_CRF = 18
DEFAULT_PRESET = "medium"

# 字幕/标题字体（ASS 用系统字体名）。Windows 默认有「微软雅黑」；缺失时 libass 会回退。
DEFAULT_FONT = os.environ.get("RENDER_FONT", "Microsoft YaHei")
# 字号与位置（2026-10-02 改）：不再用「画布短边 × 系数」，改为
#     字号 = 画布高 × (TARGET_GLYPH_RATIO[轨] / GLYPH_HEIGHT_RATIO) × size 档位倍数（S/M/L）
#     位置 = position 档位（top/center/bottom）→ `\an5\pos()` 内联标签（落点按画面比例取）
# 两者都按**画布高**站位，与草稿路（剪映 transform_y）共用同一套位置档位，
# 避免两路观感分叉。
# 旧值的实测问题：短边口径下 9:16 720×1280 的字幕底边只距画面底 5.6%，落进
# 抖音/视频号底部 UI 的遮挡区（约 20%）；且竖屏字高只占画面 3.1%，明显小于行业
# 推荐的字幕字高 6~9%。故整体废弃。
# 渲染默认视频编码参数
SAFE_FPS = env_int("RENDER_FPS", DEFAULT_FPS)
AUDIO_SR = 48000

# xfade 支持的转场名（其余一律回退 fade，避免 ffmpeg 直接报错）
XFADE_TYPES = {
    "fade", "fadeblack", "fadewhite", "dissolve", "distance", "wipeleft", "wiperight",
    "wipeup", "wipedown", "slideleft", "slideright", "slideup", "slidedown",
    "circlecrop", "rectcrop", "circleopen", "circleclose", "vertopen", "vertclose",
    "horzopen", "horzclose", "radial", "pixelize", "diagtl", "diagtr", "diagbl", "diagbr",
    "hlslice", "hrslice", "vuslice", "vdslice", "squeezev", "squeezeh", "zoomin",
}
TRANSITION_ALIASES = {
    "none": None, "cut": None, "": None,
    "淡入淡出": "fade", "叠化": "dissolve", "溶解": "dissolve",
    "左滑": "slideleft", "右滑": "slideright", "上滑": "slideup", "下滑": "slidedown",
    "左擦": "wipeleft", "右擦": "wiperight", "圆形": "circleopen", "径向": "radial",
    "像素化": "pixelize", "变焦": "zoomin", "黑场": "fadeblack", "白场": "fadewhite",
}


def _die(code, message):
    print(json.dumps({"status": "error", "error": message}, ensure_ascii=False))
    raise SystemExit(code)


def _stderr(msg):
    sys.stderr.write(msg + "\n")
    sys.stderr.flush()


# ==================== 基础设施 ====================

def _pick_probe(tool_dir, ffmpeg):
    """找同套的 ffprobe；找不到就返回 ffmpeg 自身。

    返回 ffmpeg 是**刻意**的兜底：`probe_duration()` 按文件名判断，
    拿到 ffmpeg 就改用 `-i` 的 stderr 解析（精度 0.01s）。这样调用方无需关心
    系统里到底有没有 ffprobe —— 与 `ingest_media.find_ffprobe()` 同一套约定。
    """
    p = shutil.which("ffprobe") or shutil.which("ffprobe.exe")
    if p:
        return p
    cand = os.path.join(tool_dir, "ffprobe.exe" if sys.platform == "win32" else "ffprobe")
    return cand if os.path.isfile(cand) else ffmpeg


def find_ffmpeg():
    """跨平台定位 ffmpeg：PATH → 常见安装目录 → pip 装的 imageio-ffmpeg。

    返回 (ffmpeg, ffprobe_or_ffmpeg, dir)。第二项没有 ffprobe 时会是 ffmpeg 自身，
    详见 `_pick_probe`。

    为什么多最后一级（2026-10-02）：本链路要求「装完技能即可用、不劳用户配环境」，
    而 ffmpeg 是外部程序。实测 PyPI 的 `imageio-ffmpeg` 自带全平台预编译 ffmpeg，
    构建含 libass（ASS 字幕烧录必需）+ libx264 + aac，故缺 ffmpeg 时可由 agent
    直接 pip 补装，脚本这一层只需把它的路径接进探测链。
    """
    ff = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if ff:
        d = os.path.dirname(os.path.abspath(ff))
        return ff, _pick_probe(d, ff), d

    roots = []
    if sys.platform != "win32":
        roots += ["/usr/local/bin", "/opt/homebrew/bin", "/usr/bin"]

    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    for root in roots:
        exe = os.path.join(root, exe_name)
        if os.path.isfile(exe):
            return exe, _pick_probe(root, exe), root

    # 最后一级：pip 装的 imageio-ffmpeg（自带 ffmpeg，通常不含 ffprobe）
    exe = imageio_ffmpeg_exe()
    if exe:
        d = os.path.dirname(os.path.abspath(exe))
        return exe, _pick_probe(d, exe), d
    return None, None, None


class Runner:
    """ffmpeg 调用封装：统一日志、dry-run、失败时抛出带命令的错误"""

    def __init__(self, ffmpeg, dry_run=False):
        self.ffmpeg = ffmpeg
        self.dry_run = dry_run
        self.calls = []

    def run(self, args, desc, timeout=1800):
        cmd = [self.ffmpeg, "-hide_banner", "-nostdin", "-y"] + args
        self.calls.append({"desc": desc, "cmd": [c if len(str(c)) < 400 else "<长参数>" for c in cmd]})
        _stderr("[FFMPEG] %s" % desc)
        if self.dry_run:
            _stderr("         (dry-run) %s" % " ".join(cmd[:14]) + (" ..." if len(cmd) > 14 else ""))
            return True
        t0 = time.time()
        try:
            p = subprocess.run(
                cmd, capture_output=True, timeout=timeout,
                creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("%s 超时（%ss）" % (desc, timeout))
        except FileNotFoundError:
            raise RuntimeError("ffmpeg 可执行文件不存在：%s" % self.ffmpeg)
        err = (p.stderr or b"").decode("utf-8", "replace")
        if p.returncode != 0:
            tail = "\n".join(err.strip().splitlines()[-12:])
            raise RuntimeError("%s 失败（退出码 %s）：\n%s" % (desc, p.returncode, tail))
        _stderr("         ✓ %.1fs" % (time.time() - t0))
        return True


def probe_duration(prober, path):
    """实测媒体时长（秒）；失败返回 None（用于拼接时精确计算 offset）。

    `prober` 通常是 ffprobe；系统没有 ffprobe 时会是 ffmpeg（见 `find_ffmpeg`），
    此时改解析 `ffmpeg -i` 的 `Duration:` 行 —— 精度 0.01s，对本脚本「拼接后偏差
    超过 0.5s 才告警」的用途完全够用。
    """
    if not prober or not os.path.isfile(prober):
        return None
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

    if is_ffprobe(prober):
        try:
            p = subprocess.run(
                [prober, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", "--", path],
                capture_output=True, timeout=60, creationflags=flags,
            )
            return round(float((p.stdout or b"").decode("utf-8", "replace").strip()), 4)
        except (ValueError, OSError, subprocess.TimeoutExpired):
            return None

    # ffmpeg 兜底：不给输出文件，读 stderr 的 Duration 行（不做解码）
    try:
        p = subprocess.run([prober, "-hide_banner", "-i", path],
                           capture_output=True, timeout=60, creationflags=flags)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)",
                      (p.stderr or b"").decode("utf-8", "replace"))
        if not m:
            return None
        hh, mm, ss = m.groups()
        return round(int(hh) * 3600 + int(mm) * 60 + float(ss), 4)
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return None


# ==================== 输入解析 ====================

def load_edit_plan(path):
    """读并做最小结构校验；只拦「必崩」和「静默产出坏片」两类问题"""
    if not os.path.isfile(path):
        _die(EXIT_PLAN, "edit_plan 不存在：%s" % path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            plan = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        _die(EXIT_PLAN, "edit_plan 读取失败：%s" % e)
    if not isinstance(plan, dict):
        _die(EXIT_PLAN, "edit_plan 顶层必须是对象")
    timeline = plan.get("timeline")
    if not isinstance(timeline, list) or not timeline:
        _die(EXIT_PLAN, "edit_plan.timeline 必须是非空数组（至少要有一个镜头）")
    for i, seg in enumerate(timeline):
        if not isinstance(seg, dict):
            _die(EXIT_PLAN, "timeline[%d] 必须是对象" % i)
        dur = seg.get("duration")
        if not isinstance(dur, (int, float)) or dur <= 0:
            _die(EXIT_PLAN, "timeline[%d].duration 必须是正数（秒），当前为 %r" % (i, dur))
        if not (seg.get("path") or seg.get("source_id")):
            _die(EXIT_PLAN, "timeline[%d] 必须给 path 或 source_id" % i)
    return plan


def resolve_canvas(plan):
    """定画布：显式 width/height > (resolution + aspect_ratio) 查表 > 默认 720p/9:16"""
    meta = plan.get("meta") or {}
    w, h = meta.get("width"), meta.get("height")
    if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
        return w, h, "meta 显式指定"
    res = str(meta.get("resolution") or DEFAULT_RESOLUTION).lower()
    ratio = str(meta.get("aspect_ratio") or DEFAULT_ASPECT_RATIO)
    if res not in RESOLUTION_MAP:
        _stderr("[WARN] 未知 resolution=%r，回退 %s" % (res, DEFAULT_RESOLUTION))
        res = DEFAULT_RESOLUTION
    if ratio not in RESOLUTION_MAP[res]:
        _stderr("[WARN] 未知 aspect_ratio=%r，回退 %s" % (ratio, DEFAULT_ASPECT_RATIO))
        ratio = DEFAULT_ASPECT_RATIO
    w, h = RESOLUTION_MAP[res][ratio]
    return w, h, "%s/%s" % (res, ratio)


def build_source_lookup(media_index_path):
    """从 media_index.json 建 id → 绝对路径 索引"""
    if not media_index_path:
        return {}
    if not os.path.isfile(media_index_path):
        _stderr("[WARN] media_index 不存在，忽略：%s" % media_index_path)
        return {}
    try:
        with open(media_index_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        _stderr("[WARN] media_index 读取失败，忽略：%s" % e)
        return {}
    return {it["id"]: it.get("path") for it in (data.get("items") or []) if it.get("id")}


def resolve_segments(plan, lookup):
    """把 timeline 解析成「绝对路径 + 类型 + 选段 + 时长」的清单"""
    segs = []
    for i, seg in enumerate(plan["timeline"]):
        path = seg.get("path")
        if not path and seg.get("source_id"):
            path = lookup.get(seg["source_id"])
            if not path:
                _die(EXIT_NO_MEDIA, "timeline[%d].source_id=%r 在 media_index 中找不到对应素材"
                     % (i, seg["source_id"]))
        path = os.path.abspath(os.path.expanduser(path))
        if not os.path.isfile(path):
            _die(EXIT_NO_MEDIA, "timeline[%d] 素材文件不存在：%s" % (i, path))
        kind = seg.get("type") or _guess_type(path)
        if kind not in ("video", "image"):
            _die(EXIT_PLAN, "timeline[%d] 只支持 video/image，当前 type=%r" % (i, kind))
        segs.append({
            "index": i,
            "kind": kind,
            "path": path,
            "src_in": float(seg.get("src_in") or 0.0),
            "duration": float(seg["duration"]),
            "motion": seg.get("motion"),
            "color": seg.get("color"),
            "volume": seg.get("volume"),
        })
    return segs


def _guess_type(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in {".mp4", ".mov", ".m4v", ".avi", ".flv", ".mkv", ".rmvb", ".webm", ".mpg", ".mpeg", ".ts", ".wmv", ".3gp"}:
        return "video"
    return "image"


def normalize_transition(raw):
    """把转场名归一化成 xfade 合法值；None/空/none/cut → None（硬切）"""
    if raw is None:
        return None
    key = str(raw).strip().lower()
    if key in TRANSITION_ALIASES:
        return TRANSITION_ALIASES[key]
    if key in XFADE_TYPES:
        return key
    _stderr("[WARN] 未知转场 %r，回退 fade" % raw)
    return "fade"


def build_transitions(plan, seg_count):
    """取出每个切点的转场：transitions[].after_index 表示「第 N 段之后」的转场"""
    raw = plan.get("transitions") or []
    out = [None] * max(0, seg_count - 1)
    for item in raw:
        if not isinstance(item, dict):
            continue
        idx = item.get("after_index")
        if not isinstance(idx, int) or idx < 0 or idx >= seg_count - 1:
            _stderr("[WARN] transitions.after_index=%r 越界，已忽略" % idx)
            continue
        t = normalize_transition(item.get("type"))
        if t:
            out[idx] = {"type": t, "duration": max(0.05, float(item.get("duration") or 0.5))}
    return out


# ==================== ① 逐段规整 ====================

def _fit_filter(w, h, fps, motion=None):
    """等比缩放 + 黑边补齐到目标画布；motion 支持 zoom_in / zoom_out（Ken Burns）"""
    base = ("scale=%d:%d:force_original_aspect_ratio=decrease,"
            "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1" % (w, h, w, h))
    if motion in ("zoom_in", "zoom_out"):
        # 先放大到 2×（给 zoom 留余量），再交给 zoompan 输出目标尺寸
        zdir = "min(1.0+0.0012*on,1.25)" if motion == "zoom_in" else "max(1.25-0.0012*on,1.0)"
        return ("scale=%d:%d:force_original_aspect_ratio=decrease,"
                "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
                "scale=%d:%d," % (w * 2, h * 2, w * 2, h * 2, w * 2, h * 2) +
                "zoompan=z='%s':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=%dx%d:fps=%d"
                % (zdir, w, h, fps))
    return base + ",fps=%d,format=yuv420p" % fps


def normalize_segment(runner, seg, w, h, fps, work_dir, crf, preset):
    """把单个镜头规整成统一规格的 mp4（视频→裁剪选段；图片→定格）

    ⚠️ ffmpeg 参数顺序铁律：所有 `-i` 输入必须集中在最前面，其后才是输出选项。
       历史 bug：把 `-f lavfi -i anullsrc` 追加在 `-vf`/`-c:v` 之后，ffmpeg 会把它
       当作输入解析、并把前面那些输出选项视为该输入的选项 →
       "Option vf cannot be applied to input url" / EINVAL。
    """
    out = os.path.join(work_dir, "norm_%02d.mp4" % seg["index"])
    dur = seg["duration"]
    vf = _fit_filter(w, h, fps, seg.get("motion"))
    silent = "anullsrc=channel_layout=stereo:sample_rate=%d" % AUDIO_SR

    inputs, padded = [], False
    if seg["kind"] == "image":
        inputs += ["-loop", "1", "-i", seg["path"], "-f", "lavfi", "-i", silent]
        padded = True
    else:
        if seg["src_in"] > 0:
            inputs += ["-ss", "%.3f" % seg["src_in"]]
        inputs += ["-i", seg["path"]]
        # 主动探测有无音轨：无音轨时补静音，避免拼接阶段音轨数不一致
        if not _has_audio(runner.ffmpeg, seg["path"]):
            inputs += ["-f", "lavfi", "-i", silent]
            padded = True

    args = inputs + [
        "-map", "0:v:0", "-map", ("1:a:0" if padded else "0:a:0"),
        "-vf", vf,
        "-t", "%.3f" % dur,
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-r", str(fps), "-g", str(fps * 2),
        "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SR), "-ac", "2",
        "-movflags", "+faststart", out,
    ]
    runner.run(args, "规整镜头 %d（%s，%.2fs）" % (seg["index"], os.path.basename(seg["path"]), dur))
    return out


def _has_audio(ffmpeg, path):
    """探测素材是否含音轨（失败时保守返回 False，即补静音）"""
    try:
        p = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", path],
            capture_output=True, timeout=60,
            creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
        )
        text = (p.stderr or b"").decode("utf-8", "replace")
        return "Audio:" in text
    except (OSError, subprocess.TimeoutExpired):
        return False


# ==================== ② 拼接 ====================

def concat_segments(runner, norms, work_dir, crf, preset):
    """无转场：concat filter 一次成型"""
    out = os.path.join(work_dir, "merged.mp4")
    n = len(norms)
    inputs = []
    for p in norms:
        inputs += ["-i", p]
    graph = "".join("[%d:v][%d:a]" % (i, i) for i in range(n)) + "concat=n=%d:v=1:a=1[v][a]" % n
    args = inputs + [
        "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SR), "-ac", "2",
        "-movflags", "+faststart", out,
    ]
    runner.run(args, "拼接 %d 段（硬切，concat）" % n)
    return out


def xfade_segments(runner, norms, transitions, work_dir, crf, preset, ffprobe):
    """有转场：链式 xfade + acrossfade，逐段合并（每步实测时长，避免误差累积）"""
    cur = norms[0]
    cur_dur = probe_duration(ffprobe, cur) or 0.0
    for i in range(1, len(norms)):
        trans = transitions[i - 1] if (i - 1) < len(transitions) else None
        out = os.path.join(work_dir, "merged_step_%02d.mp4" % i)
        if not trans:
            graph = "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]"
            args = ["-i", cur, "-i", norms[i], "-filter_complex", graph, "-map", "[v]", "-map", "[a]"]
        else:
            td = trans["duration"]
            # 转场时长不能超过任一段时长的一半，否则 xfade 会报错
            max_td = min(cur_dur, probe_duration(ffprobe, norms[i]) or td) / 2.0
            if td > max_td:
                td = max(0.05, round(max_td, 3))
                _stderr("[WARN] 第 %d 个转场时长过大，已收缩到 %.3fs" % (i, td))
            offset = max(0.0, cur_dur - td)
            graph = ("[0:v][1:v]xfade=transition=%s:duration=%.3f:offset=%.3f[v];"
                     "[0:a][1:a]acrossfade=d=%.3f[a]" % (trans["type"], td, offset, td))
            args = ["-i", cur, "-i", norms[i], "-filter_complex", graph, "-map", "[v]", "-map", "[a]"]
        args += [
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SR), "-ac", "2",
            "-movflags", "+faststart", out,
        ]
        label = "转场 %s %.2fs" % (trans["type"], trans["duration"]) if trans else "硬切"
        runner.run(args, "拼接第 %d 段（%s）" % (i, label))
        cur = out
        cur_dur = probe_duration(ffprobe, out) or 0.0
        if cur_dur <= 0:
            _die(EXIT_RENDER, "拼接第 %d 段后无法读取时长，产物可能损坏：%s" % (i, out))
    return cur


# ==================== ③ 字幕 ====================

def _ass_time(sec):
    """秒 → ASS 时间戳 H:MM:SS.cc"""
    if sec < 0:
        sec = 0
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return "%d:%02d:%05.2f" % (h, m, s)


def _ass_color(hex_color, alpha="00"):
    """#RRGGBB → ASS &HAABBGGRR"""
    c = (hex_color or "#FFFFFF").strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        c = "FFFFFF"
    rr, gg, bb = c[0:2], c[2:4], c[4:6]
    return "&H%s%s%s%s" % (alpha, bb.upper(), gg.upper(), rr.upper())


def plan_ratio(plan):
    """取 plan 里的画面比例；缺省/认不出 → DEFAULT_ASPECT_RATIO。

    与 `resolve_canvas` 同一口径（那边认不出会 WARN 并回退，这里静默回退）——
    位置档位要按比例取落点，所以这条路必须拿到比例。
    """
    meta = plan.get("meta") or {}
    ratio = str(meta.get("aspect_ratio") or DEFAULT_ASPECT_RATIO)
    return ratio if ratio in RESOLUTION_MAP[DEFAULT_RESOLUTION] else DEFAULT_ASPECT_RATIO


def build_ass(plan, w, h, ratio=None):
    """生成 ASS 字幕/标题文件；无字幕无标题时返回 None

    `ratio` 只影响**位置**（同一档位在不同比例下落点不同，见 style_tables），
    省略时从 plan meta 取。
    """
    subtitles = plan.get("subtitles") or []
    titles = plan.get("titles") or []
    if not subtitles and not titles:
        return None
    ratio = ratio or plan_ratio(plan)

    # 字号按**画布高**；位置逐条由 position 档位给（见下方 \pos 内联标签）
    outline = max(2, int(round(h * 0.004)))
    sub_size = _ST.ass_font_px("subtitle", h)
    title_size = _ST.ass_font_px("title", h)

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: %d" % w,
        "PlayResY: %d" % h,
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        ("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
         "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
         "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"),
        # Alignment=5（文字块中心对齐）+ MarginV=0：Style 只负责字体/颜色/描边等
        # 公共外观，真正的字号与位置由每条 Dialogue 的 {\an5\pos(x,y)\fsN} 覆盖 ——
        # 这样「标题在上、字幕在下、个别镜头避让主体」才能在同一条轨里表达。
        "Style: Subtitle,%s,%d,%s,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,%d,1,5,0,0,0,1"
        % (DEFAULT_FONT, sub_size, _ass_color(plan.get("_sub_color") or "#FFFFFF"), outline),
        "Style: Title,%s,%d,%s,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,%d,1,5,0,0,0,1"
        % (DEFAULT_FONT, title_size, _ass_color(plan.get("_title_color") or "#FFFFFF"), outline),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def _esc(text):
        # ASS 里换行要写成 \N；同时挡住花括号（会被当覆写标签解析）
        return str(text).replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", "\\N")

    def _emit(style_name, item, track, base_size):
        """写一条 Dialogue；位置与字号都靠内联标签逐条覆盖（缺省档位由上游给）。"""
        start, end = item.get("start"), item.get("end")
        if start is None or end is None or end <= start:
            return
        size = int(round(base_size * _ST.size_scale(item.get("size"))))
        tag = _ST.ass_position_tag(item.get("position"), track, w, h, ratio)
        lines.append("Dialogue: 0,%s,%s,%s,,0,0,0,,{%s\\fs%d}%s"
                     % (_ass_time(start), _ass_time(end), style_name, tag, size,
                        _esc(item.get("text") or "")))

    for item in titles:
        _emit("Title", item, "title", title_size)
    for item in subtitles:
        _emit("Subtitle", item, "subtitle", sub_size)
    return "\n".join(lines) + "\n"


def burn_subtitles(runner, video, plan, w, h, work_dir, crf, preset, ass_file=None):
    """把 ASS 烧进画面；无字幕则原样返回。

    `ass_file` 由调用方（douyin_media.subtitles）生成，用于更复杂的字幕排版；
    未提供时仍走原来的内置 build_ass，保持旧调用方行为不变。
    """
    if ass_file:
        ass_path = ass_file
    else:
        ass_text = build_ass(plan, w, h)
        if not ass_text:
            return video, 0
        ass_path = os.path.join(work_dir, "subs.ass")
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(ass_text)
    out = os.path.join(work_dir, "captioned.mp4")
    # ASS 滤镜的路径必须转义：Windows 盘符冒号要写成「双反斜杠 + 冒号」。
    # 单反斜杠会被 filtergraph 解析器吃掉，ass 滤镜把盘符后的路径当成
    # original_size 参数，于是「渲染成功但一个字幕都没烧上」。
    esc = ass_path.replace("\\", "/").replace(":", "\\\\:")
    args = ["-i", video, "-vf", "ass=%s" % esc,
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart", out]
    count = len(plan.get("subtitles") or []) + len(plan.get("titles") or [])
    runner.run(args, "烧录字幕（%d 条）" % count)
    return out, count


# ==================== ④ 混音 ====================

def mix_audio(runner, video, plan, work_dir, total_duration, ffprobe):
    """在成片音轨上叠加 TTS 与 BGM；无叠加需求则原样返回"""
    audio = plan.get("audio") or {}
    bgm = audio.get("bgm") or {}
    tts = plan.get("tts") or {}
    tts_segments = [s for s in (tts.get("segments") or []) if s.get("audio_path") or s.get("audio_url")]
    has_bgm = bool(bgm.get("path")) and os.path.isfile(str(bgm.get("path")))
    if bgm.get("path") and not has_bgm:
        _stderr("[WARN] BGM 文件不存在，已跳过：%s" % bgm.get("path"))
    if not tts_segments and not has_bgm:
        return video, 0

    inputs = ["-i", video]
    chains, labels = [], []
    if audio.get("keep_original", True):
        base_vol = float(audio.get("original_volume", 1.0))
        chains.append("[0:a]volume=%.3f[base]" % base_vol)
        labels.append("[base]")
    else:
        chains.append("[0:a]volume=0.0[base]")
        labels.append("[base]")

    idx = 1
    if has_bgm:
        inputs += ["-stream_loop", "-1", "-i", bgm["path"]]
        vol = float(bgm.get("volume", 0.3))
        fi = float(bgm.get("fade_in") or 0)
        fo = float(bgm.get("fade_out") or 0)
        chain = "[%d:a]volume=%.3f" % (idx, vol)
        if fi > 0:
            chain += ",afade=t=in:st=0:d=%.3f" % fi
        if fo > 0:
            chain += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, total_duration - fo), fo)
        chain += "[bgm]"
        chains.append(chain)
        labels.append("[bgm]")
        idx += 1

    for k, seg in enumerate(tts_segments):
        src = seg.get("audio_path") or seg.get("audio_url")
        if not os.path.isfile(str(src)):
            _stderr("[WARN] TTS 音频不存在，已跳过第 %d 段：%s" % (k + 1, src))
            continue
        inputs += ["-i", src]
        delay_ms = int(round(float(seg.get("start") or 0) * 1000))
        vol = float(tts.get("volume", 1.0))
        chains.append("[%d:a]volume=%.3f,adelay=%d|%d,aresample=%d[tts%d]"
                      % (idx, vol, delay_ms, delay_ms, AUDIO_SR, k))
        labels.append("[tts%d]" % k)
        idx += 1

    if len(labels) == 1:
        return video, 0  # 只有原声，无需混音

    graph = ";".join(chains) + ";" + "".join(labels) + (
        "amix=inputs=%d:duration=first:normalize=0[aout]" % len(labels))
    out = os.path.join(work_dir, "final.mp4")
    args = inputs + [
        "-filter_complex", graph, "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SR), "-ac", "2",
        "-t", "%.3f" % total_duration, "-movflags", "+faststart", out,
    ]
    # 日志按实际叠加层描述（历史上这里写死 "原声 + BGM"，无 BGM 时会误导排查）
    parts = ["原声" if audio.get("keep_original", True) else "静音"]
    if has_bgm:
        parts.append("BGM")
    if tts_segments:
        parts.append("TTS %d 段" % len(tts_segments))
    runner.run(args, "混音（%s）" % " + ".join(parts))
    return out, len(labels) - 1


# ==================== 主流程 ====================

def main():
    parser = JsonArgumentParser(description="本地渲染出片：edit_plan.json → 成片 MP4")
    parser.add_argument("--edit-plan", required=True, help="edit_plan.json 路径")
    parser.add_argument("--output", required=True, help="成片 MP4 输出路径")
    parser.add_argument("--media-index", default="", help="media_index.json（用于 source_id → 素材路径）")
    parser.add_argument("--work-dir", default="", help="中间产物目录（默认 <输出目录>/_render_work）")
    parser.add_argument("--keep-work", action="store_true", help="保留中间产物（默认保留，便于排查）")
    parser.add_argument("--crf", type=int, default=DEFAULT_CRF, help="视频质量（默认 18，越小越好）")
    parser.add_argument("--preset", default=DEFAULT_PRESET, help="x264 preset（默认 medium）")
    parser.add_argument("--ass-file", default="", help="外部 ASS 字幕文件（提供后不再内置生成）")
    parser.add_argument("--dry-run", action="store_true", help="只打印将要执行的 ffmpeg 命令")
    args = parser.parse_args()

    ffmpeg, ffprobe, ff_dir = find_ffmpeg()
    if not ffmpeg:
        _die(EXIT_NO_FFMPEG,
             "无法渲染成片：系统里没有 ffmpeg。\n"
             + ffmpeg_missing_help("ffmpeg")
             + "\n  注意：草稿链路不受影响（写草稿那一步不需要 ffmpeg）。")
    if ff_dir and ff_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = ff_dir + os.pathsep + os.environ.get("PATH", "")

    plan = load_edit_plan(args.edit_plan)
    w, h, canvas_src = resolve_canvas(plan)
    meta = plan.get("meta") or {}
    fps = int(meta.get("fps") or SAFE_FPS)

    lookup = build_source_lookup(args.media_index)
    segs = resolve_segments(plan, lookup)
    transitions = build_transitions(plan, len(segs))
    has_transition = any(transitions)

    out_path = os.path.abspath(args.output)
    out_dir = os.path.dirname(out_path) or "."
    os.makedirs(out_dir, exist_ok=True)
    work_dir = os.path.abspath(args.work_dir) if args.work_dir else os.path.join(out_dir, "_render_work")
    os.makedirs(work_dir, exist_ok=True)

    total = sum(s["duration"] for s in segs) - sum(
        t["duration"] for t in transitions if t)
    _stderr("[INFO] 画布 %dx%d（%s）@%dfps ｜ %d 个镜头 ｜ 预计成片 %.3fs ｜ 转场 %s"
            % (w, h, canvas_src, fps, len(segs), total,
               "有" if has_transition else "无（硬切）"))

    runner = Runner(ffmpeg, dry_run=args.dry_run)
    t0 = time.time()

    try:
        # ① 规整
        norms = [normalize_segment(runner, s, w, h, fps, work_dir, args.crf, args.preset) for s in segs]
        # ② 拼接
        if has_transition:
            merged = xfade_segments(runner, norms, transitions, work_dir, args.crf, args.preset, ffprobe)
        else:
            merged = concat_segments(runner, norms, work_dir, args.crf, args.preset)
        actual = probe_duration(ffprobe, merged)
        if actual:
            drift = abs(actual - total)
            _stderr("[INFO] 拼接实测时长 %.3fs（计划 %.3fs，偏差 %.3fs）" % (actual, total, drift))
            if drift > 0.5 and not args.dry_run:
                _stderr("[WARN] 成片时长与计划偏差超过 0.5s，请检查镜头时长与转场设置")
        # ③ 字幕
        captioned, sub_count = burn_subtitles(runner, merged, plan, w, h, work_dir, args.crf, args.preset,
                                              args.ass_file or None)
        # ④ 混音
        final_src, mix_count = mix_audio(runner, captioned, plan, work_dir, total, ffprobe)
    except RuntimeError as e:
        # 契约：渲染失败也要打一行结构化 JSON，调用方靠它判断成败与原因
        _die(EXIT_RENDER, str(e))

    if args.dry_run:
        print(json.dumps({"status": "ok", "dry_run": True, "output": out_path,
                          "ffmpeg": ffmpeg, "calls": len(runner.calls)}, ensure_ascii=False))
        return
    # ⑤ 输出（dry-run 之外的正常路径：把最终产物搬到 --output）
    if os.path.abspath(final_src) != out_path:
        if os.path.exists(out_path):
            os.remove(out_path)
        shutil.copy2(final_src, out_path)

    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        _die(EXIT_RENDER, "渲染结束但产物不存在或为空：%s" % out_path)

    real_dir = probe_duration(ffprobe, out_path)
    print(json.dumps({
        "status": "ok",
        "output": out_path,
        "width": w, "height": h, "fps": fps,
        "segments": len(segs),
        "transitions": sum(1 for t in transitions if t),
        "subtitles": sub_count,
        "audio_layers": mix_count,
        "planned_duration": round(total, 3),
        "actual_duration": real_dir,
        "size_bytes": os.path.getsize(out_path),
        "elapsed_seconds": round(time.time() - t0, 1),
        "work_dir": work_dir if (args.keep_work or True) else None,
        "ffmpeg": ffmpeg,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
