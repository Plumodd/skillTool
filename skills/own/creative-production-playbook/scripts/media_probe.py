#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""视频规格探测、按时间码抽帧、镜头切点、联系表与交付门禁。

    python media_probe.py in.mp4 --json
    python media_probe.py in.mp4 --expect-w 1920 --expect-h 1080 --expect-fps 30 --expect-duration 60 --max-mb 200
    python media_probe.py ref.mp4 --frames "2.771,8.313,13.855" --outdir ref
    python media_probe.py ref.mp4 --scenes
    python media_probe.py ref.mp4 --sheet 12 --sheet-out contact.jpg
"""

from __future__ import annotations

import argparse, json, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _find(tool: str) -> str:
    found = shutil.which(tool)
    if found:
        return found
    for base in (r"C:\ffmpeg\bin", "/usr/local/bin", "/opt/homebrew/bin"):
        cand = Path(base) / (tool + (".exe" if os.name == "nt" else ""))
        if cand.exists():
            return str(cand)
    raise FileNotFoundError(f"找不到 {tool}，请确认已在 PATH 中")


def _run(cmd, timeout=1800):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _ratio(v):
    if not v or v == "0/0":
        return None
    try:
        if "/" in v:
            a, b = v.split("/", 1)
            return float(a) / float(b) if float(b) else None
        return float(v)
    except (ValueError, ZeroDivisionError):
        return None


def probe(path: Path) -> dict:
    p = _run([_find("ffprobe"), "-v", "error", "-print_format", "json",
              "-show_format", "-show_streams", str(path)])
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or "ffprobe 失败")
    raw = json.loads(p.stdout or "{}")
    fmt = raw.get("format", {})
    streams = raw.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    info = {
        "path": str(path),
        "size_mb": round(int(fmt.get("size", 0)) / 1048576, 2),
        "duration": round(float(fmt.get("duration", 0) or 0), 3),
        "bitrate_kbps": round(float(fmt.get("bit_rate", 0) or 0) / 1000),
        "format": fmt.get("format_long_name", ""),
        "has_video": bool(video),
        "has_audio": bool(audio),
    }
    if video:
        info.update({
            "width": int(video.get("width", 0)),
            "height": int(video.get("height", 0)),
            "video_codec": video.get("codec_name", ""),
            "profile": video.get("profile", ""),
            "pix_fmt": video.get("pix_fmt", ""),
            "fps": round(_ratio(video.get("r_frame_rate")) or 0, 3),
            "avg_fps": round(_ratio(video.get("avg_frame_rate")) or 0, 3),
            "nb_frames": int(video.get("nb_frames", 0) or 0),
        })
    if audio:
        info.update({
            "audio_codec": audio.get("codec_name", ""),
            "sample_rate": int(audio.get("sample_rate", 0) or 0),
            "channels": int(audio.get("channels", 0) or 0),
        })
    return info


def print_human(info: dict) -> None:
    rows = [("文件", Path(info["path"]).name), ("大小", f"{info['size_mb']} MB"),
            ("时长", f"{info['duration']} s"), ("总码率", f"{info['bitrate_kbps']} kbps")]
    if info["has_video"]:
        rows += [("画面", f"{info['width']}x{info['height']}"),
                 ("帧率", f"{info['fps']} fps（avg {info['avg_fps']}）"),
                 ("视频编码", f"{info['video_codec']} / {info['profile']} / {info['pix_fmt']}"),
                 ("帧数", str(info["nb_frames"]))]
    rows.append(("音轨", f"{info['audio_codec']} {info['sample_rate']}Hz {info['channels']}ch"
                 if info["has_audio"] else "无"))
    w = max(len(k) for k, _ in rows)
    for k, v in rows:
        print(f"{k.ljust(w)} : {v}")


def check(info: dict, a) -> list:
    out = []
    if a.expect_w:
        out.append(("宽", f"{info.get('width')} / 期望 {a.expect_w}", info.get("width") == a.expect_w))
    if a.expect_h:
        out.append(("高", f"{info.get('height')} / 期望 {a.expect_h}", info.get("height") == a.expect_h))
    if a.expect_fps:
        fps = info.get("fps") or 0
        out.append(("帧率", f"{fps} / 期望 {a.expect_fps}", abs(fps - a.expect_fps) <= 0.1))
    if a.expect_duration:
        dur = info.get("duration") or 0
        out.append(("时长", f"{dur} / 期望 {a.expect_duration}±{a.dur_tol}", abs(dur - a.expect_duration) <= a.dur_tol))
    if a.max_mb:
        out.append(("大小", f"{info.get('size_mb')} MB / 上限 {a.max_mb} MB", info.get("size_mb", 0) <= a.max_mb))
    if a.expect_audio:
        out.append(("音轨", "存在" if info["has_audio"] else "缺失", info["has_audio"]))
    return out


def print_checks(results) -> bool:
    if not results:
        return True
    print("\n规格门禁")
    ok_all = True
    for name, detail, ok in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        ok_all = ok_all and ok
    return ok_all


def extract_frames(path, times, outdir: Path, prefix: str, quiet: bool = False):
    outdir.mkdir(parents=True, exist_ok=True)
    recs = []
    for i, t in enumerate(times, 1):
        out = outdir / f"{prefix}_{i}.jpg"
        p = _run([_find("ffmpeg"), "-y", "-ss", f"{t:.3f}", "-i", str(path),
                  "-frames:v", "1", "-q:v", "2", str(out)])
        ok = p.returncode == 0 and out.exists() and out.stat().st_size > 0
        recs.append({"index": i, "time": round(t, 3), "file": str(out), "ok": ok})
        if not quiet:
            print(f"  {'OK ' if ok else 'ERR'} {t:>8.3f}s -> {out.name}")
        if not ok and not quiet:
            tail = "\n".join(p.stderr.strip().splitlines()[-4:])
            print(f"     ffmpeg: {tail}")
    (outdir / "times.json").write_text(
        json.dumps({"source": str(path), "frames": recs}, ensure_ascii=False, indent=2), encoding="utf-8")
    return recs


def detect_scenes(path, threshold: float):
    p = _run([_find("ffmpeg"), "-i", str(path), "-filter:v",
              f"select=gt(scene\\,{threshold}),showinfo", "-f", "null", "-"])
    return [t for t in (float(x) for x in re.findall(r"pts_time:([0-9.]+)", p.stderr or "")) if t > 0.05]


def contact_sheet(path, count: int, out: Path):
    dur = probe(path)["duration"]
    if dur <= 0:
        raise RuntimeError("无法读取时长")
    n = max(1, count)
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        made = 0
        for i in range(n):
            t = dur * (i + 0.5) / n
            raw = tmpdir / f"f_{i:03d}.jpg"
            p = _run([_find("ffmpeg"), "-y", "-ss", f"{t:.3f}", "-i", str(path),
                      "-frames:v", "1", "-q:v", "3", str(raw)])
            if p.returncode == 0 and raw.exists() and raw.stat().st_size > 0:
                raw.replace(tmpdir / f"seq_{made:03d}.jpg")
                made += 1
        if made == 0:
            raise RuntimeError(
                "抽样帧全部提取失败：源视频可能使用 AV1 等当前 ffmpeg 无法软解的编码，"
                "先用 ffmpeg 转成 H.264 再跑"
            )
        cols, rows = 4, math.ceil(made / 4)
        vf = ("scale=480:270:force_original_aspect_ratio=decrease,"
              f"pad=480:270:(ow-iw)/2:(oh-ih)/2:color=black,tile={cols}x{rows}")
        p = _run([_find("ffmpeg"), "-y", "-framerate", "1", "-i", str(tmpdir / "seq_%03d.jpg"),
                  "-vf", vf, "-frames:v", "1", str(out)])
        if p.returncode != 0:
            raise RuntimeError(p.stderr.strip()[-400:])


def main() -> int:
    ap = argparse.ArgumentParser(description="视频规格探测、抽帧、镜头切点与交付门禁")
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--frames")
    ap.add_argument("--outdir", default="ref")
    ap.add_argument("--prefix", default="ref")
    ap.add_argument("--scenes", action="store_true")
    ap.add_argument("--threshold", type=float, default=0.35)
    ap.add_argument("--sheet", type=int)
    ap.add_argument("--sheet-out", default="contact_sheet.jpg")
    ap.add_argument("--expect-w", type=int)
    ap.add_argument("--expect-h", type=int)
    ap.add_argument("--expect-fps", type=float)
    ap.add_argument("--expect-duration", type=float)
    ap.add_argument("--dur-tol", type=float, default=0.5)
    ap.add_argument("--max-mb", type=float)
    ap.add_argument("--expect-audio", action="store_true")
    a = ap.parse_args()

    path = Path(a.path).expanduser()
    if not path.exists():
        print(f"[错误] 文件不存在：{path}", file=sys.stderr)
        return 2
    try:
        info = probe(path)
    except Exception as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 2

    payload, ok = {"probe": info}, True
    if not a.json:
        print_human(info)

    results = check(info, a)
    if results:
        if a.json:
            ok = all(p for _, _, p in results) and ok
        else:
            ok = print_checks(results) and ok
        payload["checks"] = [{"name": n, "detail": d, "pass": p} for n, d, p in results]

    if a.frames:
        try:
            times = [float(x) for x in a.frames.replace("，", ",").split(",") if x.strip()]
        except ValueError:
            print("[错误] --frames 需要逗号分隔的数字", file=sys.stderr)
            return 2
        if not a.json:
            print("\n抽帧")
        recs = extract_frames(path, times, Path(a.outdir).expanduser(), a.prefix, quiet=a.json)
        payload["frames"] = recs
        ok = all(r["ok"] for r in recs) and ok
        if not all(r["ok"] for r in recs) and info.get("video_codec") == "av1" and not a.json:
            print("提示：源视频为 AV1，当前 ffmpeg 无软件解码器。先转码再抽帧：\n"
                  f"  ffmpeg -i \"{path}\" -c:v libx264 -crf 20 -c:a copy out_h264.mp4")

    if a.scenes:
        cuts = detect_scenes(path, a.threshold)
        payload["scenes"] = cuts
        if not a.json:
            print("\n镜头切点")
            if not cuts:
                print("  未检测到明显切点（整片可能为一个镜头）")
            for t in cuts:
                print(f"  {t:8.3f}s")

    if a.sheet:
        try:
            contact_sheet(path, a.sheet, Path(a.sheet_out).expanduser())
            payload["sheet"] = str(Path(a.sheet_out).expanduser())
            if not a.json:
                print(f"\n联系表：{payload['sheet']}")
        except Exception as exc:
            print(f"[错误] 联系表生成失败：{exc}", file=sys.stderr)
            ok = False

    if a.json:
        payload["pass"] = ok
        print(json.dumps(payload, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
