#!/usr/bin/env python3
"""帧测量工具：采样颜色、提取元素包围盒、检测镜头边界。
用法:
  python measure.py px  <video> <t> x,y [x,y ...]      采样若干点颜色
  python measure.py box <video> <t> [thr]              提取非背景元素包围盒
  python measure.py row <video> <t> y [thr]            某一行上的元素区间
  python measure.py col <video> <t> x [thr]            某一列上的元素区间
  python measure.py cut <video> [fps] [thr]            帧差峰值（镜头边界）
  python measure.py grid <video> <t> [thr] [step]      粗网格打印亮度分布
"""
import subprocess
import sys

W, H = 1280, 720


def grab(path, t):
    p = subprocess.run(
        ['ffmpeg', '-v', 'error', '-ss', str(t), '-i', path, '-frames:v', '1',
         '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
        stdout=subprocess.PIPE)
    d = p.stdout
    if len(d) < W * H * 3:
        return None
    return d


def px(d, x, y):
    i = (y * W + x) * 3
    return d[i], d[i + 1], d[i + 2]


def bg_of(d):
    """四角 + 中心取中位，作为背景色。"""
    pts = [(4, 4), (W - 5, 4), (4, H - 5), (W - 5, H - 5), (W // 2, H // 2)]
    vals = sorted(px(d, x, y) for x, y in pts)
    return vals[len(vals) // 2]


def is_ink(d, x, y, bg, thr):
    r, g, b = px(d, x, y)
    return abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > thr


def boxes(d, thr=40, minpx=60):
    """连通域包围盒（4 邻域，步长 2 扫描后精修）。"""
    bg = bg_of(d)
    seen = [[False] * W for _ in range(H)]
    out = []
    for y0 in range(0, H, 2):
        for x0 in range(0, W, 2):
            if seen[y0][x0] or not is_ink(d, x0, y0, bg, thr):
                continue
            stack = [(x0, y0)]
            seen[y0][x0] = True
            minx = maxx = x0
            miny = maxy = y0
            n = 0
            sr = sg = sb = 0
            while stack:
                x, y = stack.pop()
                n += 1
                r, g, b = px(d, x, y)
                sr += r
                sg += g
                sb += b
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y
                for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < H and not seen[ny][nx] \
                            and is_ink(d, nx, ny, bg, thr):
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if n * 4 >= minpx:
                out.append((minx, miny, maxx, maxy, n * 4,
                            (sr // n, sg // n, sb // n)))
    out.sort(key=lambda b: -b[4])
    return bg, out


def runs(d, axis, fixed, thr=40, minlen=3):
    bg = bg_of(d)
    segs = []
    cur = None
    rng = range(W) if axis == 'row' else range(H)
    for v in rng:
        x, y = (v, fixed) if axis == 'row' else (fixed, v)
        ink = is_ink(d, x, y, bg, thr)
        if ink and cur is None:
            cur = v
        elif not ink and cur is not None:
            if v - cur >= minlen:
                segs.append((cur, v - 1))
            cur = None
    if cur is not None and rng[-1] - cur >= minlen:
        segs.append((cur, rng[-1]))
    return bg, segs


def main():
    cmd = sys.argv[1]
    path = sys.argv[2]
    if cmd == 'px':
        t = sys.argv[3]
        d = grab(path, t)
        print('bg =', bg_of(d))
        for a in sys.argv[4:]:
            x, y = map(int, a.split(','))
            r, g, b = px(d, x, y)
            print('(%4d,%4d) = #%02x%02x%02x  rgb(%d,%d,%d)' % (x, y, r, g, b, r, g, b))
    elif cmd == 'box':
        t = sys.argv[3]
        thr = int(sys.argv[4]) if len(sys.argv) > 4 else 40
        d = grab(path, t)
        bg, bs = boxes(d, thr)
        print('bg = #%02x%02x%02x  boxes=%d' % (bg[0], bg[1], bg[2], len(bs)))
        print('  x0    y0    x1    y1     w    h    px    avg')
        for x0, y0, x1, y1, n, c in bs[:30]:
            print('%5d %5d %5d %5d %5d %5d %6d  #%02x%02x%02x'
                  % (x0, y0, x1, y1, x1 - x0 + 1, y1 - y0 + 1, n, c[0], c[1], c[2]))
    elif cmd in ('row', 'col'):
        t = sys.argv[3]
        fixed = int(sys.argv[4])
        thr = int(sys.argv[5]) if len(sys.argv) > 5 else 40
        d = grab(path, t)
        bg, segs = runs(d, cmd, fixed, thr)
        print('bg = #%02x%02x%02x  %s@%d  runs=%d'
              % (bg[0], bg[1], bg[2], cmd, fixed, len(segs)))
        for a, b in segs:
            x, y = ((a + b) // 2, fixed) if cmd == 'row' else (fixed, (a + b) // 2)
            r, g, bb = px(d, x, y)
            print('  %4d..%4d  len=%4d  mid=#%02x%02x%02x' % (a, b, b - a + 1, r, g, bb))
    elif cmd == 'cut':
        fps = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        thr = float(sys.argv[4]) if len(sys.argv) > 4 else 8.0
        sw, sh = 160, 90
        p = subprocess.Popen(
            ['ffmpeg', '-v', 'error', '-i', path, '-vf',
             'fps=%d,scale=%d:%d' % (fps, sw, sh), '-f', 'rawvideo',
             '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
        n = sw * sh * 3
        prev = None
        ds = []
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            if prev is not None:
                s = 0
                for i in range(0, n, 7):
                    s += abs(b[i] - prev[i]) + abs(b[i + 1] - prev[i + 1]) + abs(b[i + 2] - prev[i + 2])
                ds.append(s / (n / 7 * 3))
            prev = b
        print('frames=%d fps=%d' % (len(ds) + 1, fps))
        print(' '.join('%.2f:%.0f' % ((i + 1) / fps, v) for i, v in enumerate(ds) if v > thr))
    elif cmd == 'grid':
        t = sys.argv[3]
        thr = int(sys.argv[4]) if len(sys.argv) > 4 else 40
        step = int(sys.argv[5]) if len(sys.argv) > 5 else 40
        d = grab(path, t)
        bg = bg_of(d)
        print('bg = #%02x%02x%02x' % bg)
        for y in range(0, H, step):
            line = ''
            for x in range(0, W, step):
                line += '#' if is_ink(d, x, y, bg, thr) else '.'
            print('%4d %s' % (y, line))


if __name__ == '__main__':
    main()
