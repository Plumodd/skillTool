#!/usr/bin/env python3
"""
逐镜头运动包络提取 / 对比。

原理：把镜头内每一帧降采样成 160x90 灰度图，计算相邻帧的平均绝对差，
得到「视觉变化能量」。累计并归一化后就是这段镜头真实的时间-进度曲线。
用它替代 GSAP 的 power2.out 等预设 ease，节奏可与原片对齐。

用法：
  python envelope.py curve  <video> <start> <end> [points] [--json out.json]
  python envelope.py diff   <orig> <mine> <start> <end>
  python envelope.py shots  <video> [threshold]
"""
import sys
import json
import subprocess

FFMPEG = "D:/tools/ffmpeg-x264/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe"
W, H, FPS = 160, 90, 30
SIZE = W * H


def frames(path, start, dur):
    cmd = [FFMPEG, "-v", "error", "-i", path, "-ss", str(start), "-t", str(dur),
           "-vf", f"fps={FPS},scale={W}:{H},format=gray",
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    d = p.stdout
    n = len(d) // SIZE
    if n < 2:
        raise RuntimeError("decode failed: %s" % p.stderr.decode("utf8", "replace")[:200])
    return [d[i * SIZE:(i + 1) * SIZE] for i in range(n)]


def energy(fs, floor=0.55):
    out = []
    for a, b in zip(fs, fs[1:]):
        s = sum(abs(x - y) for x, y in zip(a, b)) / SIZE
        out.append(max(0.0, s - floor))
    # 5 帧移动平均，压掉编码抖动
    sm = []
    for i in range(len(out)):
        lo, hi = max(0, i - 2), min(len(out), i + 3)
        sm.append(sum(out[lo:hi]) / (hi - lo))
    return sm


def curve(fs, points=24):
    e = energy(fs)
    cum, acc = [], 0.0
    for v in e:
        acc += v
        cum.append(acc)
    if acc <= 0:
        return [0.0] * points, e, 0.0
    norm = [v / acc for v in cum]
    n = len(norm)
    return [norm[min(n - 1, round(i * (n - 1) / (points - 1)))] for i in range(points)], e, acc


def js_fn(pts, name="ease"):
    inner = ",".join("[%.4f,%.4f]" % (i / (len(pts) - 1), v) for i, v in enumerate(pts))
    return ("const %s = (() => { const P=[%s]; return (q) => {"
            " if(q<=0)return P[0][1]; if(q>=1)return P[P.length-1][1];"
            " for(let i=1;i<P.length;i++){ if(q<=P[i][0]){"
            " const a=P[i-1],b=P[i],k=(q-a[0])/(b[0]-a[0]);"
            " return a[1]+(b[1]-a[1])*k; } } return 1; }; })();" % (name, inner))


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    mode = a[0]
    if mode == "curve":
        path, start, end = a[1], float(a[2]), float(a[3])
        points = int(a[4]) if len(a) > 4 and not a[4].startswith("--") else 24
        pts, e, acc = curve(frames(path, start, end - start), points)
        obj = {"video": path, "start": start, "end": end, "points": pts,
               "js": js_fn(pts), "energy_sum": round(acc, 3)}
        if "--json" in a:
            out = a[a.index("--json") + 1]
            open(out, "w", encoding="utf8").write(json.dumps(obj, ensure_ascii=False, indent=1))
        print(json.dumps({k: v for k, v in obj.items() if k != "js"}, ensure_ascii=False))
        print(obj["js"])
    elif mode == "diff":
        orig, mine, start, end = a[1], a[2], float(a[3]), float(a[4])
        dur = end - start
        p1, e1, _ = curve(frames(orig, start, dur), 60)
        p2, e2, _ = curve(frames(mine, start, dur), 60)
        err = sum(abs(x - y) for x, y in zip(p1, p2)) / len(p1)
        print("motion-envelope MAE = %.4f  (0=perfect, <0.06 good, >0.12 mismatch)" % err)
        print("orig:", " ".join("%.2f" % v for v in p1[::10]))
        print("mine:", " ".join("%.2f" % v for v in p2[::10]))
    elif mode == "shots":
        path = a[1]
        thr = float(a[2]) if len(a) > 2 else 8.0
        fs = frames(path, 0, 10000)
        e = energy(fs, floor=0.0)
        peaks = [i + 1 for i, v in enumerate(e) if v > thr]
        merged = []
        for i in peaks:
            if not merged or i - merged[-1][-1] > 6:
                merged.append([i])
            else:
                merged[-1].append(i)
        print("boundaries(s):", [round(sum(g) / len(g) / FPS, 3) for g in merged])


if __name__ == "__main__":
    main()
