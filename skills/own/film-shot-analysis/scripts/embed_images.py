#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 focus_report.html 里的相对路径图片，转成 JPEG 后内嵌为 base64 data URI，
彻底摆脱相对路径依赖，保证在任意预览环境都能显示。"""
import re, os, base64, io
from PIL import Image

SRC = "focus_report.html"
OUT = "focus_report_selfcontained.html"
BASE = os.path.dirname(os.path.abspath(SRC))

def to_jpeg_b64(path, quality=82):
    im = Image.open(path).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")

html = open(SRC, encoding="utf-8").read()
refs = sorted(set(re.findall(r'src="(focus/[^"]+)"', html)))

print("发现引用图片 %d 张" % len(refs))
miss = [r for r in refs if not os.path.exists(os.path.join(BASE, r))]
if miss:
    print("缺失:", miss)
    raise SystemExit(1)

for r in refs:
    full = os.path.join(BASE, r)
    b64 = to_jpeg_b64(full)
    # 用原文件名做 alt，data URI 替换
    html = html.replace('src="%s"' % r,
                        'src="data:image/jpeg;base64,%s"' % b64)
    print("  内嵌 %-22s -> %d KB" % (r, len(b64)//1024))

with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)

print("写出 %s  (%.2f MB)" % (OUT, len(html.encode("utf-8"))/1048576))
# 校验无残留相对图片引用
left = re.findall(r'src="(?!data:)([^"]+\.(?:png|jpg|jpeg))"', html)
print("残留普通路径图片引用:", left if left else "无")
