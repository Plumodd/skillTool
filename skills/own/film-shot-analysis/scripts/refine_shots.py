#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
二次镜头边界检测：利用已落盘的密集序列帧(3fps)计算相邻帧差，
把暗场/叠化导致 scene detection 漏检的长镜头切开。
输出 shots/shots_refined.json（结构兼容 shots.json）
"""
import os, json, math
import numpy as np
import cv2
import _env

BASE = _env.workdir()
DENSE = os.path.join(BASE, "dense")
SHOTS = os.path.join(BASE, "shots")
FPS = 3

files = sorted([os.path.join(DENSE, x) for x in os.listdir(DENSE) if x.endswith(".jpg")])
print(f"[info] dense frames = {len(files)}", flush=True)

prev = None
diffs = []          # diffs[k] 对应第 k 帧与第 k-1 帧的差异，时间 t=k/FPS
for k, p in enumerate(files):
    im = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
    if im is None:
        diffs.append(0.0); continue
    im = cv2.resize(im, (96, 40), interpolation=cv2.INTER_AREA)
    if prev is None:
        diffs.append(0.0)
    else:
        d = float(np.mean(np.abs(im.astype(np.int16) - prev.astype(np.int16))))
        diffs.append(d)
    prev = im
    if k % 1500 == 0:
        print(f"  read {k}", flush=True)

d = np.array(diffs)
print(f"[stat] frame diff p50={np.percentile(d,50):.2f} p90={np.percentile(d,90):.2f} "
      f"p95={np.percentile(d,95):.2f} p98={np.percentile(d,98):.2f} "
      f"p99={np.percentile(d,99):.2f} max={d.max():.2f}", flush=True)

# 自适应阈值：全局 p97 与 中位数+4*MAD 取较大者
med = float(np.median(d))
mad = float(np.median(np.abs(d - med)))
thr = max(float(np.percentile(d, 97)), med + 5 * mad, 6.0)
print(f"[stat] med={med:.2f} MAD={mad:.2f} -> cut threshold={thr:.2f}", flush=True)

# 局部极大 + 非极大值抑制(±1s 内只保留最强)
cand = []
for i in range(2, len(d) - 2):
    if d[i] >= thr and d[i] >= d[i-1] and d[i] >= d[i+1] and d[i] >= d[i-2] and d[i] >= d[i+2]:
        cand.append((float(i) / FPS, float(d[i])))
cand.sort(key=lambda x: -x[1])
kept = []
for t, s in cand:
    if all(abs(t - u) > 1.0 for u, _ in kept):
        kept.append((t, s))
extra = sorted([t for t, _ in kept])
print(f"[info] extra cut candidates = {len(extra)}", flush=True)

shots = json.load(open(os.path.join(SHOTS, "shots.json"), encoding="utf-8"))
duration = shots["duration"]
orig_bounds = sorted(set([0.0] + [round(s["start"], 3) for s in shots["shots"]]))

# 合并边界，容差 0.5s（更信任帧差检测到的暗场切换）
TOL = 0.5
bounds = list(orig_bounds)
for t in extra:
    if not any(abs(t - b) < TOL for b in bounds):
        bounds.append(round(t, 3))
bounds = sorted(set([b for b in bounds if 0 <= b < duration]))

new_shots = []
for i, s in enumerate(bounds):
    e = bounds[i+1] if i+1 < len(bounds) else duration
    new_shots.append({"idx": i+1, "start": round(s, 3), "end": round(e, 3),
                      "dur": round(e - s, 3),
                      "start_fmt": f"{int(s//60):02d}:{s%60:06.3f}",
                      "end_fmt": f"{int(e//60):02d}:{e%60:06.3f}"})
out = {"duration": duration, "count": len(new_shots),
       "note": "原151个scene切换点 + 密集帧差二次检测补充暗场/叠化切换",
       "shots": new_shots}
with open(os.path.join(SHOTS, "shots_refined.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

durs = np.array([s["dur"] for s in new_shots])
print(f"[info] refined shots = {len(new_shots)} (orig 152, +{len(new_shots)-152})", flush=True)
print(f"[stat] dur median={np.median(durs):.2f} p90={np.percentile(durs,90):.2f} "
      f"max={durs.max():.2f}, >25s count={int((durs>25).sum())} (orig {int((np.array([s['dur'] for s in shots['shots']])>25).sum())})", flush=True)
print("[info] DONE", flush=True)
