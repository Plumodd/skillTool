#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按镜头聚合帧级运动矢量 -> 稳健运镜分类 -> filmstrip -> 曲线图
要点：
  * 使用 shots_refined.json（原152镜头 + 帧差二次检测补20个暗场切换）
  * 剔除镜头边界前后各2帧，避免跨镜头帧对产生虚假位移
  * 缩放减去全局中位数偏置
  * 全部采用中位数/稳健统计量，避免长镜头内未检出切换累积成虚假"推/拉"
  * 分类阈值由全片指标分位数校准（附绝对下限），属相对倾向判定
输入: motion/frame_motion.json, shots/shots_refined.json, dense/d_%05d.jpg
输出: motion/shots_motion.json, filmstrip/f_%03d.jpg, charts/*.png
"""
import os, json, math
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import _env

BASE = _env.workdir()
MOTION = os.path.join(BASE, "motion")
DENSE = os.path.join(BASE, "dense")
FILM = os.path.join(BASE, "filmstrip")
CHART = os.path.join(BASE, "charts")
for d in (FILM, CHART):
    os.makedirs(d, exist_ok=True)

DENSE_FPS = 3
MW = 160

def font(sz):
    try:
        return ImageFont.truetype("arial.ttf", sz)
    except Exception:
        return ImageFont.load_default()

def draw_line_chart(values, times, w, h, color, title, ylabel, baseline=None):
    img = Image.new("RGB", (w, h), (18, 20, 26))
    d = ImageDraw.Draw(img)
    f = font(11)
    d.text((8, 4), title, fill=(230, 232, 238), font=f)
    x0, y0, x1, y1 = 46, 26, w - 12, h - 22
    for i in range(5):
        yy = y0 + (y1 - y0) * i / 4
        d.line([(x0, yy), (x1, yy)], fill=(48, 54, 66), width=1)
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return img
    lo, hi = float(v.min()), float(v.max())
    if baseline is not None:
        lo, hi = min(lo, baseline), max(hi, baseline)
    if hi - lo < 1e-6:
        hi = lo + 1e-6
    pad = (hi - lo) * 0.08
    lo -= pad; hi += pad
    t = np.asarray(times, dtype=float)
    ta = float(t.min()); tb = max(float(t.max()), ta + 1e-6)
    pts = []
    for tv, vv in zip(t, values):
        if not np.isfinite(vv):
            continue
        xx = x0 + (x1 - x0) * (tv - ta) / (tb - ta)
        yy = y1 - (y1 - y0) * (vv - lo) / (hi - lo)
        pts.append((xx, yy))
    if len(pts) > 1:
        d.line(pts, fill=color, width=1)
    if baseline is not None:
        yy = y1 - (y1 - y0) * (baseline - lo) / (hi - lo)
        d.line([(x0, yy), (x1, yy)], fill=(120, 130, 145), width=1)
    d.text((4, y0 - 2), f"{hi:.2f}", fill=(150, 158, 172), font=f)
    d.text((4, y1 - 8), f"{lo:.2f}", fill=(150, 158, 172), font=f)
    d.text((8, h - 16), ylabel, fill=(150, 158, 172), font=f)
    return img

def make_filmstrip(shot, dense_files):
    s, e = shot["start"], shot["end"]
    k0 = int(math.floor(s * DENSE_FPS))
    k1 = min(int(math.ceil(e * DENSE_FPS)), len(dense_files) - 1)
    k0 = max(0, min(k0, len(dense_files) - 1))
    N = 8 if shot["dur"] > 20 else 6
    if k1 <= k0:
        ks = [k0]
    else:
        ks = np.linspace(k0, k1, min(N, k1 - k0 + 1)).astype(int).tolist()
    TW, TH, PAD = 240, 100, 5
    W = len(ks) * TW + (len(ks) + 1) * PAD
    H = TH + 2 * PAD + 18
    strip = Image.new("RGB", (W, H), (18, 20, 26))
    d = ImageDraw.Draw(strip)
    f = font(11)
    for i, k in enumerate(ks):
        try:
            im = Image.open(os.path.join(DENSE, dense_files[k])).convert("RGB").resize((TW, TH))
        except Exception:
            continue
        x = PAD + i * (TW + PAD)
        strip.paste(im, (x, PAD + 18))
        d.text((x + 2, PAD + 2), f"t={k/float(DENSE_FPS):06.1f}s", fill=(245, 197, 24), font=f)
    out = os.path.join(FILM, f"f_{shot['idx']:03d}.jpg")
    strip.save(out, quality=86)
    return len(ks)

def robust_metrics(vx, vy, vls, vr, vi, vmad, path_cap=None):
    n = len(vx)
    step = np.hypot(vx, vy)
    net_x, net_y = float(vx.sum()), float(vy.sum())
    path = float(step.sum())
    return dict(
        n=n,
        ppx=round(float(np.median(step)), 4),                 # 中位每帧位移
        med_dx=round(float(np.median(vx)), 4),                # 中位水平位移
        med_dy=round(float(np.median(vy)), 4),                # 中位垂直位移
        scale_med=round(float(np.median(vls)), 6),            # 中位对数缩放
        rot_med=round(float(np.median(vr)), 4),               # 中位旋转(度/帧)
        consistency=round(math.hypot(net_x, net_y) / max(path, 1e-6), 4),
        net_dx=round(net_x, 2), net_dy=round(net_y, 2), path=round(path, 2),
        jitter=round(float((np.median(np.abs(np.diff(vx))) +
                            np.median(np.abs(np.diff(vy)))) / 2), 4) if n > 2 else 0.0,
        inlier_mean=round(float(vi.mean()), 4),
        mad_mean=round(float(vmad.mean()), 2),
        spikes=int((vmad > 30).sum()),
    )

def classify(m, P):
    """P: 全片分位阈值"""
    ppx, med_dx, med_dy = m["ppx"], m["med_dx"], m["med_dy"]
    cons, sc, jit, inl = m["consistency"], m["scale_med"], m["jitter"], m["inlier_mean"]
    n, spikes = m["n"], m["spikes"]

    labels = []
    # 推/拉：中位对数缩放持续同向（抗长镜头累积）
    if sc > P["scale_hi"]:
        labels.append("推（Push in）")
    elif sc < -P["scale_hi"]:
        labels.append("拉（Pull out）")
    elif sc > P["scale_lo"]:
        labels.append("轻微推近")
    elif sc < -P["scale_lo"]:
        labels.append("轻微拉远")

    # 定向平移（摇/移）
    if abs(med_dx) > P["dx_hi"] and abs(med_dx) >= abs(med_dy) * 0.7:
        labels.append("横向摇/移")
    if abs(med_dy) > P["dy_hi"] and abs(med_dy) >= abs(med_dx) * 0.7:
        labels.append("纵向摇/升降")

    # 手持 / 复合
    if jit > P["jit_hi"] and cons < 0.58:
        labels.append("手持抖动")
    if ppx > P["ppx_hi"] and cons < 0.40:
        labels.append("跟拍/复合运动")
    if abs(m["rot_med"]) > 0.55:
        labels.append("轻微旋转")

    if not labels:
        if ppx < P["ppx_static"]:
            labels = ["固定机位（Static）"]
        elif ppx < P["ppx_mid"]:
            labels = ["微动/轻手持"]
        else:
            labels = ["缓移/不规则运动"]

    dirs = []
    if abs(med_dx) > 0.30:
        dirs.append("向右" if med_dx < 0 else "向左")
    if abs(med_dy) > 0.30:
        dirs.append("向下" if med_dy < 0 else "向上")
    direction = "·".join(dirs) if dirs else "—"

    if inl >= 0.70 and n >= 12:
        conf = "高"
    elif inl >= 0.50 and n >= 6:
        conf = "中"
    else:
        conf = "低"
    caveats = []
    if spikes >= 3:
        caveats.append("帧差尖峰较多，内部或有未检出切换")
    if cons < 0.30 and n >= 20:
        caveats.append("运动方向分散")
    if ppx > 15:
        caveats.append("位移异常大，疑似甩镜或估计失真，需人工核对")
    return " + ".join(labels), direction, conf, "；".join(caveats)

def main():
    fm = json.load(open(os.path.join(MOTION, "frame_motion.json"), encoding="utf-8"))
    F = fm["frames"]
    refined = json.load(open(os.path.join(BASE, "shots", "shots_refined.json"), encoding="utf-8"))
    shots = refined["shots"]

    t = np.array([r["t"] for r in F]); dx = np.array([r["dx"] for r in F])
    dy = np.array([r["dy"] for r in F]); sc = np.array([r["scale"] for r in F])
    rot = np.array([r["rot"] for r in F]); inl = np.array([r["inlier"] for r in F])
    mad = np.array([r["mad"] for r in F]); meth = np.array([r["method"] for r in F])

    ls_raw = np.log(np.clip(sc, 0.5, 2.0))
    bias = float(np.median(ls_raw))
    ls = ls_raw - bias
    MARGIN = 2.0 / fm["motion_fps"]

    mets, valid_shots = [], []
    for sh in shots:
        lo, hi = sh["start"] + MARGIN, sh["end"] - MARGIN
        if hi - lo < 0.30:
            lo, hi = sh["start"], sh["end"]
        m = (t >= lo) & (t < hi) & (inl > 0.25) & (mad < 40)
        if int(m.sum()) < 3:
            continue
        mets.append(robust_metrics(dx[m], dy[m], ls[m], rot[m], inl[m], mad[m]))
        valid_shots.append(sh)

    # 分位数校准（相对倾向 + 绝对下限）
    arr = lambda k: np.array([x[k] for x in mets])
    P = dict(
        ppx_static=max(0.30, float(np.percentile(arr("ppx"), 25))),
        ppx_mid=max(0.90, float(np.percentile(arr("ppx"), 55))),
        ppx_hi=max(2.20, float(np.percentile(arr("ppx"), 78))),
        dx_hi=max(0.55, float(np.percentile(np.abs(arr("med_dx")), 72))),
        dy_hi=max(0.45, float(np.percentile(np.abs(arr("med_dy")), 72))),
        scale_hi=max(0.0060, float(np.percentile(np.abs(arr("scale_med")), 82))),
        scale_lo=max(0.0030, float(np.percentile(np.abs(arr("scale_med")), 65))),
        jit_hi=max(0.80, float(np.percentile(arr("jitter"), 72))),
    )
    print("[thresholds]", json.dumps({k: round(v, 4) for k, v in P.items()}), flush=True)

    # 全部镜头（含无有效样本者）输出
    by_idx = {sh["idx"]: (sh, mm) for sh, mm in zip(valid_shots, mets)}
    out_shots = []
    for sh in shots:
        if sh["idx"] in by_idx:
            _, m = by_idx[sh["idx"]]
            label, direction, conf, caveat = classify(m, P)
            note = (f"中位位移/帧 {m['ppx']:.2f}px｜中位dx {m['med_dx']:+.2f}｜"
                    f"中位dy {m['med_dy']:+.2f}｜中位缩放 {math.exp(m['scale_med']):.4f}×｜"
                    f"方向一致性 {m['consistency']:.2f}｜抖动 {m['jitter']:.2f}｜"
                    f"内点 {m['inlier_mean']:.2f}｜有效帧 {m['n']}")
        else:
            m = robust_metrics(np.array([0., 0., 0.]), np.array([0., 0., 0.]),
                               np.array([0., 0., 0.]), np.array([0., 0., 0.]),
                               np.array([0., 0., 0.]), np.array([0., 0., 0.]))
            m["n"] = 0
            label, direction, conf, caveat = "无可测运动（暗场/字幕/黑帧/极短）", "—", "低", "有效帧不足3"
            note = "有效帧不足3，未参与阈值校准"
        out_shots.append(dict(idx=sh["idx"], start=sh["start"], end=sh["end"],
                              dur=sh["dur"], start_fmt=sh["start_fmt"], end_fmt=sh["end_fmt"],
                              label=label, direction=direction, confidence=conf,
                              caveat=caveat, note=note, metrics=m,
                              long_shot=bool(sh["dur"] > 25)))

    cnt = Counter()
    for r in out_shots:
        for part in r["label"].split(" + "):
            cnt[part] += 1
    summary = dict(
        dense_frames=len([x for x in os.listdir(DENSE) if x.endswith(".jpg")]),
        dense_fps=DENSE_FPS,
        vector_count=len(F), vector_fps=fm["motion_fps"],
        affine_ratio=round(float((meth == "affine").mean()), 4),
        inlier_mean=round(float(inl.mean()), 4),
        orig_shots=152, refined_shots=len(shots),
        valid_shots=len(mets), scale_bias_removed=round(bias, 6),
        thresholds={k: round(v, 4) for k, v in P.items()},
        label_counts=dict(cnt.most_common()),
        duration=refined["duration"],
    )
    with open(os.path.join(MOTION, "shots_motion.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "shots": out_shots}, f, ensure_ascii=False, indent=2)

    # filmstrip
    dense_files = sorted([x for x in os.listdir(DENSE) if x.endswith(".jpg")])
    for r, sh in zip(out_shots, shots):
        r["film_frames"] = make_filmstrip(sh, dense_files)
    with open(os.path.join(MOTION, "shots_motion.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "shots": out_shots}, f, ensure_ascii=False, indent=2)

    # 全片曲线
    step = 12
    ts, mag, cdx, cs = [], [], [], []
    for i in range(0, len(F) - step, step):
        seg = slice(i, i + step)
        ts.append(float(t[i]))
        mag.append(float(np.median(np.hypot(dx[seg], dy[seg]))))
        cdx.append(float(np.median(dx[seg])))
        cs.append(float(np.median(ls[seg])))
    for name, vals, col, title, yl, base in [
        ("timeline_magnitude.png", mag, (92, 200, 255), "全片运动强度（每 2 秒窗口中位位移）", "中位 px/帧（160宽尺度）", None),
        ("timeline_pan.png", cdx, (245, 197, 24), "全片水平位移（正=画面内容右移 / 相机向左）", "中位 dx px/帧", 0.0),
        ("timeline_scale.png", cs, (224, 86, 79), "全片缩放趋势（正=推近，已去全局偏置）", "中位 log(scale)", 0.0),
    ]:
        draw_line_chart(vals, ts, 1600, 210, col, title, yl, base).save(os.path.join(CHART, name))

    ranked = sorted([r for r in out_shots if r["metrics"]["n"] >= 10],
                    key=lambda r: r["metrics"]["ppx"], reverse=True)[:12]
    for r in ranked:
        mm = (t >= r["start"]) & (t < r["end"])
        draw_line_chart(np.hypot(dx[mm], dy[mm]).tolist(), t[mm].tolist(), 420, 130,
                        (92, 200, 255), f"#{r['idx']:03d} {r['label']}", "每帧位移 px").save(
            os.path.join(CHART, f"shot_{r['idx']:03d}.png"))

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\nTop 12 motion shots:")
    for r in ranked:
        print(f"  #{r['idx']:03d} {r['start_fmt']:>9} {r['label']:<24} "
              f"ppx={r['metrics']['ppx']:.2f} cons={r['metrics']['consistency']:.2f} "
              f"conf={r['confidence']} {r['caveat']}")
    print("\nDONE")

if __name__ == "__main__":
    main()
