#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""analyze_video.py — 视频分析预处理脚本（video-summary-analyzer 技能核心脚本）

功能：对单个视频文件执行三项确定性预处理，产出供多模态总结的结构化素材：
  1. 元数据探测：时长、分辨率、帧率、码率、音轨信息（解析 ffmpeg -i 输出）
  2. 关键帧抽取：按目标帧数自适应计算抽帧间隔，等比缩放至 640px 宽，JPEG 输出
  3. 音轨提取：转 16kHz 单声道 PCM WAV（供语音转写使用；无音轨时自动跳过）

依赖：ffmpeg 二进制（优先取 PATH 中的 ffmpeg，其次 imageio_ffmpeg 包内置的静态 ffmpeg）

用法：
  python analyze_video.py <视频路径> --out <输出目录> [--frames 12] [--skip-audio]

输出（写入 --out 目录）：
  metadata.json   结构化元数据 + 帧清单（含每帧时间戳）
  frames/         关键帧 JPEG（frame_001.jpg, frame_002.jpg, ...）
  audio_16k.wav   16kHz 单声道 WAV（仅当视频含音轨时）

退出码：0 成功；1 参数/文件错误；2 ffmpeg 不可用；3 ffmpeg 执行失败。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys


def run_cmd(cmd, timeout=300):
    """执行外部命令，返回 (returncode, stdout, stderr)。"""
    proc = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace"),
        proc.stderr.decode("utf-8", errors="replace"),
    )


def _ffmpeg_works(exe):
    """验证候选 ffmpeg 真实可执行（本机曾出现 site-packages 内二进制被清空为 0 字节的情况，
    仅凭文件存在不足以判定可用）。"""
    if not exe or not os.path.isfile(exe) or os.path.getsize(exe) < 1024 * 1024:
        return False
    try:
        rc, out, _ = run_cmd([exe, "-version"], timeout=30)
        return rc == 0 and "ffmpeg version" in out
    except Exception:  # noqa: BLE001 - 任何执行异常都视为不可用
        return False


def find_ffmpeg():
    """按优先级定位可用的 ffmpeg：
    1. IMAGEIO_FFMPEG_EXE 环境变量（显式覆盖）
    2. PATH 中的 ffmpeg
    3. imageio_ffmpeg 包内置的静态二进制
    4. 调用方通过 IMAGEIO_FFMPEG_EXE 指定的其他副本
    """
    env_exe = os.environ.get("IMAGEIO_FFMPEG_EXE")
    if _ffmpeg_works(env_exe):
        return env_exe

    found = shutil.which("ffmpeg")
    if _ffmpeg_works(found):
        return found

    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if _ffmpeg_works(exe):
            return exe
    except ImportError:
        pass

    return None


def probe_metadata(ffmpeg, video_path):
    """解析 `ffmpeg -i` 的 stderr，提取时长/分辨率/帧率/音轨信息。

    ffmpeg 7.x 的流行式：`Stream #0:0[0x1](und): Video: h264 (High) ..., 1280x720, 25 fps`
    按行匹配，避免流序号后的语言标签干扰。
    """
    rc, _, err = run_cmd([ffmpeg, "-hide_banner", "-i", video_path])
    meta = {"duration_sec": None, "resolution": None, "fps": None,
            "bitrate_kbps": None, "has_audio": False,
            "audio_codec": None, "audio_sample_rate": None, "audio_channels": None,
            "video_codec": None}

    for line in err.splitlines():
        line = line.strip()
        if line.startswith("Duration:"):
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", line)
            if m:
                h, mi, s = m.groups()
                meta["duration_sec"] = round(int(h) * 3600 + int(mi) * 60 + float(s), 2)
            m = re.search(r"bitrate:\s*(\d+)\s*kb/s", line)
            if m:
                meta["bitrate_kbps"] = int(m.group(1))
        elif line.startswith("Stream #"):
            if ": Video:" in line:
                if not meta["video_codec"]:
                    m = re.search(r"Video:\s*(\w+)", line)
                    meta["video_codec"] = m.group(1) if m else None
                if not meta["resolution"]:
                    m = re.search(r"(\d{2,5})x(\d{2,5})", line)
                    if m:
                        meta["resolution"] = "%sx%s" % (m.group(1), m.group(2))
                if not meta["fps"]:
                    m = re.search(r"([\d.]+)\s*fps", line)
                    if m:
                        meta["fps"] = float(m.group(1))
            elif ": Audio:" in line and not meta["has_audio"]:
                meta["has_audio"] = True
                m = re.search(r"Audio:\s*(\w+)", line)
                meta["audio_codec"] = m.group(1) if m else None
                m = re.search(r"(\d+)\s*Hz", line)
                meta["audio_sample_rate"] = int(m.group(1)) if m else None
                m = re.search(r"\b(mono|stereo)\b", line)
                meta["audio_channels"] = m.group(1) if m else None
    return meta


