#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
密集抽帧 + 实时帧间全局运动估计
一次 ffmpeg 解码，split 两路：
  [d] fps=3, scale=960:400 -> 可见序列帧 jpg（约 5425 张）
  [m] fps=6, scale=160:66, gray -> rawvideo 经 stdout 送入本脚本实时分析
逐帧用 OpenCV 光流 + RANSAC 相似变换估计：dx, dy, scale, rotation, inlier, MAD
输出: dense/d_%05d.jpg, motion/frame_motion.json
"""
import os, sys, json, subprocess, math, time
import numpy as np
import cv2
import _env

BASE = _env.workdir()
IN   = _env.input_video()
FF   = _env.find_ffmpeg()
if not FF:
    print("[x] 未找到 ffmpeg：设置 IMAGEIO_FFMPEG_EXE，或将 ffmpeg 加入 PATH", file=sys.stderr)
    sys.exit(2)
DENSE_DIR = os.path.join(BASE, "dense")
MOTION_DIR = os.path.join(BASE, "motion")
os.makedirs(DENSE_DIR, exist_ok=True)
os.makedirs(MOTION_DIR, exist_ok=True)

DENSE_FPS = 3
MOTION_FPS = 6
MW, MH = 160, 66          # 运动分析帧尺寸（必须与 ffmpeg scale 一致）
FSIZE = MW * MH

def read_exact(f, n):
    """从管道精确读满 n 字节"""
    buf = b""
    while len(buf) < n:
        chunk = f.read(n - len(buf))
        if not chunk:
            break
        buf += chunk
    return buf

def phase_translate(a, b):
    """相位相关估计平移（角点不足时的回退）"""
    A = np.fft.fft2(a.astype(np.float32))
    B = np.fft.fft2(b.astype(np.float32))
    R = A * np.conj(B)
    R /= (np.abs(R) + 1e-6)
    r = np.fft.ifft2(R).real
    dy, dx = np.unravel_index(np.argmax(r), r.shape)
    if dy > MH // 2: dy -= MH
    if dx > MW // 2: dx -= MW
    return float(dx), float(dy), float(r.max() / (r.mean() + 1e-6))

def estimate(prev, cur):
    """返回 dict(dx,dy,scale,rot,inlier,method)，画面内容位移"""
    mad = float(np.mean(np.abs(prev.astype(np.int16) - cur.astype(np.int16))))
    p0 = cv2.goodFeaturesToTrack(prev, maxCorners=140, qualityLevel=0.008,
                                 minDistance=4, blockSize=7, useHarrisDetector=False)
    if p0 is None or len(p0) < 6:
        dx, dy, pk = phase_translate(prev, cur)
        return dict(dx=dx, dy=dy, scale=1.0, rot=0.0, inlier=0.0,
                    method="phase", mad=mad, peak=pk)
    p1, st, err = cv2.calcOpticalFlowPyrLK(
        prev, cur, p0, None, winSize=(15, 15), maxLevel=2,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03))
    if st is None:
        dx, dy, pk = phase_translate(prev, cur)
        return dict(dx=dx, dy=dy, scale=1.0, rot=0.0, inlier=0.0,
                    method="phase", mad=mad, peak=pk)
    g0 = p0[st.ravel() == 1]
    g1 = p1[st.ravel() == 1]
    if len(g0) < 4:
        dx, dy, pk = phase_translate(prev, cur)
        return dict(dx=dx, dy=dy, scale=1.0, rot=0.0, inlier=0.0,
                    method="phase", mad=mad, peak=pk)
    M, inl = cv2.estimateAffinePartial2D(
        g0, g1, method=cv2.RANSAC, ransacReprojThreshold=1.5,
        maxIters=300, confidence=0.99, refineIters=10)
    if M is None:
        dx, dy, pk = phase_translate(prev, cur)
        return dict(dx=dx, dy=dy, scale=1.0, rot=0.0, inlier=0.0,
                    method="phase", mad=mad, peak=pk)
    a, bb, tx = M[0, 0], M[1, 0], M[0, 2]
    ty = M[1, 2]
    scale = math.hypot(a, bb)
    rot = math.degrees(math.atan2(bb, a))
    ratio = float(inl.sum()) / len(g0) if inl is not None else 0.0
    return dict(dx=float(tx), dy=float(ty), scale=float(scale),
                rot=float(rot), inlier=ratio, method="affine", mad=mad, peak=0.0)

def main():
    filt = ("[0:v]split=2[vd][vm];"
            "[vd]fps=3,scale=960:400,format=yuv420p[d];"
            "[vm]fps=6,scale=160:66,format=gray[m]")
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-y", "-i", IN,
           "-filter_complex", filt,
           "-map", "[d]", "-q:v", "5", "-start_number", "0",
           os.path.join(DENSE_DIR, "d_%05d.jpg"),
           "-map", "[m]", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    err_path = os.path.join(MOTION_DIR, "ffmpeg_dense.log")
    t0 = time.time()
    with open(err_path, "w") as ferr:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=ferr,
                             bufsize=1024 * 1024)
        prev = None
        rec = []
        n = 0
        while True:
            buf = read_exact(p.stdout, FSIZE)
            if len(buf) < FSIZE:
                break
            cur = np.frombuffer(buf, dtype=np.uint8).reshape(MH, MW)
            if prev is not None:
                r = estimate(prev, cur)
                r["t"] = round(n / float(MOTION_FPS), 4)
                rec.append(r)
            prev = cur
            n += 1
            if n % 1500 == 0:
                print(f"  motion frames {n}, t={n/MOTION_FPS:.1f}s, "
                      f"elapsed={time.time()-t0:.0f}s", flush=True)
        p.stdout.close()
        rc = p.wait()
    print(f"[info] ffmpeg rc={rc}, decoded motion frames={n}, "
          f"vectors={len(rec)}, elapsed={time.time()-t0:.0f}s", flush=True)

    out = os.path.join(MOTION_DIR, "frame_motion.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"motion_fps": MOTION_FPS, "dense_fps": DENSE_FPS,
                   "W": MW, "H": MH, "count": len(rec), "frames": rec}, f)
    print(f"[info] wrote {out}", flush=True)

    dense_cnt = len([x for x in os.listdir(DENSE_DIR) if x.endswith(".jpg")])
    print(f"[info] dense jpg count = {dense_cnt}", flush=True)
    # 快速统计
    arr_dx = np.array([r["dx"] for r in rec]); arr_dy = np.array([r["dy"] for r in rec])
    arr_s  = np.array([r["scale"] for r in rec]); arr_i = np.array([r["inlier"] for r in rec])
    print(f"[stat] |dx| mean={np.abs(arr_dx).mean():.3f} p90={np.percentile(np.abs(arr_dx),90):.3f} "
          f"|dy| mean={np.abs(arr_dy).mean():.3f} "
          f"scale mean={arr_s.mean():.4f} p05={np.percentile(arr_s,5):.4f} p95={np.percentile(arr_s,95):.4f} "
          f"inlier mean={arr_i.mean():.3f}", flush=True)
    print("[info] DONE", flush=True)

if __name__ == "__main__":
    main()
