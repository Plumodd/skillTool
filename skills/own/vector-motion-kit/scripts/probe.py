#!/usr/bin/env python3
"""按颜色类别在指定矩形内测量元素包围盒 / 扫描线。

用法:
  python probe.py bbox <video> <t> <mode> [x0,y0,x1,y1] [minpx]
      mode: dark  - 近黑文字 (R,G,B < 90)
            white - 近白 (R,G,B > 240)
            purple- 紫色 (B 明显高于 G，且饱和)
            sat   - 高饱和 (max-min > 60)
            nonbg - 与矩形四角中位背景色差异 > 40
      输出该类别在矩形内的包围盒 + 若干行/列的扫描线

  python probe.py scan <video> <t> <mode> <axis> <v> [v2 ...] [x0,y0,x1,y1]
      在 axis(row/col) 的若干位置扫描，返回命中区间
"""
import subprocess
import sys

W, H = 1280, 720


def grab(path, t):
    if path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.webp')):
        cmd = ['ffmpeg', '-v', 'error', '-i', path, '-frames:v', '1',
               '-vf', 'scale=%d:%d' % (W, H), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    else:
        cmd = ['ffmpeg', '-v', 'error', '-ss', str(t), '-i', path, '-frames:v', '1',
               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    p = subprocess.run(cmd, stdout=subprocess.PIPE)
    d = p.stdout
    return d if len(d) >= W * H * 3 else None


def px(d, x, y):
    i = (y * W + x) * 3
    return d[i], d[i + 1], d[i + 2]


def match(r, g, b, mode, bg):
    if mode == 'dark':
        return r < 90 and g < 90 and b < 90
    if mode == 'ink':
        return max(r, g, b) < 160
    if mode == 'white':
        return r > 240 and g > 240 and b > 240
    if mode == 'purple':
        return b > 150 and b - g > 35 and r > 90 and r < 215 and b - r > 20
    if mode == 'sat':
        return max(r, g, b) - min(r, g, b) > 60
    if mode == 'nonbg':
        return abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 40
    if mode == 'black':
        return r < 45 and g < 45 and b < 45
    raise SystemExit('unknown mode ' + mode)


def rect_bg(d, x0, y0, x1, y1):
    pts = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    vals = sorted(px(d, min(max(x, 0), W - 1), min(max(y, 0), H - 1)) for x, y in pts)
    return vals[len(vals) // 2]


def main():
    cmd = sys.argv[1]
    path = sys.argv[2]
    t = sys.argv[3]
    mode = sys.argv[4]
    d = grab(path, t)
    if d is None:
        raise SystemExit('grab failed')

    if cmd == 'bbox':
        if len(sys.argv) > 5 and ',' in sys.argv[5]:
            x0, y0, x1, y1 = map(int, sys.argv[5].split(','))
        else:
            x0, y0, x1, y1 = 0, 0, W - 1, H - 1
        minpx = int(sys.argv[6]) if len(sys.argv) > 6 else 20
        bg = rect_bg(d, x0, y0, x1, y1)
        minx = miny = 10 ** 9
        maxx = maxy = -1
        n = 0
        rows = {}
        for y in range(y0, y1 + 1):
            cnt = 0
            for x in range(x0, x1 + 1):
                if match(*px(d, x, y), mode, bg):
                    n += 1
                    cnt += 1
                    if x < minx: minx = x
                    if x > maxx: maxx = x
                    if y < miny: miny = y
                    if y > maxy: maxy = y
            if cnt:
                rows[y] = cnt
        if n < minpx:
            print('mode=%s  NO HIT (n=%d) bg=#%02x%02x%02x' % (mode, n, bg[0], bg[1], bg[2]))
            return
        print('mode=%s  n=%d  bbox x %d..%d (w=%d)  y %d..%d (h=%d)  cx=%.1f cy=%.1f  bg=#%02x%02x%02x'
              % (mode, n, minx, maxx, maxx - minx + 1, miny, maxy, maxy - miny + 1,
                 (minx + maxx) / 2, (miny + maxy) / 2, bg[0], bg[1], bg[2]))
        # 行带（连续 y 段）
        ys = sorted(rows)
        bands = []
        s = p = ys[0]
        for y in ys[1:]:
            if y - p > 3:
                bands.append((s, p))
                s = y
            p = y
        bands.append((s, p))
        print('  y-bands: ' + ', '.join('%d..%d(h=%d)' % (a, b, b - a + 1) for a, b in bands))

    elif cmd == 'scan':
        axis = sys.argv[5]
        vals = [int(v) for v in sys.argv[6:] if ',' not in v]
        rect = None
        for a in sys.argv[6:]:
            if ',' in a:
                rect = tuple(map(int, a.split(',')))
        x0, y0, x1, y1 = rect if rect else (0, 0, W - 1, H - 1)
        bg = rect_bg(d, x0, y0, x1, y1)
        for v in vals:
            segs = []
            cur = None
            rng = range(x0, x1 + 1) if axis == 'row' else range(y0, y1 + 1)
            for u in rng:
                x, y = (u, v) if axis == 'row' else (v, u)
                hit = match(*px(d, x, y), mode, bg)
                if hit and cur is None:
                    cur = u
                elif not hit and cur is not None:
                    if u - cur >= 2:
                        segs.append((cur, u - 1))
                    cur = None
            if cur is not None:
                segs.append((cur, rng[-1]))
            print('%s@%d  %s' % (axis, v, '  '.join('%d..%d(len=%d)' % (a, b, b - a + 1) for a, b in segs) or 'none'))


if __name__ == '__main__':
    main()
