# -*- coding: utf-8 -*-
"""素材摄取 —— 扫描素材文件、用 ffprobe 探测元数据、产出 `media_index.json`。

用途（全自动剪辑链路 Stage ①）：
    素材（本地文件夹 / 上游工作流产物）
        → 本脚本 → media_index.json（交给 AI 做剪辑决策）

输入形态（两种来源可混用，本层统一按「一批文件路径」处理，不做来源区分）：
    · 本地素材文件夹（视频/图片/音乐混放，自动分类）
    · 上游工作流产物（AI 生成的素材、其他步骤落盘的文件）

用法：
    python scripts/ingest_media.py --input <目录或文件> [--input <...>] \
                                   [--output media_index.json] [--no-recursive] [--json]

产物（media_index.json）：
    { "generated_at", "ffprobe", "probe_backend", "items": [ {...} ], "summary": {...} }

探测后端（2026-10-02）：优先 ffprobe；系统没有时**自动退回 ffmpeg**（解析 `-i` 的 stderr），
    字段与 ffprobe 逐一对齐，唯一差异是 duration 精度 0.01s（详见 `_parse_ffmpeg_probe`）。
    真后端记在 `probe_backend` 字段里。

契约：
    · 成功：stdout 打印 {"status":"ok", "media_index": <路径>, "summary": {...}}，退出码 0
    · 失败：stdout 打印 {"status":"error", "error": <说明>}，退出码 2（参数）/ 3（既无 ffprobe 也无 ffmpeg）/ 4（无可用素材）
    · 单个文件探测失败**不中断**整体（记入 items[].error 并计数告警）
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _deps import JsonArgumentParser  # noqa: E402  （参数错误时补打结构化 JSON）
from _deps import ffmpeg_missing_help, imageio_ffmpeg_exe  # noqa: E402
from _deps import is_ffprobe as _is_ffprobe  # noqa: E402  （判定走 JSON 还是 stderr 解析）

# ========== 素材分类（按扩展名；未命中一律忽略并计数） ==========
VIDEO_EXT = {
    ".mp4", ".mov", ".m4v", ".avi", ".flv", ".mkv", ".rmvb", ".rm",
    ".webm", ".mpg", ".mpeg", ".ts", ".m2ts", ".wmv", ".3gp",
}
IMAGE_EXT = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff", ".heic", ".heif",
}
AUDIO_EXT = {
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".oga", ".wma", ".opus", ".aiff", ".ape",
}

# 剪映/本链路可安全直用的视频编码与像素格式（其余标记需转码）
SAFE_VCODECS = {"h264", "hevc"}
SAFE_PIX_FMTS = {"yuv420p", "yuvj420p"}
# 帧率不一致超过该比例即视为可变帧率（VFR），VFR 会导致音画不同步
VFR_TOLERANCE = 0.005

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_NO_FFPROBE = 3
EXIT_NO_MEDIA = 4


def _die(code, message):
    """按契约打印结构化错误并以指定退出码结束"""
    print(json.dumps({"status": "error", "error": message}, ensure_ascii=False))
    raise SystemExit(code)


def find_ffprobe():
    """跨平台定位**探测工具**：ffprobe 优先，都没有时退回 imageio-ffmpeg 带的 ffmpeg。

    返回 (tool_path, tool_dir)。tool_dir 用于把同目录一起加进 PATH
    （某些构建的 ffprobe 依赖同目录的 DLL）。

    为什么要退回 ffmpeg（2026-10-02 新增）：
        本链路的「首次使用零人工」要求不依赖用户手动装 ffmpeg 发行版；而 pip 能装的
        只有 `imageio-ffmpeg`（自带 ffmpeg，**不含 ffprobe**）。故当系统里没有 ffprobe 时，
        改用 `ffmpeg -i <file>` 的 stderr 解析来探测，字段实测与 ffprobe 逐一对齐
        （见本文件 `_parse_ffmpeg_probe` 的差异说明）。
        调用方无需区分：`probe()` 按可执行文件名自行判定走哪条路。
    """
    hit = shutil.which("ffprobe") or shutil.which("ffprobe.exe")
    if hit:
        return hit, os.path.dirname(os.path.abspath(hit))

    # PATH 未命中：探测常见位置（仅作兜底，不改变用户环境）
    roots = []
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", "")
        if base:
            roots.append(os.path.join(base, "Microsoft", "WinGet", "Links"))
    else:
        roots += ["/usr/local/bin", "/opt/homebrew/bin", "/usr/bin"]

    for root in roots:
        exe = os.path.join(root, "ffprobe.exe" if sys.platform == "win32" else "ffprobe")
        if os.path.isfile(exe):
            return exe, root

    # 最后一级兜底：pip 装的 imageio-ffmpeg 自带 ffmpeg（没有 ffprobe，走 stderr 解析）
    exe = imageio_ffmpeg_exe()
    if exe:
        return exe, os.path.dirname(os.path.abspath(exe))
    return None, None


def _run(cmd, timeout=30):
    """跑子进程并返回 (returncode, stdout, stderr)；不抛异常，交给调用方判定"""
    try:
        p = subprocess.run(
            cmd, capture_output=True, timeout=timeout,
            creationflags=(subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0),
        )
    except FileNotFoundError:
        return -1, "", "可执行文件不存在"
    except subprocess.TimeoutExpired:
        return -2, "", "探测超时（%ss）" % timeout
    except Exception as e:  # noqa: BLE001
        return -3, "", "%s: %s" % (type(e).__name__, e)
    dec = lambda b: b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")
    return p.returncode, dec(p.stdout), dec(p.stderr)


def _frac(value):
    """把 ffprobe 的 "30000/1001" 这类分数字符串转成 float；非法返回 None"""
    if not value or value in ("0/0", "N/A"):
        return None
    try:
        if "/" in value:
            num, den = value.split("/", 1)
            den = float(den)
            return float(num) / den if den else None
        return float(value)
    except (ValueError, ZeroDivisionError):
        return None


# ========== ffmpeg stderr 解析（系统没有 ffprobe 时的兜底探测） ==========
# 实测依据（2026-10-02，本机 ffmpeg essentials build）：
#   $ ffmpeg -i av.mp4        ← 故意不给输出文件：ffmpeg 打印流信息后以退出码 1 结束
#   Duration: 00:00:01.00, start: 0.000000, bitrate: 148 kb/s
#   Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), yuv420p(progressive),
#                          320x240 [SAR 1:1 DAR 4:3], 58 kb/s, 25 fps, 25 tbr, 12800 tbn (default)
#   Stream #0:1[0x2](und): Audio: aac (LC) (mp4a / 0x6134706D), 44100 Hz, mono, fltp, 70 kb/s
#     Metadata:                ← 流级子行（更深缩进），必须跳过
#       handler_name    : SoundHandler
#
# 逐字段与 ffprobe 对照后的结论：
#   · `X fps` = avg_frame_rate、`Y tbr` = r_frame_rate ⇒ **VFR 判定可原样保留**；
#   · `Display Matrix: rotation of -90.00 degrees` 的符号与 ffprobe 的 rotation 一致；
#   · 分辨率取「逗号 + 空格」之后的数字对，避开 avc1 / 0x31637661 这类十六进制串；
#   · ⚠️ 唯一精度损失：`Duration` 行只保留两位小数（ffprobe 可达微秒）⇒ 0.01s。
_RE_FF_DURATION = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_RE_FF_SIZE = re.compile(r",\s*(\d{2,5})x(\d{2,5})(?=[\s,\[]|$)")
_RE_FF_FPS = re.compile(r"([\d.]+)\s*fps")
_RE_FF_TBR = re.compile(r"([\d.]+)\s*tbr")
_RE_FF_HZ = re.compile(r"(\d+)\s*Hz")
_RE_FF_ROT = re.compile(r"rotation of\s*(-?[\d.]+)\s*degrees")
_RE_FF_CHANNELS = re.compile(r"(\d+)\s*channels")
# ffmpeg 用别名表达声道数；别名未命中时再试 "N channels"
_FF_CHANNEL_ALIASES = {
    "mono": 1, "stereo": 2, "2.1": 3, "3.0": 3, "4.0": 4,
    "5.0": 5, "5.1": 6, "6.1": 7, "7.1": 8,
}


def _parse_ffmpeg_probe(text):
    """把 `ffmpeg -i <file>` 的 stderr 解析成与 ffprobe 同构的字段字典。

    只认输入流（以「两个空格 + `Stream #0:`」开头的行）：输出流描述与 `->` 映射行
    的形态不同，天然被排除。探测时不传输出参数，因此**不解码**，速度与 ffprobe 同级。
    """
    out = {
        "duration": None, "width": None, "height": None,
        "fps": None, "_fps_raw": None, "vcodec": None, "pix_fmt": None,
        "has_audio": False, "acodec": None, "sample_rate": None,
        "channels": None, "rotation": None,
    }

    m = _RE_FF_DURATION.search(text)  # "Duration: N/A"（如 png）自然不匹配 → 保持 None
    if m:
        hh, mm, ss = m.groups()
        out["duration"] = round(int(hh) * 3600 + int(mm) * 60 + float(ss), 3)

    m = _RE_FF_ROT.search(text)
    if m:
        try:
            out["rotation"] = int(float(m.group(1)))
        except ValueError:
            pass

    for line in text.splitlines():
        if not line.startswith("  Stream #0:"):
            continue

        if ": Video:" in line and out["vcodec"] is None:
            seg = line.split("Video:", 1)[1]
            parts = [p.strip() for p in seg.split(",")]
            head = parts[0].split()
            out["vcodec"] = head[0] if head else None
            if len(parts) > 1:
                # "yuv420p(progressive)"、"yuvj444p(pc, bt470bg/unknown/unknown)" → 取括号前
                out["pix_fmt"] = parts[1].split("(")[0].strip() or None
            ms = _RE_FF_SIZE.search(seg)
            if ms:
                out["width"], out["height"] = int(ms.group(1)), int(ms.group(2))
            mf, mt = _RE_FF_FPS.search(seg), _RE_FF_TBR.search(seg)
            avg = float(mf.group(1)) if mf else None
            raw = float(mt.group(1)) if mt else None
            out["fps"] = round(avg or raw, 4) if (avg or raw) else None
            out["_fps_raw"] = raw  # 对应 ffprobe 的 r_frame_rate，供 VFR 判定

        elif ": Audio:" in line and not out["has_audio"]:
            seg = line.split("Audio:", 1)[1]
            parts = [p.strip() for p in seg.split(",")]
            out["has_audio"] = True
            head = parts[0].split()
            out["acodec"] = head[0] if head else None
            mh = _RE_FF_HZ.search(seg)
            if mh:
                try:
                    out["sample_rate"] = int(mh.group(1))
                except ValueError:
                    pass
            for p in parts[1:]:
                key = p.split("(")[0].strip().lower()
                if key in _FF_CHANNEL_ALIASES:
                    out["channels"] = _FF_CHANNEL_ALIASES[key]
                    break
                mc = _RE_FF_CHANNELS.match(key)
                if mc:
                    out["channels"] = int(mc.group(1))
                    break
    return out


def classify(path):
    """按扩展名返回 "video" / "image" / "audio"；不识别返回 None"""
    ext = os.path.splitext(path)[1].lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in IMAGE_EXT:
        return "image"
    if ext in AUDIO_EXT:
        return "audio"
    return None


def probe(path, tool):
    """探测单个素材，返回元数据 dict（失败时带 error 字段，不抛异常）。

    `tool` 可以是 **ffprobe**（JSON 输出，首选）或 **ffmpeg**（系统没有 ffprobe 时的
    兜底，解析 `-i` 的 stderr）。两条路产出的字段完全同构，调用方无需区分。
    """
    info = {
        "path": os.path.abspath(path),
        "name": os.path.basename(path),
        "size_bytes": None,
        "duration": None,
        "width": None,
        "height": None,
        "fps": None,
        "vcodec": None,
        "pix_fmt": None,
        "has_audio": False,
        "acodec": None,
        "sample_rate": None,
        "channels": None,
        "rotation": None,
        "error": None,
    }
    try:
        info["size_bytes"] = os.path.getsize(path)
    except OSError as e:
        info["error"] = "读文件失败: %s" % e
        return info

    if _is_ffprobe(tool):
        return _probe_via_ffprobe(path, tool, info)
    return _probe_via_ffmpeg(path, tool, info)


def _probe_via_ffprobe(path, ffprobe, info):
    """ffprobe 路（首选）：JSON 输出，字段最全、duration 精确到微秒"""
    code, out, err = _run([
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", "--", path,
    ])
    if code != 0:
        info["error"] = "ffprobe 退出码 %s：%s" % (code, (err or "").strip()[:200])
        return info
    try:
        data = json.loads(out or "{}")
    except json.JSONDecodeError as e:
        info["error"] = "ffprobe 输出不是合法 JSON：%s" % e
        return info

    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    if fmt.get("duration") not in (None, "N/A"):
        try:
            info["duration"] = round(float(fmt["duration"]), 3)
        except (TypeError, ValueError):
            pass

    for st in streams:
        kind = st.get("codec_type")
        if kind == "video" and info["vcodec"] is None:
            info["vcodec"] = st.get("codec_name")
            info["width"] = st.get("width")
            info["height"] = st.get("height")
            info["pix_fmt"] = st.get("pix_fmt")
            avg = _frac(st.get("avg_frame_rate"))
            raw = _frac(st.get("r_frame_rate"))
            info["fps"] = round(avg or raw, 4) if (avg or raw) else None
            # VFR 判定：平均帧率与标称帧率偏差超阈值
            info["_vfr"] = bool(
                avg and raw and abs(avg - raw) / max(raw, 1e-9) > VFR_TOLERANCE
            )
            # 部分格式（图片）duration 只在 stream 上
            if info["duration"] is None and st.get("duration") not in (None, "N/A"):
                try:
                    info["duration"] = round(float(st["duration"]), 3)
                except (TypeError, ValueError):
                    pass
          # 旋转元数据（手机竖拍素材常见；决定是否需要先转正）
            for sd in (st.get("side_data_list") or []):
                if "rotation" in sd:
                    try:
                        info["rotation"] = int(float(sd["rotation"]))
                    except (TypeError, ValueError):
                        pass
        elif kind == "audio" and not info["has_audio"]:
            info["has_audio"] = True
            info["acodec"] = st.get("codec_name")
            try:
                info["sample_rate"] = int(st.get("sample_rate") or 0) or None
            except (TypeError, ValueError):
                pass
            info["channels"] = st.get("channels")
    return info


def _probe_via_ffmpeg(path, ffmpeg, info):
    """ffmpeg 兜底路：解析 `ffmpeg -i` 的 stderr。

    注意退出码无意义 —— 不给输出文件时 ffmpeg 固定以 1 结束（"At least one output
    file must be specified"），这正是我们想要的：拿到流信息且**不做任何解码**。
    因此判失败只能看「有没有解析出任何流信息」。
    """
    code, _out, err = _run([ffmpeg, "-hide_banner", "-i", path])
    parsed = _parse_ffmpeg_probe(err or "")

    has_any = parsed["has_audio"] or any(
        parsed[k] is not None for k in ("width", "height", "duration", "vcodec")
    )
    if not has_any:
        tail = " ｜ ".join(l.strip() for l in (err or "").strip().splitlines()[-3:])
        info["error"] = "ffmpeg 无法解析该文件（退出码 %s）：%s" % (code, tail[:200] or "无输出")
        return info

    info.update({k: v for k, v in parsed.items() if k != "_fps_raw"})
    # VFR 判定与 ffprobe 路严格同构：只有**存在视频流**时才设 `_vfr`
    # （ffprobe 路在同一位置赋值；纯音频文件两路都不该出现该键，否则判定结果会分叉）
    if parsed["vcodec"] is not None:
        avg, raw = parsed["fps"], parsed["_fps_raw"]
        info["_vfr"] = bool(avg and raw and abs(avg - raw) / max(raw, 1e-9) > VFR_TOLERANCE)
    return info


def judge_transcode(info, kind):
    """判断是否需要转码，返回原因列表（空列表=可直用）"""
    reasons = []
    if kind != "video":
        return reasons  # 图片由渲染期统一缩放；音频在混音时必然重编码
    if info.get("error"):
        return ["探测失败，需人工确认"]
    vcodec = (info.get("vcodec") or "").lower()
    if vcodec and vcodec not in SAFE_VCODECS:
        reasons.append("编码 %s 非 H.264/H.265" % vcodec)
    pix = (info.get("pix_fmt") or "").lower()
    if pix and pix not in SAFE_PIX_FMTS:
        reasons.append("像素格式 %s 非 yuv420p" % pix)
    if info.get("_vfr"):
        reasons.append("可变帧率(VFR)，易致音画不同步")
    if info.get("rotation"):
        reasons.append("带旋转元数据 %s°" % info["rotation"])
    return reasons


def _natural_key(name):
    """自然排序：让 shot2 排在 shot10 前面"""
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def collect_inputs(paths, recursive=True):
    """把「目录 / 文件」混合入参展开成文件清单（保持顺序、去重）"""
    found, seen = [], set()
    for raw in paths:
        p = os.path.abspath(os.path.expanduser(raw))
        if os.path.isdir(p):
            if recursive:
                for root, dirs, files in os.walk(p):
                    dirs.sort(key=_natural_key)
                    for name in sorted(files, key=_natural_key):
                        fp = os.path.join(root, name)
                        if fp not in seen:
                            seen.add(fp)
                            found.append(fp)
            else:
                for name in sorted(os.listdir(p), key=_natural_key):
                    fp = os.path.join(p, name)
                    if os.path.isfile(fp) and fp not in seen:
                        seen.add(fp)
                        found.append(fp)
        elif os.path.isfile(p):
            if p not in seen:
                seen.add(p)
                found.append(p)
        else:
            sys.stderr.write("[WARN] 路径不存在，已跳过：%s\n" % raw)
    return found


def build_index(inputs, ffprobe, workers=8):
    """探测全部素材并组装 media_index（并发探测，单文件失败不影响整体）"""
    items, ignored = [], []
    order = {"video": 0, "image": 0, "audio": 0}
    prefix = {"video": "v", "image": "i", "audio": "a"}

    # 先分类（决定 id 与并发任务），保持输入顺序
    targets = []
    for fp in inputs:
        kind = classify(fp)
        if kind is None:
            ignored.append(fp)
        else:
            targets.append((fp, kind))

    def work(pair):
        fp, kind = pair
        return kind, probe(fp, ffprobe)

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(targets) or 1))) as pool:
        results = list(pool.map(work, targets)) if targets else []

    for kind, info in results:
        order[kind] += 1
        info["id"] = "%s%03d" % (prefix[kind], order[kind])
        info["type"] = kind
        info["needs_transcode"] = False
        info["transcode_reason"] = judge_transcode(info, kind)
        info["needs_transcode"] = bool(info["transcode_reason"])
        info.pop("_vfr", None)
        items.append(info)

    videos = [i for i in items if i["type"] == "video"]
    images = [i for i in items if i["type"] == "image"]
    audios = [i for i in items if i["type"] == "audio"]
    failed = [i for i in items if i.get("error")]
    summary = {
        "video_count": len(videos),
        "image_count": len(images),
        "audio_count": len(audios),
        "total_count": len(items),
        "total_video_duration": round(sum(v["duration"] or 0 for v in videos), 3),
        "needs_transcode_count": len([i for i in items if i["needs_transcode"]]),
        "probe_failed_count": len(failed),
        "ignored_count": len(ignored),
        "ignored_extensions": sorted({os.path.splitext(p)[1].lower() for p in ignored}),
    }
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "ffprobe": ffprobe,
        # 实际使用的探测后端：ffprobe（首选）/ ffmpeg（兜底，duration 精度 0.01s）。
        # 字段名保留 `ffprobe` 是为了不破坏既有产物形态，这里额外标明真实后端，
        # 免得下游看到路径里是 ffmpeg 时误判。
        "probe_backend": "ffprobe" if _is_ffprobe(ffprobe) else "ffmpeg",
        "items": items,
        "summary": summary,
    }


def main():
    parser = JsonArgumentParser(description="素材摄取：扫描素材并探测元数据，产出 media_index.json")
    parser.add_argument("--input", action="append", required=True,
                        help="素材目录或文件（可重复传入；目录默认递归）")
    parser.add_argument("--output", default="media_index.json",
                        help="media_index.json 输出路径（默认当前目录）")
    parser.add_argument("--no-recursive", action="store_true",
                        help="目录只取第一层，不递归子目录")
    parser.add_argument("--workers", type=int, default=8, help="并发探测线程数（默认 8）")
    args = parser.parse_args()

    ffprobe, ffmpeg_dir = find_ffprobe()
    if not ffprobe:
        _die(EXIT_NO_FFPROBE,
             "无法探测素材元数据：既没有 ffprobe，也没有可用的 ffmpeg。\n"
             + ffmpeg_missing_help("ffprobe（或 ffmpeg）"))
    # 把 ffmpeg 同目录加进 PATH，避免某些构建缺 DLL
    if ffmpeg_dir and ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

    inputs = collect_inputs(args.input, recursive=not args.no_recursive)
    if not inputs:
        _die(EXIT_NO_MEDIA, "入参路径下没有找到任何文件：%s" % ", ".join(args.input))

    index = build_index(inputs, ffprobe, workers=args.workers)

    if index["probe_backend"] == "ffmpeg":
        print("[WARN] 未找到 ffprobe，已改用 ffmpeg 解析流信息兜底：字段与 ffprobe 一致，"
              "但 duration 只精确到 0.01s。若需要微秒级时长，请另装含 ffprobe 的完整 ffmpeg。",
              file=sys.stderr)

    if index["summary"]["total_count"] == 0:
        _die(EXIT_NO_MEDIA,
             "找到了 %d 个文件，但没有一个是可识别的视频/图片/音频（忽略的扩展名：%s）。"
             % (len(inputs), ", ".join(index["summary"]["ignored_extensions"]) or "无"))

    out_path = os.path.abspath(args.output)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)

    s = index["summary"]
    print("[INFO] 素材摄取完成：视频 %d / 图片 %d / 音频 %d（共 %d）→ %s"
          % (s["video_count"], s["image_count"], s["audio_count"], s["total_count"], out_path),
          file=sys.stderr)
    print("[INFO] 视频总时长 %.3fs ｜ 需转码 %d ｜ 探测失败 %d ｜ 忽略 %d"
          % (s["total_video_duration"], s["needs_transcode_count"],
             s["probe_failed_count"], s["ignored_count"]), file=sys.stderr)
    for it in index["items"]:
        if it["needs_transcode"]:
            print("[WARN] %s(%s) 建议转码：%s" % (it["id"], it["name"], "；".join(it["transcode_reason"])),
                  file=sys.stderr)
        if it["error"]:
            print("[WARN] %s(%s) 探测失败：%s" % (it["id"], it["name"], it["error"]), file=sys.stderr)

    print(json.dumps({
        "status": "ok",
        "media_index": out_path,
        "summary": s,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