def extract_frames(ffmpeg, video_path, out_dir, duration, target_frames, max_interval):
    """自适应抽帧：帧数固定为目标值，间隔 = 时长/目标帧数（夹在 [1, max_interval] 秒）。

    每个目标时间点用独立 `-ss` 精确 seek 抽取（accurate_seek 默认开启），
    帧内容时间与目标时间的偏差不超过一个帧周期；不依赖 fps 过滤器的
    重打戳行为（其输出 pts 为标称边界值，可能与实际选中的输入帧相差半个间隔）。
    """
    frames_dir = os.path.join(out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    if duration and duration > 0:
        interval = duration / float(target_frames)
    else:
        interval = 5.0  # 时长未知时的保守默认
    interval = max(1.0, min(interval, max_interval))

    manifest = []
    for k in range(target_frames):
        t = k * interval
        if duration and t >= duration:
            break
        fname = "frame_%03d.jpg" % (k + 1)
        out_path = os.path.join(frames_dir, fname)
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
               "-ss", "%.3f" % t, "-i", video_path,
               "-frames:v", "1", "-vf", "scale=640:-2",
               "-q:v", "4", out_path]
        rc, _, err = run_cmd(cmd, timeout=120)
        if rc == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1024:
            manifest.append({"file": "frames/%s" % fname, "time_sec": round(t, 1)})
        # 单个时间点失败（如 seek 越界）时跳过，不中断整体流程
    if not manifest:
        raise RuntimeError("抽帧失败：未提取到任何关键帧")
    return manifest, round(interval, 2)


def extract_audio(ffmpeg, video_path, out_dir):
    """提取 16kHz 单声道音频；优先 PCM WAV，失败兜底 AAC M4A。无音轨返回 None。"""
    wav_path = os.path.join(out_dir, "audio_16k.wav")
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-i", video_path, "-vn", "-ac", "1", "-ar", "16000",
           "-c:a", "pcm_s16le", wav_path]
    rc, _, err = run_cmd(cmd, timeout=600)
    if rc == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 1024:
        return wav_path
    # 兜底：AAC 容器（转写工具同样支持 m4a）
    m4a_path = os.path.join(out_dir, "audio_16k.m4a")
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-i", video_path, "-vn", "-ac", "1", "-ar", "16000",
           "-c:a", "aac", "-b:a", "48k", m4a_path]
    rc, _, _ = run_cmd(cmd, timeout=600)
    if rc == 0 and os.path.exists(m4a_path) and os.path.getsize(m4a_path) > 1024:
        return m4a_path
    return None


def main():
    parser = argparse.ArgumentParser(description="视频分析预处理：元数据 + 关键帧 + 音轨")
    parser.add_argument("video", help="视频文件路径")
    parser.add_argument("--out", default=None, help="输出目录（默认 <视频名>_analysis）")
    parser.add_argument("--frames", type=int, default=12,
                        help="目标关键帧数量，默认 12（范围 6-24）")
    parser.add_argument("--max-interval", type=float, default=30.0,
                        help="抽帧间隔上限（秒），默认 30")
    parser.add_argument("--skip-audio", action="store_true", help="跳过音轨提取")
    args = parser.parse_args()

    video = os.path.abspath(args.video)
    if not os.path.isfile(video):
        print(json.dumps({"error": "视频文件不存在: %s" % video}, ensure_ascii=False))
        return 1

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print(json.dumps({
            "error": "未找到可用的 ffmpeg",
            "hint": "修复方式（任选一）：1) pip install imageio-ffmpeg；"
                    "2) 确保 ffmpeg 在 PATH 中；"
                    "3) 本机若出现 site-packages 内二进制被清空为 0 字节的情况，"
                    "从其他完好 venv 的 imageio_ffmpeg/binaries/ 复制 ffmpeg-win-*.exe 恢复，"
                    "或设置 IMAGEIO_FFMPEG_EXE 环境变量指向可用二进制",
        }, ensure_ascii=False))
        return 2

    out_dir = args.out or (os.path.splitext(video)[0] + "_analysis")
    os.makedirs(out_dir, exist_ok=True)

    try:
        meta = probe_metadata(ffmpeg, video)
        meta["size_mb"] = round(os.path.getsize(video) / 1048576.0, 2)
        frames, interval = extract_frames(
            ffmpeg, video, out_dir, meta.get("duration_sec"),
            max(6, min(args.frames, 24)), args.max_interval)
        audio = None if args.skip_audio or not meta["has_audio"] else extract_audio(ffmpeg, video, out_dir)
    except Exception as exc:  # noqa: BLE001 - 统一转为 JSON 错误输出
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 3

    result = {
        "video": video,
        "output_dir": os.path.abspath(out_dir),
        "metadata": meta,
        "frame_interval_sec": interval,
        "frame_count": len(frames),
        "frames": frames,
        "audio_file": os.path.abspath(audio) if audio else None,
        "next_step": "对 audio_file（或视频本身）调用语音转写；再用多模态能力逐帧阅读 frames 中的 JPEG",
    }
    with open(os.path.join(out_dir, "metadata.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
