#!/usr/bin/env python3
"""复刻对比工具：把原片与复刻成片在同一时间点上下并排，输出对比图。
用法:
  python compare.py <orig.mp4> <mine.mp4> <out.jpg> <t1,t2,...> [cols] [width]
"""
import subprocess
import sys


def grab(path, t, w, h):
    p = subprocess.run(
        ['ffmpeg', '-v', 'error', '-ss', str(t), '-i', path, '-frames:v', '1',
         '-vf', 'scale=%d:%d' % (w, h), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
        stdout=subprocess.PIPE)
    return p.stdout


def main():
    orig, mine, out = sys.argv[1], sys.argv[2], sys.argv[3]
    times = [float(x) for x in sys.argv[4].split(',')]
    cols = int(sys.argv[5]) if len(sys.argv) > 5 else len(times)
    w = int(sys.argv[6]) if len(sys.argv) > 6 else 320
    h = int(round(w * 720 / 1280))
    rows = (len(times) + cols - 1) // cols
    sheet_w, sheet_h = cols * w, rows * h * 2 + rows * 4
    buf = bytearray(sheet_w * sheet_h * 3)
    for i, t in enumerate(times):
        r, c = divmod(i, cols)
        ox, oy = c * w, r * (h * 2 + 4)
        for k, src in enumerate((orig, mine)):
            d = grab(src, t, w, h)
            if len(d) < w * h * 3:
                continue
            yy = oy + k * (h + 2)
            for y in range(h):
                src_off = y * w * 3
                dst_off = ((yy + y) * sheet_w + ox) * 3
                buf[dst_off:dst_off + w * 3] = d[src_off:src_off + w * 3]
    p = subprocess.Popen(
        ['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
         '-s', '%dx%d' % (sheet_w, sheet_h), '-i', '-', '-q:v', '2', out, '-y'],
        stdin=subprocess.PIPE)
    p.communicate(bytes(buf))
    print('wrote', out, '%dx%d' % (sheet_w, sheet_h), 'times=', times)


if __name__ == '__main__':
    main()
