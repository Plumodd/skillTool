#!/usr/bin/env python3
"""逐镜头对比原片与复刻的运动包络误差，定位节奏最差的镜头。"""
import json
import sys
from pathlib import Path
from envelope import frames, curve

def mae(orig, mine, start, end, n=60):
    p1, e1, a1 = curve(frames(orig, start, end - start), n)
    p2, e2, a2 = curve(frames(mine, start, end - start), n)
    err = sum(abs(x - y) for x, y in zip(p1, p2)) / n
    return err, a1, a2

def main():
    args = list(sys.argv[1:])
    mine_override = None
    if "--mine" in args:
        i = args.index("--mine")
        mine_override = args[i + 1]
        del args[i:i + 2]
    for name in (args or ["v5", "xhs", "v2", "v3", "v4"]):
        d = json.loads(Path("eases/%s.json" % name).read_text(encoding="utf8"))
        orig = d["video"]
        mine = mine_override or ("replica/out/%s.mp4" % name)
        print("=== %s ===" % name)
        rows = []
        for s in d["segments"]:
            try:
                v, a1, a2 = mae(orig, mine, s["start"], s["end"])
                ratio = a2 / max(a1, 0.5)
            except Exception as ex:
                v, a1, a2, ratio = -1, 0, 0, 0
            rows.append((s["i"], s["start"], s["end"], v))
            tag = "OK" if v < 0.06 else ("MEH" if v < 0.12 else "BAD")
            if ratio > 1.8: tag += " TOO-MUCH-MOTION"
            elif ratio < 0.55: tag += " TOO-LITTLE"
            print("  S%-2d %5.2f-%5.2f  MAE %.4f  energy %5.0f/%5.0f x%.2f  %s" %
                  (s["i"] + 1, s["start"], s["end"], v, a2, a1, ratio, tag))
        ok = [r for r in rows if 0 <= r[3] < 0.06]
        print("  summary: %d/%d good, avg %.4f" %
              (len(ok), len(rows), sum(max(0, r[3]) for r in rows) / len(rows)))

if __name__ == "__main__":
    main()
