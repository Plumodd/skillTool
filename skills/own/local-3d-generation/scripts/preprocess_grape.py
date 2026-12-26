import os
import sys
import numpy as np
import cv2
from PIL import Image

src = os.environ.get("RENDER_SRC", os.path.join(os.environ.get("RENDER_BASE", "."), "grape.jpg"))
out_rgba = os.path.join(os.environ.get("RENDER_BASE", "."), "grape_rgba.png")
out_check = os.path.join(os.environ.get("RENDER_BASE", "."), "grape_mask_check.png")
img = cv2.imread(src)
if img is None:
    print("ERROR cannot read", src); sys.exit(1)
H, W = img.shape[:2]
print("source size:", W, H)

# GrabCut: 矩形覆盖中心主体，矩形外视为确定背景
x, y, w, h = int(W*0.04), int(H*0.04), int(W*0.92), int(H*0.92)
mask = np.zeros((H, W), np.uint8)
bgd = np.zeros((1, 65), np.float64)
fgd = np.zeros((1, 65), np.float64)
cv2.grabCut(img, mask, (x, y, w, h), bgd, fgd, 5, cv2.GC_INIT_WITH_RECT)

fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
cov = float((fg > 0).mean())
print("foreground coverage: %.1f%%" % (cov * 100))

# 形态学清理：去小噪点 + 闭运算填小缝
kernel = np.ones((9, 9), np.uint8)
fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, kernel, iterations=2)
fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel, iterations=1)

ys, xs = np.where(fg > 0)
x0, x1 = int(xs.min()), int(xs.max())
y0, y1 = int(ys.min()), int(ys.max())
print("fg bbox w=%d h=%d" % (x1-x0, y1-y0))

# 裁切到前景 + 5% 边距
mx = int((x1-x0)*0.05); my = int((y1-y0)*0.05)
x0 = max(0, x0-mx); y0 = max(0, y0-my)
x1 = min(W, x1+mx); y1 = min(H, y1+my)
crop_rgb = img[y0:y1, x0:x1]
crop_fg = fg[y0:y1, x0:x1]

# 合成 RGBA（前景不透明，背景透明）
rgba = np.dstack([crop_rgb, crop_fg])
Image.fromarray(rgba, "RGBA").save(out_rgba)
print("saved rgba:", out_rgba, "size", crop_rgb.shape[1], crop_rgb.shape[0])

# 检查图：灰底 + 红前景，便于肉眼确认抠图质量
check = np.full((crop_rgb.shape[0], crop_rgb.shape[1], 3), 128, np.uint8)
check[crop_fg > 0] = (0, 0, 255)
Image.fromarray(check).save(out_check)
print("saved mask check:", out_check)
