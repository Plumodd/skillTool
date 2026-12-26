import os
import sys, os
import numpy as np, cv2
from PIL import Image

W = os.environ.get("RENDER_BASE", ".")
SRC = W + "/grape2_src.jpg"
OUT_RGBA = W + "/grape2_rgba.png"
OUT_CHECK = W + "/_grape2_mask_check.png"

img = cv2.imread(SRC)
if img is None:
    print("ERROR cannot read", SRC); sys.exit(1)
H, Wd = img.shape[:2]
print("source size:", Wd, H)

# 1) 近白背景掩码（三通道都高）
mw = (img.min(2) > 238).astype(np.uint8)

# 2) 从四边泛洪，只把与边界连通的白色区域判为背景（避免把果粒上的白高光当背景）
ff = mw.copy()
mask2 = np.zeros((H + 2, Wd + 2), np.uint8)
seeds = [(0, 0), (Wd - 1, 0), (0, H - 1), (Wd - 1, H - 1)]
for sx, sy in seeds:
    if ff[sy, sx] == 1:
        cv2.floodFill(ff, mask2, (sx, sy), 2)
bg = (ff == 2).astype(np.uint8)
fg = (1 - bg).astype(np.uint8)
print("raw fg coverage: %.1f%%" % (fg.mean() * 100))

# 3) 去掉小碎块（裁切标记、水印），保留最大主体
n, lab, stats, cent = cv2.connectedComponentsWithStats(fg, 8)
if n > 1:
    idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    fg = (lab == idx).astype(np.uint8)
    print("components:", n - 1, "-> keep area", int(stats[idx, cv2.CC_STAT_AREA]))

# 4) 闭合内部小洞（水珠高光、果梗缝隙）
k = np.ones((5, 5), np.uint8)
fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, k, iterations=3)
# 收缩 1px，去掉 JPEG 边缘与白底过渡形成的浅色描边
fg = cv2.erode(fg, np.ones((3, 3), np.uint8), iterations=1)

ys, xs = np.where(fg > 0)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
print("bbox: x %d-%d  y %d-%d  (w %d h %d)" % (x0, x1, y0, y1, x1 - x0, y1 - y0))

# 5) 5% 边距裁切
bw, bh = x1 - x0, y1 - y0
mx, my = int(bw * 0.05), int(bh * 0.05)
x0 = max(0, x0 - mx); y0 = max(0, y0 - my)
x1 = min(Wd - 1, x1 + mx); y1 = min(H - 1, y1 + my)

crop_rgb = img[y0:y1 + 1, x0:x1 + 1].copy()
crop_fg = fg[y0:y1 + 1, x0:x1 + 1]

# 6) 边缘羽化 1.5px，避免锯齿进入下一步
alpha = (crop_fg * 255).astype(np.uint8)
alpha = cv2.GaussianBlur(alpha, (5, 5), 1.1)
alpha = np.where(crop_fg > 0, np.maximum(alpha, 200), alpha)

rgba = np.dstack([crop_rgb, alpha])
Image.fromarray(rgba, "RGBA").save(OUT_RGBA)
print("saved", OUT_RGBA, "size", crop_rgb.shape[1], "x", crop_rgb.shape[0])

# 7) 抠图检查图：灰底 + 前景
chk = np.full_like(crop_rgb, 128)
chk[crop_fg > 0] = crop_rgb[crop_fg > 0]
Image.fromarray(chk).save(OUT_CHECK)
print("saved", OUT_CHECK)
