#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拉片工程：解析镜头切换检测日志 -> 生成镜头表 -> 抽取每个镜头代表帧 -> 拼联系表(contact sheet)
依赖: imageio_ffmpeg 自带的 ffmpeg 二进制 + Pillow
"""
import os, re, json, subprocess, math, sys
import _env

BASE = _env.workdir()
IN = _env.input_video()
FF = _env.find_ffmpeg()
if not FF:
    print("[x] 未找到 ffmpeg：设置 IMAGEIO_FFMPEG_EXE，或将 ffmpeg 加入 PATH", file=sys.stderr)
    sys.exit(2)
LOG = os.path.join(BASE, "shots", "scene_detect.log")
FRAMES_DIR = os.path.join(BASE, "frames")
SHEET_DIR = os.path.join(BASE, "contactsheet")
SHOTS_JSON = os.path.join(BASE, "shots", "shots.json")

FRAME_W = 1280          # 代表帧输出宽度
MIN_SHOT = 0.15         # 短于此秒数的镜头视为疑似误判(仍保留并在联系表标注)
COLS = 6                # 联系表每页列数
ROWS = 8                # 联系表每页行数

os.makedirs(FRAMES_DIR, exist_ok=True)
os.makedirs(SHEET_DIR, exist_ok=True)

def parse_shots(log_path, duration):
    """解析 showinfo 行得到镜头切换时间(每个切换点=新镜头起点)"""
    starts = [0.0]
    with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = re.search(r"pts_time:([0-9.]+)", line)
            if m:
                t = float(m.group(1))
                starts.append(round(t, 3))
    # 去重 & 排序
    starts = sorted(set(starts))
    shots = []
    for i, s in enumerate(starts):
        e = starts[i+1] if i+1 < len(starts) else duration
        dur = round(e - s, 3)
        shots.append({"idx": i+1, "start": s, "end": round(e,3), "dur": dur})
    return shots

def fmt(t):
    m = int(t // 60); s = t - m*60
    return f"{m:02d}:{s:06.3f}"

def extract_frame(mid, out_path):
    cmd = [FF, "-hide_banner", "-ss", f"{mid:.3f}", "-i", IN,
           "-frames:v", "1", "-vf", f"scale={FRAME_W}:-2", "-q:v", "3",
           out_path, "-y"]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def build_contact_sheet(shots, thumb_w=320, thumb_h=134, pad=6, bg=(20,20,22)):
    """把每个镜头代表帧拼成网格联系表(每页 COLS*ROWS 张)"""
    files = []
    for sh in shots:
        p = os.path.join(FRAMES_DIR, f"shot_{sh['idx']:04d}.jpg")
        if os.path.exists(p):
            files.append((sh, p))
    if not files:
        return []
    per_page = COLS * ROWS
    pages = []
    for pi in range(0, len(files), per_page):
        chunk = files[pi:pi+per_page]
        W = COLS*thumb_w + (COLS+1)*pad
        H = ROWS*thumb_h + (ROWS+1)*pad
        from PIL import Image, ImageDraw, ImageFont
        sheet = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.truetype("arial.ttf", 13)
        except Exception:
            font = ImageFont.load_default()
        for j, (sh, p) in enumerate(chunk):
            r = j // COLS; c = j % COLS
            x = pad + c*(thumb_w+pad); y = pad + r*(thumb_h+pad)
            im = Image.open(p).convert("RGB")
            im = im.resize((thumb_w, thumb_h))
            sheet.paste(im, (x, y))
            label = f"#{sh['idx']:03d} {fmt(sh['start'])}"
            d.text((x+2, y+2), label, fill=(255,210,0), font=font)
            if sh["dur"] < MIN_SHOT:
                d.text((x+2, y+thumb_h-16), "SHORT", fill=(255,80,80), font=font)
        out = os.path.join(SHEET_DIR, f"contact_{pi//per_page+1:02d}.jpg")
        sheet.save(out, quality=85)
        pages.append(out)
    return pages

def main():
    # 读取视频时长
    dur = 30*60 + 8.19
    try:
        out = subprocess.run([FF, "-hide_banner", "-i", IN],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        m = re.search(r"Duration: (\d+):(\d+):([0-9.]+)", out.stderr)
        if m:
            h, mi, se = map(float, m.groups())
            dur = h*3600 + mi*60 + se
    except Exception:
        pass
    print(f"[info] duration = {fmt(dur)}")

    shots = parse_shots(LOG, dur)
    print(f"[info] detected shots = {len(shots)}")
    # 统计短镜头
    short = [s for s in shots if s["dur"] < MIN_SHOT]
    print(f"[info] short(<{MIN_SHOT}s) shots = {len(short)}")

    # 抽取代表帧(每个镜头中点)
    for i, sh in enumerate(shots, 1):
        mid = sh["start"] + sh["dur"]/2.0
        outp = os.path.join(FRAMES_DIR, f"shot_{sh['idx']:04d}.jpg")
        extract_frame(mid, outp)
        if i % 50 == 0:
            print(f"  extracted {i}/{len(shots)}")

    # 写镜头表
    for sh in shots:
        sh["start_fmt"] = fmt(sh["start"])
        sh["end_fmt"] = fmt(sh["end"])
    with open(SHOTS_JSON, "w", encoding="utf-8") as f:
        json.dump({"duration": dur, "count": len(shots), "shots": shots},
                  f, ensure_ascii=False, indent=2)
    print(f"[info] wrote {SHOTS_JSON}")

    # 联系表
    pages = build_contact_sheet(shots)
    print(f"[info] contact sheets = {len(pages)} -> {pages}")

if __name__ == "__main__":
    main()
