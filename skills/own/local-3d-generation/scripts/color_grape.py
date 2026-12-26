import sys
import numpy as np
import trimesh
from PIL import Image

WORK = os.environ.get("RENDER_BASE", ".")
MESH = sys.argv[1] if len(sys.argv) > 1 else WORK + "/grape_out2/output_shape.obj"
IMG = sys.argv[2] if len(sys.argv) > 2 else WORK + "/grape_rgba.png"
OUT_GLB = sys.argv[3] if len(sys.argv) > 3 else WORK + "/grape_colored/output_shape_colored.glb"
OUT_OBJ = sys.argv[4] if len(sys.argv) > 4 else WORK + "/grape_colored/output_shape_colored.obj"

import os
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)

mesh = trimesh.load(MESH)
if isinstance(mesh, trimesh.Scene):
    mesh = mesh.dump(concatenate=True)
print("mesh vertices:", len(mesh.vertices))

img = np.asarray(Image.open(IMG).convert("RGB")).astype(np.float32)
H, W, _ = img.shape

v = np.asarray(mesh.vertices, dtype=np.float64)
mn, mx = v.min(0), v.max(0)

# 正交投影：X->宽度(u)，Y->高度(v，图像 y 向下需翻转)
u = (v[:, 0] - mn[0]) / (mx[0] - mn[0] + 1e-9) * (W - 1)
vv = (1.0 - (v[:, 1] - mn[1]) / (mx[1] - mn[1] + 1e-9)) * (H - 1)
ui = np.clip(np.round(u).astype(int), 0, W - 1)
vi = np.clip(np.round(vv).astype(int), 0, H - 1)
front_col = img[vi, ui].astype(np.uint8)          # 正面：照片本像素
back_col = img[vi, (W - 1) - ui].astype(np.uint8) # 背面：水平镜像

n = np.asarray(mesh.vertex_normals, dtype=np.float64)
# 正面朝向 +Z 的用 front，背面朝向用 back
mask_front = n[:, 2] >= 0
col = np.where(mask_front[:, None], front_col, back_col).astype(np.uint8)

mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, vertex_colors=col)
mesh.export(OUT_GLB)
mesh.export(OUT_OBJ)
print("exported:", OUT_GLB, OUT_OBJ)

# 预览：渲染正面顶点色点云
import numpy as _np
sc = trimesh.Scene(mesh)
try:
    png = OUT_GLB.replace(".glb", "_preview.png")
    sc.save_image(resolution=(420, 760), visible=True)
    print("preview:", png)
except Exception as e:
    print("preview failed:", e)
