import os
import numpy as np, trimesh, xatlas, os, time
from PIL import Image
from scipy import ndimage
from trimesh.visual.material import SimpleMaterial

W = os.environ.get("RENDER_BASE", ".")
# 顶点色数据源：grape_vcol.glb（同一份数据，trimesh 能正确读出 COLOR_0）
SRC = W + "/grape_vcol.glb"
OUTD = W + "/grape_final/smooth_obj"
S = 2048

t0 = time.time()
scene = trimesh.load(SRC, process=False)
g = trimesh.util.concatenate(list(scene.geometry.values())) if isinstance(scene, trimesh.Scene) else scene
V = np.asarray(g.vertices, np.float32)
F = np.asarray(g.faces, np.uint32)
N = np.asarray(g.vertex_normals, np.float32)   # 源文件无 NORMAL，由 trimesh 面积加权计算
C = np.asarray(g.visual.vertex_colors)[:, :3].astype(np.float32) / 255.0
print("loaded V", len(V), "F", len(F), "color mean", C.mean(0).round(3), flush=True)

# 1) 重新展 UV（顶点色版没有 UV）
print("xatlas unwrap ...", flush=True)
vmapping, indices, uvs = xatlas.parametrize(V, F)
print("  charts newV", len(vmapping), "F", len(indices), "%.1fs" % (time.time() - t0), flush=True)
Vn = V[vmapping]
Nn = N[vmapping]
Cn = C[vmapping]
UV = uvs.astype(np.float32)

# 2) 把顶点色光栅化进贴图
tex = np.zeros((S, S, 3), np.float32)
filled = np.zeros((S, S), bool)
P = np.stack([UV[:, 0] * (S - 1), (1.0 - UV[:, 1]) * (S - 1)], 1).astype(np.float32)

f32 = indices.astype(np.int32)
n_tri = len(f32)
for i in range(n_tri):
    a, b, c = f32[i]
    p0, p1, p2 = P[a], P[b], P[c]
    x0 = max(int(np.floor(min(p0[0], p1[0], p2[0]))), 0)
    x1 = min(int(np.ceil(max(p0[0], p1[0], p2[0]))) + 1, S)
    y0 = max(int(np.floor(min(p0[1], p1[1], p2[1]))), 0)
    y1 = min(int(np.ceil(max(p0[1], p1[1], p2[1]))) + 1, S)
    if x1 <= x0 or y1 <= y0:
        continue
    xs = np.arange(x0, x1, dtype=np.float32) + 0.5
    ys = np.arange(y0, y1, dtype=np.float32) + 0.5
    X, Y = np.meshgrid(xs, ys)
    d = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1])
    if abs(d) < 1e-12:
        continue
    w0 = ((p1[0] - X) * (p2[1] - Y) - (p2[0] - X) * (p1[1] - Y)) / d
    w1 = ((p2[0] - X) * (p0[1] - Y) - (p0[0] - X) * (p2[1] - Y)) / d
    w2 = 1.0 - w0 - w1
    m = (w0 >= -0.001) & (w1 >= -0.001) & (w2 >= -0.001)
    if not m.any():
        continue
    col = (w0[m, None] * Cn[a] + w1[m, None] * Cn[b] + w2[m, None] * Cn[c])
    ys_i = Y[m].astype(np.int32)
    xs_i = X[m].astype(np.int32)
    ok = (ys_i >= 0) & (ys_i < S) & (xs_i >= 0) & (xs_i < S)
    tex[ys_i[ok], xs_i[ok]] = col[ok]
    filled[ys_i[ok], xs_i[ok]] = True
print("rasterized, filled %.1f%%  %.1fs" % (filled.mean() * 100, time.time() - t0), flush=True)

# 3) 未填充区域用最近已填充像素补齐（消除接缝黑边）
if not filled.all():
    _, idx = ndimage.distance_transform_edt(~filled, return_indices=True)
    tex = tex[idx[0], idx[1]]
print("dilated", flush=True)

img = Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8))
OUTD = W + "/grape_final/smooth_obj"      # 独立目录，避免覆盖 grape_final 里已有的 material.mtl
os.makedirs(OUTD, exist_ok=True)
png = OUTD + "/grape_smooth_texture.png"
img.save(png)

# 4) 导出 OBJ（带 vn / vt / mtl）
mesh = trimesh.Trimesh(vertices=Vn, faces=indices, vertex_normals=Nn,
                       visual=trimesh.visual.TextureVisuals(uv=UV, material=SimpleMaterial(image=img)),
                       process=False)
obj = OUTD + "/grape_smooth_textured.obj"
mesh.export(obj, file_type="obj", include_normals=True, include_texture=True)
print("exported", os.path.getsize(obj) / 1048576, "MB", flush=True)

mtl = OUTD + "/material.mtl"
if os.path.exists(mtl):
    print("--- material.mtl ---")
    print(open(mtl).read())
print("--- dir ---")
for f in sorted(os.listdir(OUTD)):
    print(" ", f, round(os.path.getsize(os.path.join(OUTD, f)) / 1048576, 2), "MB")
