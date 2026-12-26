#!/usr/bin/env python3
"""逐镜头比较「注入前 / 注入后」的运动包络误差，自动选出更优版本。"""
import json
from pathlib import Path
from batch_diff import mae

for name in ["xhs", "v2", "v3", "v4"]:
    d = json.loads(Path("eases/%s.json" % name).read_text(encoding="utf8"))
    orig = d["video"]
    before = "replica/out/%s_pre_motion.mp4" % name
    after = "replica/out/%s.mp4" % name
    skip, rows = [], []
    for s in d["segments"]:
        try:
            b, _, _ = mae(orig, before, s["start"], s["end"])
            a, _, _ = mae(orig, after, s["start"], s["end"])
        except Exception:
            b = a = 1
        keep_new = a <= b + 0.005
        if not keep_new:
            skip.append(s["i"])
        rows.append((s["i"] + 1, b, a, keep_new))
    d["skip_env"] = skip
    Path("eases/%s.json" % name).write_text(
        json.dumps(d, ensure_ascii=False, indent=1), encoding="utf8")
    print("=== %s  skip=%s ===" % (name, skip))
    for i, b, a, k in rows:
        print("  S%-2d before %.4f  after %.4f  %s" %
              (i, b, a, "KEEP-NEW" if k else "REVERT"))
