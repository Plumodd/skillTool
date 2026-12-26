#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
9 个目标区间的高精度重切与子镜头运镜复检
  1) 对每段单独以 15fps / 480x200 抽帧（含前后各 0.5s 上下文）
  2) 逐帧差异：灰度 MAD + 直方图 Bhattacharyya + 结构相关 -> 检测硬切 / 叠化 / 淡变
  3) 拆成真实子镜头，逐段做背景掩膜光流 + SIFT/ORB 首尾匹配
  4) 输出 focus/recut.json、每段切点时间轴图、每子镜头胶片带
"""
import os, json, math, subprocess, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import _env

BASE = _env.workdir()
FOCUS = os.path.join(BASE, "focus")
DEEP = os.path.join(FOCUS, "deep")
os.makedirs(DEEP, exist_ok=True)
IN = _env.input_video()
FF = _env.find_ffmpeg()
if not FF:
    print("[x] 未找到 ffmpeg：设置 IMAGEIO_FFMPEG_EXE，或将 ffmpeg 加入 PATH", file=sys.stderr)
    sys.exit(2)

SEL = [3, 8, 10, 37, 53, 124, 9, 24, 45]
FPS = 15
CTX = 0.5
AW, AH = 480, 200

orig = {s["idx"]: s for s in json.load(
    open(os.path.join(BASE, "shots", "shots.json"), encoding="utf-8"))["shots"]}


def font(sz):
    try:
        return ImageFont.truetype("arial.ttf", sz)
    except Exception:
        return ImageFont.load_default()


def tc(t):
    return f"{int(t)//60:02d}:{t%60:05.2f}"


def border_mask():
    m = np.zeros((AH, AW), np.uint8)
    m[:int(AH * .20), :] = 255
    m[int(AH * .82):, :] = 255
    m[:, :int(AW * .14)] = 255
    m[:, int(AW * .86):] = 255
    m[int(AH * .80):, int(AW * .16):int(AW * .84)] = 0
    return m


def full_mask():
    m = np.full((AH, AW), 255, np.uint8)
    m[int(AH * .80):, int(AW * .16):int(AW * .84)] = 0
    return m


BM, FM = border_mask(), full_mask()


def extract(idx, t0, dur):
    outdir = os.path.join(DEEP, f"{idx:03d}")
    os.makedirs(outdir, exist_ok=True)
    old = [f for f in os.listdir(outdir) if f.endswith(".jpg")]
    if len(old) < dur * FPS * 0.8:
        cmd = [FF, "-hide_banner", "-loglevel", "error", "-y",
               "-ss", f"{t0:.3f}", "-i", IN, "-t", f"{dur:.3f}",
               "-vf", f"fps={FPS},scale={AW}:{AH}", "-q:v", "5",
               os.path.join(outdir, "f_%05d.jpg")]
        subprocess.run(cmd, check=False)
    files = sorted([f for f in os.listdir(outdir) if f.endswith(".jpg")])
    return outdir, files


def diff_metrics(a, b):
    sa = cv2.resize(a, (120, 50)).astype(np.float32)
    sb = cv2.resize(b, (120, 50)).astype(np.float32)
    mad = float(np.mean(np.abs(sa - sb)))
    ha = cv2.calcHist([a], [0], None, [32], [0, 256]); cv2.normalize(ha, ha)
    hb = cv2.calcHist([b], [0], None, [32], [0, 256]); cv2.normalize(hb, hb)
    bhat = float(cv2.compareHist(ha, hb, cv2.HISTCMP_BHATTACHARYYA))
    corr = float(np.corrcoef(sa.ravel(), sb.ravel())[0, 1])
    return mad, bhat, corr


def flow(prev, cur):
    p0 = cv2.goodFeaturesToTrack(prev, maxCorners=260, qualityLevel=0.005,
                                 minDistance=5, blockSize=7, mask=BM)
    if p0 is None or len(p0) < 6:
        return None
    p1, st, _ = cv2.calcOpticalFlowPyrLK(prev, cur, p0, None, winSize=(17, 17),
                                         maxLevel=3,
                                         criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, .01))
    if st is None or int(st.sum()) < 6:
        return None
    g0, g1 = p0[st.ravel() == 1], p1[st.ravel() == 1]
    M, inl = cv2.estimateAffinePartial2D(g0, g1, method=cv2.RANSAC,
                                         ransacReprojThreshold=1.2, maxIters=500)
    if M is None:
        return None
    a, b, tx = M[0, 0], M[1, 0], M[0, 2]
    ty = M[1, 2]
    return dict(dx=float(tx), dy=float(ty), scale=float(math.hypot(a, b)),
                rot=float(math.degrees(math.atan2(b, a))),
                inlier=float(inl.sum()) / len(g0))


def global_match(g0, g1):
    best = None
    try:
        sift = cv2.SIFT_create(nfeatures=1800, contrastThreshold=.015)
        k0, d0 = sift.detectAndCompute(g0, FM)
        k1, d1 = sift.detectAndCompute(g1, FM)
        if d0 is not None and d1 is not None and len(k0) > 8 and len(k1) > 8:
            kn = cv2.BFMatcher(cv2.NORM_L2).knnMatch(d0, d1, k=2)
            good = [m for m, n in kn if m.distance < .72 * n.distance]
            if len(good) >= 8:
                src = np.float32([k0[m.queryIdx].pt for m in good])
                dst = np.float32([k1[m.trainIdx].pt for m in good])
                M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC,
                                                     ransacReprojThreshold=2.0, maxIters=1500)
                if M is not None:
                    a, b, tx = M[0, 0], M[1, 0], M[0, 2]
                    ty = M[1, 2]
                    best = dict(det="SIFT", matches=len(good), inliers=int(inl.sum()),
                                ratio=round(float(inl.sum()) / len(good), 3),
                                scale=round(float(math.hypot(a, b)), 4),
                                rot=round(float(math.degrees(math.atan2(b, a))), 2),
                                dx=round(float(tx), 1), dy=round(float(ty), 1))
    except Exception:
        pass
    return best


def timeline_image(idx, t0, frames, scores, cuts, names):
    """切点时间轴：上为分数曲线，下为每 ~0.5s 一格缩略图"""
    n = len(frames)
    step = max(1, int(FPS * .5))
    ks = list(range(0, n, step))
    TW, TH, PAD, LBL = 150, 63, 4, 14
    cols = min(12, len(ks))
    rows = math.ceil(len(ks) / cols)
    W = cols * (TW + PAD) + PAD
    H = 150 + rows * (TH + LBL + PAD) + PAD
    im = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(im)
    f = font(11)
    d.text((8, 4), f"#{idx:03d}  15fps cut-detection timeline   t0={tc(t0)}   cuts={len(cuts)}",
           fill=(235, 237, 242), font=font(14))
    x0, x1, y0, y1 = 10, W - 10, 30, 140
    s = np.asarray(scores, float)
    hi = max(float(s.max()), 1.0)
    pts = [(x0 + (x1 - x0) * i / max(n - 1, 1), y1 - (y1 - y0) * v / hi)
           for i, v in enumerate(s)]
    if len(pts) > 1:
        d.line(pts, fill=(92, 200, 255), width=2)
    for c in cuts:
        x = x0 + (x1 - x0) * c / max(n - 1, 1)
        d.line([(x, y0 - 6), (x, y1)], fill=(240, 90, 80), width=2)
        d.text((x + 2, y0 - 16), f"{tc(t0 + c/FPS)}", fill=(255, 140, 120), font=f)
    d.line([(x0, y1), (x1, y1)], fill=(70, 78, 92), width=1)
    for j, k in enumerate(ks):
        r, c = divmod(j, cols)
        x = PAD + c * (TW + PAD)
        y = 150 + PAD + r * (TH + LBL + PAD)
        rgb = cv2.cvtColor(frames[k], cv2.COLOR_BGR2RGB)
        im.paste(Image.fromarray(rgb).resize((TW, TH)), (x, y + LBL))
        d.text((x + 1, y), f"{tc(t0 + k/FPS)}", fill=(245, 197, 24), font=f)
    im.save(os.path.join(FOCUS, f"cuts_{idx:03d}.png"))


def sub_film(idx, j, frames, t0, a, b):
    n = b - a
    N = min(8, max(3, n))
    ks = np.linspace(a, b - 1, N).astype(int).tolist() if n > 1 else [a]
    TW, TH, PAD, LBL = 300, 125, 6, 18
    cols = 4
    rows = math.ceil(len(ks) / cols)
    im = Image.new("RGB", (cols * (TW + PAD) + PAD, rows * (TH + LBL + PAD) + PAD + 24),
                   (16, 18, 24))
    d = ImageDraw.Draw(im)
    f = font(12)
    d.text((8, 4), f"#{idx:03d} SUB-SHOT {j}   {tc(t0 + a/FPS)} - {tc(t0 + b/FPS)}   ({n} frames @15fps)",
           fill=(120, 220, 255), font=font(14))
    for i, k in enumerate(ks):
        r, c = divmod(i, cols)
        x = PAD + c * (TW + PAD)
        y = 24 + PAD + r * (TH + LBL + PAD)
        d.text((x + 2, y), f"[{i+1}] {tc(t0 + k/FPS)}", fill=(245, 197, 24), font=f)
        rgb = cv2.cvtColor(frames[k], cv2.COLOR_BGR2RGB)
        im.paste(Image.fromarray(rgb).resize((TW, TH)), (x, y + LBL))
    im.save(os.path.join(FOCUS, f"sub_{idx:03d}_{j}.png"))


def analyse_sub(frames, t0, a, b):
    seg = frames[a:b]
    if len(seg) < 4:
        return dict(n=len(seg), note="too short")
    dx, dy, sc, rot, inl, mag = [], [], [], [], [], []
    for i in range(1, len(seg)):
        r = flow(cv2.cvtColor(seg[i - 1], cv2.COLOR_BGR2GRAY),
                 cv2.cvtColor(seg[i], cv2.COLOR_BGR2GRAY))
        if r is None:
            continue
        dx.append(r["dx"]); dy.append(r["dy"]); sc.append(math.log(max(r["scale"], .5)))
        rot.append(r["rot"]); inl.append(r["inlier"]); mag.append(math.hypot(r["dx"], r["dy"]))
    if len(dx) < 3:
        return dict(n=len(seg), note="features insufficient")
    dx, dy, sc, rot, inl, mag = (np.array(x) for x in (dx, dy, sc, rot, inl, mag))
    netx, nety = float(dx.sum()), float(dy.sum())
    path = float(mag.sum())
    g0 = cv2.cvtColor(seg[0], cv2.COLOR_BGR2GRAY)
    g1 = cv2.cvtColor(seg[-1], cv2.COLOR_BGR2GRAY)
    return dict(n=len(seg),
                ppx=round(float(np.median(mag)), 3),
                med_dx=round(float(np.median(dx)), 3),
                med_dy=round(float(np.median(dy)), 3),
                scale=round(float(np.exp(np.median(sc))), 5),
                cum_scale=round(float(np.exp(sc.sum())), 4),
                rot=round(float(np.median(rot)), 3),
                net_dx=round(netx, 1), net_dy=round(nety, 1),
                consistency=round(math.hypot(netx, nety) / max(path, 1e-6), 3),
                jitter=round(float((np.median(np.abs(np.diff(dx))) +
                                    np.median(np.abs(np.diff(dy)))) / 2), 3),
                inlier=round(float(inl.mean()), 3),
                global_match=global_match(g0, g1))


def main():
    result = {}
    for idx in SEL:
        o = orig[idx]
        t0 = max(0.0, o["start"] - CTX)
        dur = o["dur"] + 2 * CTX
        outdir, files = extract(idx, t0, dur)
        frames = [cv2.imread(os.path.join(outdir, f)) for f in files]
        frames = [f for f in frames if f is not None]
        n = len(frames)
        grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
        scores, mads, bhats, corrs, lums = [0.0], [0.0], [0.0], [1.0], [float(grays[0].mean())]
        for i in range(1, n):
            mad, bh, co = diff_metrics(grays[i - 1], grays[i])
            mads.append(mad); bhats.append(bh); corrs.append(co)
            lums.append(float(grays[i].mean()))
            scores.append(mad / 10.0 + bh * 4.0 + max(0.0, .90 - co) * 5.0)
        s = np.asarray(scores)
        base = float(np.median(s[1:]))
        # 硬切：分数突高 且 (直方图变化 或 结构不相关)
        cand = []
        for i in range(2, n - 1):
            if (s[i] > max(2.2 * base, 1.15) and
                    (bhats[i] > .12 or corrs[i] < .78 or mads[i] > 18)):
                cand.append(i)
        cuts, last = [], -99
        for c in cand:
            if c - last >= max(3, int(FPS * .25)):
                cuts.append(c); last = c
            elif s[c] > s[last]:
                cuts[-1] = c; last = c
        # 渐变/叠化提示：连续高分区间
        dissolve = []
        run = []
        for i in range(1, n):
            if base * 1.35 < s[i] < max(2.2 * base, 1.15) and mads[i] > 6:
                run.append(i)
            else:
                if len(run) >= 5:
                    dissolve.append((run[0], run[-1]))
                run = []
        if len(run) >= 5:
            dissolve.append((run[0], run[-1]))

        bounds = [0] + cuts + [n]
        subs = []
        for j in range(len(bounds) - 1):
            a, b = bounds[j], bounds[j + 1]
            if b - a < 3:
                continue
            ts, te = t0 + a / FPS, t0 + b / FPS
            m = analyse_sub(frames, t0, a, b)
            subs.append(dict(j=len(subs) + 1, a=a, b=b, start=round(ts, 3), end=round(te, 3),
                             dur=round(te - ts, 3), tc=tc(ts), tc_end=tc(te),
                             in_orig=bool(te > o["start"] and ts < o["end"]),
                             contains_rep=bool(ts <= (o["start"] + o["dur"] / 2) <= te),
                             lum0=round(float(grays[a].mean()), 1),
                             lum1=round(float(grays[b - 1].mean()), 1),
                             motion=m))
            sub_film(idx, len(subs), frames, t0, a, b)
        timeline_image(idx, t0, frames, scores, cuts, files)
        result[idx] = dict(orig=dict(start=o["start"], end=o["end"], dur=o["dur"], tc=o["start_fmt"]),
                           t0=t0, dur=dur, nframes=n,
                           baseline=round(base, 3),
                           cuts=[dict(frame=c, t=round(t0 + c / FPS, 3), tc=tc(t0 + c / FPS),
                                      score=round(float(s[c]), 2), mad=round(mads[c], 1),
                                      bhat=round(bhats[c], 3), corr=round(corrs[c], 3)) for c in cuts],
                           dissolve=[dict(t0=round(t0 + a / FPS, 2), t1=round(t0 + b / FPS, 2)) for a, b in dissolve],
                           subs=subs)
        print(f"\n===== #{idx:03d} orig {o['start_fmt']} dur={o['dur']:.2f}s | 15fps frames={n} base={base:.2f} =====")
        print(f"  CUTS ({len(cuts)}): " + ", ".join(f"{tc(t0+c/FPS)}(s={s[c]:.1f},mad={mads[c]:.0f},b={bhats[c]:.2f},r={corrs[c]:.2f})" for c in cuts))
        print(f"  DISSOLVE: {[(round(t0+a/FPS,1), round(t0+b/FPS,1)) for a,b in dissolve]}")
        for sub in subs:
            m = sub["motion"]
            tag = " <<< REP" if sub["contains_rep"] else ""
            star = "*" if sub["in_orig"] else " "
            if "ppx" in m:
                gm = m.get("global_match") or {}
                print(f"  {star}S{sub['j']} {sub['tc']}-{sub['tc_end']} dur={sub['dur']:.2f} "
                      f"dx={m['med_dx']:+.2f} dy={m['med_dy']:+.2f} ppx={m['ppx']:.2f} "
                      f"sc={m['scale']:.4f} cum={m['cum_scale']:.3f} rot={m['rot']:+.2f} "
                      f"cons={m['consistency']:.2f} jit={m['jitter']:.2f} inl={m['inlier']:.2f} "
                      f"GM={gm.get('scale','-')}/{gm.get('inliers','-')}{tag}")
            else:
                print(f"  {star}S{sub['j']} {sub['tc']}-{sub['tc_end']} dur={sub['dur']:.2f} {m.get('note')}{tag}")

    with open(os.path.join(FOCUS, "recut.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("\nWROTE focus/recut.json")


if __name__ == "__main__":
    main()
