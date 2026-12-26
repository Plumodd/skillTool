#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
9 个目标镜头的「深度运镜复检」
与首轮自动分类的区别：
  A. 背景掩膜光流：只在画面外围边框取角点，排除中央人物动作与底部字幕，重估相机运动
  B. 首尾 ORB 全局匹配：直接测首帧->尾帧的净缩放/净平移/内点率（判推拉、判是否同一镜头）
  C. 亮度序列 + 帧差序列：识别淡入淡出、叠化、镜头内切换（这些会让自动标签失真）
  D. 分 4 段统计，输出逐段运镜证据
输出: focus/film_XXX.png, focus/pair_XXX.png, focus/curve_XXX.png, focus/data.json
"""
import os, json, math
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import _env

BASE = _env.workdir()
DENSE = os.path.join(BASE, "dense")
FOCUS = os.path.join(BASE, "focus")
os.makedirs(FOCUS, exist_ok=True)

SEL = [3, 8, 10, 37, 53, 124, 9, 24, 45]
FPS = 3
AW, AH = 480, 200          # 分析用分辨率
SCALE_TO_160 = 160.0 / AW  # 换算到首轮报告的 160 宽尺度

orig = json.load(open(os.path.join(BASE, "shots", "shots.json"), encoding="utf-8"))["shots"]
refined = json.load(open(os.path.join(BASE, "shots", "shots_refined.json"), encoding="utf-8"))["shots"]
mot = json.load(open(os.path.join(BASE, "motion", "shots_motion.json"), encoding="utf-8"))["shots"]
fm = json.load(open(os.path.join(BASE, "motion", "frame_motion.json"), encoding="utf-8"))["frames"]
orig_by_idx = {s["idx"]: s for s in orig}
mot_by_idx = {s["idx"]: s for s in mot}


def font(sz):
    try:
        return ImageFont.truetype("arial.ttf", sz)
    except Exception:
        return ImageFont.load_default()


def fmt(t):
    return f"{int(t)//60:02d}:{t%60:05.2f}"


def refined_shot(o):
    hits = [r for r in refined if r["start"] <= o["start"] < r["end"]]
    return hits[0] if hits else o


def auto_row(sh):
    hits = [r for r in mot if abs(r["start"] - sh["start"]) < 0.01]
    return hits[0] if hits else None


def load_frames(sh):
    k0 = max(0, int(math.floor(sh["start"] * FPS)))
    k1 = int(math.ceil(sh["end"] * FPS))
    out = []
    for k in range(k0, k1 + 1):
        p = os.path.join(DENSE, f"d_{k:05d}.jpg")
        im = cv2.imread(p)
        if im is None:
            continue
        g = cv2.cvtColor(cv2.resize(im, (AW, AH)), cv2.COLOR_BGR2GRAY)
        out.append(dict(k=k, t=k / float(FPS), bgr=cv2.resize(im, (AW, AH)), gray=g,
                        mean=float(g.mean())))
    return out


def border_mask():
    """只保留外围背景带，剔除中央人物区与底部字幕区"""
    m = np.zeros((AH, AW), np.uint8)
    m[:int(AH * 0.20), :] = 255
    m[int(AH * 0.82):, :] = 255
    m[:, :int(AW * 0.14)] = 255
    m[:, int(AW * 0.86):] = 255
    m[int(AH * 0.80):, int(AW * 0.16):int(AW * 0.84)] = 0   # 字幕带
    return m


def full_mask():
    """全图，仅剔除字幕带"""
    m = np.full((AH, AW), 255, np.uint8)
    m[int(AH * 0.80):, int(AW * 0.16):int(AW * 0.84)] = 0
    return m


BMASK = border_mask()
FMASK = full_mask()


def flow(prev, cur, mask):
    p0 = cv2.goodFeaturesToTrack(prev, maxCorners=260, qualityLevel=0.005,
                                 minDistance=5, blockSize=7, mask=mask)
    if p0 is None or len(p0) < 6:
        return None
    p1, st, err = cv2.calcOpticalFlowPyrLK(prev, cur, p0, None,
                                           winSize=(17, 17), maxLevel=3,
                                           criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    if st is None or int(st.sum()) < 6:
        return None
    a0 = p0[st.ravel() == 1]
    a1 = p1[st.ravel() == 1]
    M, inl = cv2.estimateAffinePartial2D(a0, a1, method=cv2.RANSAC,
                                         ransacReprojThreshold=1.5, maxIters=500,
                                         confidence=0.99, refineIters=10)
    if M is None:
        return None
    a, b, tx = M[0, 0], M[1, 0], M[0, 2]
    ty = M[1, 2]
    ratio = float(inl.sum()) / len(a0)
    return dict(dx=float(tx), dy=float(ty), scale=float(math.hypot(a, b)),
                rot=float(math.degrees(math.atan2(b, a))), inlier=ratio,
                n=int(len(a0)), nin=int(inl.sum()))


def _fit(k0, k1, good):
    src = np.float32([k0[m.queryIdx].pt for m in good])
    dst = np.float32([k1[m.trainIdx].pt for m in good])
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC,
                                         ransacReprojThreshold=2.5, maxIters=2000,
                                         confidence=0.995)
    if M is None:
        return None
    a, b, tx = M[0, 0], M[1, 0], M[0, 2]
    ty = M[1, 2]
    return dict(matches=len(good), inliers=int(inl.sum()),
                inlier_ratio=round(float(inl.sum()) / len(good), 3),
                scale=round(float(math.hypot(a, b)), 5),
                rot=round(float(math.degrees(math.atan2(b, a))), 3),
                dx=round(float(tx), 2), dy=round(float(ty), 2))


def match_global(g0, g1):
    """双匹配器：ORB + SIFT，取内点数更多者；内点<8 视为不可靠"""
    cands = []
    orb = cv2.ORB_create(nfeatures=3000, scaleFactor=1.2, nlevels=8,
                         edgeThreshold=12, fastThreshold=8)
    k0, d0 = orb.detectAndCompute(g0, FMASK)
    k1, d1 = orb.detectAndCompute(g1, FMASK)
    if d0 is not None and d1 is not None and len(k0) > 10 and len(k1) > 10:
        kn = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(d0, d1, k=2)
        good = [m for m, n in kn if m.distance < 0.75 * n.distance]
        if len(good) >= 8:
            r = _fit(k0, k1, good)
            if r:
                r["detector"] = "ORB"; cands.append(r)
    try:
        sift = cv2.SIFT_create(nfeatures=2200, contrastThreshold=0.015, edgeThreshold=14)
        s0, e0 = sift.detectAndCompute(g0, FMASK)
        s1, e1 = sift.detectAndCompute(g1, FMASK)
        if e0 is not None and e1 is not None and len(s0) > 10 and len(s1) > 10:
            kn = cv2.BFMatcher(cv2.NORM_L2).knnMatch(e0, e1, k=2)
            good = [m for m, n in kn if m.distance < 0.72 * n.distance]
            if len(good) >= 8:
                r = _fit(s0, s1, good)
                if r:
                    r["detector"] = "SIFT"; cands.append(r)
    except Exception:
        pass
    if not cands:
        return dict(ok=False, reason="no reliable feature match")
    best = max(cands, key=lambda r: r["inliers"])
    best["ok"] = best["inliers"] >= 8 and best["inlier_ratio"] >= 0.20
    best["alternatives"] = [{kk: c[kk] for kk in ("detector", "matches", "inliers", "scale")}
                            for c in cands if c is not best]
    return best


def film_image(frames, idx, tc):
    """高密度胶片带：最多 16 帧，2 行"""
    n = len(frames)
    N = min(16, n)
    if N < 1:
        return
    ks = np.linspace(0, n - 1, N).astype(int).tolist() if n > 1 else [0]
    cols = 8
    rows = math.ceil(len(ks) / cols)
    TW, TH, PAD, LBL = 300, 125, 6, 18
    W = cols * TW + (cols + 1) * PAD
    H = rows * (TH + LBL + PAD) + PAD
    im = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(im)
    f = font(12)
    for i, k in enumerate(ks):
        r, c = divmod(i, cols)
        x = PAD + c * (TW + PAD)
        y = PAD + r * (TH + LBL + PAD)
        d.text((x + 2, y), f"[{i+1:02d}] t={frames[k]['t']:07.2f}s  k={frames[k]['k']}",
               fill=(245, 197, 24), font=f)
        rgb = cv2.cvtColor(frames[k]["bgr"], cv2.COLOR_BGR2RGB)
        im.paste(Image.fromarray(rgb).resize((TW, TH)), (x, y + LBL))
    im.save(os.path.join(FOCUS, f"film_{idx:03d}.png"))


def pair_image(frames, idx):
    """首 / 1-3 / 2-3 / 尾 四格对比"""
    n = len(frames)
    if n < 2:
        return
    ks = sorted(set([0, (n - 1) // 3, 2 * (n - 1) // 3, n - 1]))
    TW, TH, PAD, LBL = 600, 250, 8, 22
    W, H = 2 * TW + 3 * PAD, 2 * (TH + LBL) + 3 * PAD
    im = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(im)
    f = font(14)
    for i, k in enumerate(ks):
        r, c = divmod(i, 2)
        x = PAD + c * (TW + PAD)
        y = PAD + r * (TH + LBL + PAD)
        tag = ["START", "1/3", "2/3", "END"][i] if len(ks) == 4 else f"F{i}"
        d.text((x + 3, y), f"{tag}   t={frames[k]['t']:07.2f}s", fill=(120, 220, 255), font=f)
        rgb = cv2.cvtColor(frames[k]["bgr"], cv2.COLOR_BGR2RGB)
        im.paste(Image.fromarray(rgb).resize((TW, TH)), (x, y + LBL))
    im.save(os.path.join(FOCUS, f"pair_{idx:03d}.png"))


def curve_image(idx, tc, ts, dx, dy, mag, ls, mad, lum):
    W, H = 1040, 660
    im = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(im)
    f = font(12)
    d.text((10, 6), f"SHOT #{idx:03d}  {tc}   background-masked motion / ORB / luminance",
           fill=(235, 237, 242), font=font(15))
    panels = [
        ("|v|  per-frame bg displacement (px @480w)", mag, (92, 200, 255), None),
        ("dx  (content shift; +right = camera left)", dx, (245, 197, 24), 0.0),
        ("dy  (content shift; +down = camera up)", dy, (170, 230, 140), 0.0),
        ("cumulative log(scale)  bg flow  (>0 push / <0 pull)", ls, (224, 130, 90), 0.0),
        ("frame MAD (spike = cut / dissolve)", mad, (220, 120, 220), None),
        ("mean luminance (fade in/out)", lum, (240, 240, 240), None),
    ]
    ph = 100
    for j, (title, vals, col, base) in enumerate(panels):
        y0 = 34 + j * ph
        yy0, yy1 = y0 + 20, y0 + ph - 16
        x0, x1 = 56, W - 14
        d.text((10, y0 + 2), title, fill=(180, 188, 200), font=f)
        for q in range(3):
            y = yy0 + (yy1 - yy0) * q / 2
            d.line([(x0, y), (x1, y)], fill=(44, 50, 62), width=1)
        v = np.asarray(vals, float)
        v = np.nan_to_num(v, nan=0.0, posinf=0.0, neginf=0.0)
        lo, hi = float(v.min()), float(v.max())
        if base is not None:
            lo, hi = min(lo, base), max(hi, base)
        if hi - lo < 1e-6:
            hi = lo + 1e-6
        pad = (hi - lo) * 0.12
        lo -= pad; hi += pad
        t = np.asarray(ts, float)
        ta, tb = float(t.min()), max(float(t.max()), float(t.min()) + 1e-6)
        pts = []
        for tv, vv in zip(t, v):
            xx = x0 + (x1 - x0) * (tv - ta) / (tb - ta)
            yy = yy1 - (yy1 - yy0) * (vv - lo) / (hi - lo)
            pts.append((xx, yy))
        if len(pts) > 1:
            d.line(pts, fill=col, width=2)
        if base is not None:
            yy = yy1 - (yy1 - yy0) * (base - lo) / (hi - lo)
            d.line([(x0, yy), (x1, yy)], fill=(120, 130, 145), width=1)
        d.text((4, yy0 - 4), f"{hi:.2f}", fill=(140, 148, 162), font=f)
        d.text((4, yy1 - 8), f"{lo:.2f}", fill=(140, 148, 162), font=f)
    im.save(os.path.join(FOCUS, f"curve_{idx:03d}.png"))


def seg_stats(ts, dx, dy, sc, rot, mag, inl, mad, nseg=4):
    if len(ts) < 4:
        nseg = max(1, min(2, len(ts) // 2))
    edges = np.linspace(0, len(ts), nseg + 1).astype(int)
    out = []
    for i in range(nseg):
        a, b = edges[i], edges[i + 1]
        if b <= a:
            continue
        s = slice(a, b)
        out.append(dict(seg=i + 1, t0=round(float(ts[a]), 2), t1=round(float(ts[min(b, len(ts)-1)]), 2),
                        n=int(b - a),
                        med_dx=round(float(np.median(dx[s])), 3),
                        med_dy=round(float(np.median(dy[s])), 3),
                        ppx=round(float(np.median(mag[s])), 3),
                        scale=round(float(np.exp(np.median(sc[s]))), 5),
                        rot=round(float(np.median(rot[s])), 3),
                        inlier=round(float(np.mean(inl[s])), 3),
                        mad=round(float(np.median(mad[s])), 2),
                        jitter=round(float((np.median(np.abs(np.diff(dx[s]))) +
                                            np.median(np.abs(np.diff(dy[s])))) / 2), 3) if b - a > 2 else 0.0))
    return out


def main():
    data = {}
    for idx in SEL:
        o = orig_by_idx[idx]
        sh = refined_shot(o)
        ar = auto_row(sh)
        frames = load_frames(sh)
        if len(frames) < 2:
            print(f"#{idx:03d} too few frames"); continue
        ts, dx, dy, sc, rot, mag, inl, mad, lum = [], [], [], [], [], [], [], [], []
        for i in range(1, len(frames)):
            p, c = frames[i - 1], frames[i]
            r = flow(p["gray"], c["gray"], BMASK)
            md = float(np.mean(np.abs(p["gray"].astype(np.int16) - c["gray"].astype(np.int16))))
            ts.append(c["t"])
            mad.append(md); lum.append(c["mean"])
            if r is None:
                dx.append(0.0); dy.append(0.0); sc.append(0.0); rot.append(0.0)
                mag.append(0.0); inl.append(0.0)
            else:
                dx.append(r["dx"]); dy.append(r["dy"])
                sc.append(math.log(max(r["scale"], 0.5)))
                rot.append(r["rot"]); mag.append(math.hypot(r["dx"], r["dy"]))
                inl.append(r["inlier"])
        dx, dy, mag = np.array(dx), np.array(dy), np.array(mag)
        sc, rot, inl, mad, lum = (np.array(x) for x in (sc, rot, inl, mad, lum))
        cum = np.cumsum(sc)

        # ORB 首尾 + 分段
        n = len(frames)
        picks = sorted(set([0, n // 3, 2 * n // 3, n - 1]))
        orb_pairs = {}
        for a, b in [(0, n - 1), (0, n // 2), (n // 2, n - 1)]:
            if b > a:
                orb_pairs[f"{a}->{b}"] = match_global(frames[a]["gray"], frames[b]["gray"])

        segs = seg_stats(ts, dx, dy, sc, rot, mag, inl, mad)
        spikes = [(round(ts[i], 2), round(float(mad[i]), 1)) for i in range(len(mad)) if mad[i] > np.median(mad) * 3 + 8]
        net_dx, net_dy = float(dx.sum()), float(dy.sum())
        path = float(mag.sum())
        rec = dict(
            idx=idx, orig=dict(start=o["start"], end=o["end"], dur=o["dur"], tc=o["start_fmt"]),
            analysis=dict(start=sh["start"], end=sh["end"], dur=sh["dur"], tc=sh["start_fmt"]),
            auto=dict(label=ar["label"], direction=ar["direction"], confidence=ar["confidence"],
                      caveat=ar["caveat"], metrics=ar["metrics"]) if ar else None,
            nframes=len(frames), t0=frames[0]["t"], t1=frames[-1]["t"],
            bg=dict(med_dx=round(float(np.median(dx)), 3), med_dy=round(float(np.median(dy)), 3),
                    ppx=round(float(np.median(mag)), 3), ppx160=round(float(np.median(mag)) * SCALE_TO_160, 3),
                    scale=round(float(np.exp(np.median(sc))), 5),
                    cum_scale=round(float(np.exp(cum[-1])), 4),
                    net_dx=round(net_dx, 2), net_dy=round(net_dy, 2), path=round(path, 2),
                    consistency=round(math.hypot(net_dx, net_dy) / max(path, 1e-6), 3),
                    jitter=round(float((np.median(np.abs(np.diff(dx))) + np.median(np.abs(np.diff(dy)))) / 2), 3),
                    inlier=round(float(inl.mean()), 3),
                    mad_med=round(float(np.median(mad)), 2), mad_max=round(float(mad.max()), 2),
                    lum_first=round(frames[0]["mean"], 1), lum_last=round(frames[-1]["mean"], 1),
                    lum_min=round(float(lum.min()), 1), lum_max=round(float(lum.max()), 1)),
            orb=orb_pairs, segments=segs, spikes=spikes[:12],
        )
        data[idx] = rec
        film_image(frames, idx, sh["start_fmt"])
        pair_image(frames, idx)
        curve_image(idx, sh["start_fmt"], ts, dx.tolist(), dy.tolist(), mag.tolist(),
                    cum.tolist(), mad.tolist(), lum.tolist())

        print(f"\n===== #{idx:03d}  {sh['start_fmt']}  dur={sh['dur']:.2f}s  frames={len(frames)} =====")
        print(f"  AUTO : {ar['label'] if ar else '-'} | dir={ar['direction'] if ar else '-'} | conf={ar['confidence'] if ar else '-'}")
        print(f"  BG   : med_dx={rec['bg']['med_dx']:+.2f} med_dy={rec['bg']['med_dy']:+.2f} "
              f"ppx={rec['bg']['ppx']:.2f}(160w {rec['bg']['ppx160']:.2f}) "
              f"scale={rec['bg']['scale']:.4f}x cum={rec['bg']['cum_scale']:.3f}x "
              f"net=({net_dx:+.1f},{net_dy:+.1f}) cons={rec['bg']['consistency']:.2f} "
              f"jit={rec['bg']['jitter']:.2f} inl={rec['bg']['inlier']:.2f}")
        print(f"  LUM  : {frames[0]['mean']:.0f} -> {frames[-1]['mean']:.0f}  (min {lum.min():.0f} / max {lum.max():.0f})  MAD med={np.median(mad):.1f} max={mad.max():.1f}")
        print(f"  MATCH: {json.dumps(orb_pairs, ensure_ascii=False)}")
        print(f"  SPIKES: {spikes[:8]}")
        for s in segs:
            print(f"    seg{s['seg']} {s['t0']:.2f}-{s['t1']:.2f} n={s['n']:2d} dx={s['med_dx']:+.2f} dy={s['med_dy']:+.2f} "
                  f"ppx={s['ppx']:.2f} sc={s['scale']:.4f} rot={s['rot']:+.2f} inl={s['inlier']:.2f} mad={s['mad']:.1f} jit={s['jitter']:.2f}")

    with open(os.path.join(FOCUS, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("\nWROTE focus/data.json + images")


if __name__ == "__main__":
    main()
