#!/usr/bin/env python3
"""时间序列追踪：在一段时间内逐帧测量某类像素的包围盒，用于反推动画曲线。

用法:
  python track.py <video> <t0> <t1> <step> <mode> [x0,y0,x1,y1] [minpx]
输出每帧的 bbox + 宽高 + 中心。
"""
import subprocess
import sys

W, H = 1280, 720


def match(r, g, b, mode):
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
    raise SystemExit('unknown mode ' + mode)


def main():
    path = sys.argv[1]
    t0 = float(sys.argv[2])
    t1 = float(sys.argv[3])
    step = float(sys.argv[4])
    mode = sys.argv[5]
    rect = tuple(map(int, sys.argv[6].split(','))) if len(sys.argv) > 6 and ',' in sys.argv[6] else (0, 0, W - 1, H - 1)
    minpx = int(sys.argv[7]) if len(sys.argv) > 7 else 20
    x0, y0, x1, y1 = rect

    # 一次解码整段时间区间，逐帧处理
    fps = 1.0 / step
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(t0), '-t', str(t1 - t0 + step),
           '-i', path, '-vf', 'fps=%g' % fps, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = W * H * 3
    i = 0
    print('   t      x0     x1     w      y0     y1     h     cx     cy    px')
    while True:
        d = p.stdout.read(n)
        if len(d) < n:
            break
        minx = miny = 10 ** 9
        maxx = maxy = -1
        cnt = 0
        for y in range(y0, y1 + 1):
            base = y * W * 3
            for x in range(x0, x1 + 1):
                k = base + x * 3
                if match(d[k], d[k + 1], d[k + 2], mode):
                    cnt += 1
                    if x < minx: minx = x
                    if x > maxx: maxx = x
                    if y < miny: miny = y
                    if y > maxy: maxy = y
        t = t0 + i * step
        if cnt < minpx:
            print('%6.3f    -      -      -      -      -      -      -      -   %5d' % (t, cnt))
        else:
            print('%6.3f %6d %6d %6d %6d %6d %6d %6.1f %6.1f %6d'
                  % (t, minx, maxx, maxx - minx + 1, miny, maxy, maxy - miny + 1,
                     (minx + maxx) / 2, (miny + maxy) / 2, cnt))
        i += 1


if __name__ == '__main__':
    main()
