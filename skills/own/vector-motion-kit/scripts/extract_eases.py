#!/usr/bin/env python3
"""批量提取每个镜头的真实运动包络，输出 ease 数据表供合成注入。"""
import json
import sys
from pathlib import Path
from envelope import frames, curve, js_fn

SHOTS = {
    "v5":  ("v5/reference-1.mp4",
            [0, 2.3, 5.75, 7.25, 9.4, 11.43, 12.44, 13.3, 16.85, 19.2]),
    "xhs": ("xhs_video/reference-2.mp4",
            [0, 2.4, 4.4, 11.6, 19, 20.7, 27, 33.5, 37.0]),
    "v2":  ("v2/reference-3.mp4",
            [0, 3.75, 4.75, 5.75, 10, 14, 21.88, 31.88, 39.88, 45.88, 50, 60.0]),
    "v3":  ("v3/reference-4.mp4",
            [0, 3.5, 4.25, 14, 16.75, 20.46]),
    "v4":  ("v4/reference-5.mp4",
            [0, 3, 6, 11, 15, 24, 30, 35, 46, 57, 69.0]),
}

out = Path("eases")
out.mkdir(exist_ok=True)
names = sys.argv[1:] or list(SHOTS)

for name in names:
    video, bounds = SHOTS[name]
    segs = []
    for i, (a, b) in enumerate(zip(bounds, bounds[1:])):
        pts, e, acc = curve(frames(video, a, b - a), 24)
        segs.append({"i": i, "start": round(a, 3), "end": round(b, 3),
                     "points": [round(v, 4) for v in pts], "acc": round(acc, 2)})
    obj = {"video": video, "segments": segs}
    (out / (name + ".json")).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf8")
    print(name, "segments:", len(segs),
          "acc:", " ".join("%.0f" % s["acc"] for s in segs))
