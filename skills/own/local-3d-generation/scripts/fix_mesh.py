import os
import json, struct, shutil, os
import numpy as np, trimesh
from PIL import Image
from trimesh.visual.material import PBRMaterial

T = os.path.join(os.environ.get("RENDER_BASE", "."), "grape_tex")
src = T + "/grape_textured.glb"

# 备份原始产出
for ext in (".glb", ".obj", ".mtl"):
    pass
shutil.copy(src, T + "/grape_raw.glb")
shutil.copy(T + "/grape_textured.obj", T + "/grape_raw.obj")
print("backup ok")

sc = trimesh.load(src)
g = trimesh.util.concatenate([x for x in sc.geometry.values()]) if isinstance(sc, trimesh.Scene) else sc
V = np.asarray(g.vertices, dtype=np.float64)
F = np.asarray(g.faces)
UV = np.asarray(g.visual.uv, dtype=np.float64)
img = Image.open(T + "/material_0.png").convert("RGB")
print("verts", len(V), "faces", len(F))

# 法线：面积加权顶点法线
N = np.asarray(g.vertex_normals, dtype=np.float64)
print("normal len", np.linalg.norm(N, axis=1).mean().round(4))

mat = PBRMaterial(baseColorTexture=img, metallicFactor=0.0, roughnessFactor=0.62)
mesh = trimesh.Trimesh(vertices=V, faces=F, vertex_normals=N, visual=trimesh.visual.TextureVisuals(uv=UV, material=mat), process=False)
mesh.export(T + "/grape_textured.glb", file_type="glb", include_normals=True)
print("glb exported")

# 补丁：写入 metallicFactor=0.0 与 doubleSided=true，重算长度/对齐
p = T + "/grape_textured.glb"
raw = open(p, "rb").read()
magic, ver, total = struct.unpack("<III", raw[:12])
clen, ctype = struct.unpack("<II", raw[12:20])
js = json.loads(raw[20:20 + clen])
binstart = 20 + clen
binbuf = raw[binstart:binstart + 8 + struct.unpack("<I", raw[binstart:binstart+4])[0]]
binchunk = raw[binstart:]

for m in js.get("materials", []):
    pr = m.setdefault("pbrMetallicRoughness", {})
    pr["metallicFactor"] = 0.0
    pr["roughnessFactor"] = 0.62
    m["doubleSided"] = True

nj = json.dumps(js, separators=(",", ":")).encode("utf-8")
nj += b" " * ((4 - len(nj) % 4) % 4)
out = bytearray()
body = struct.pack("<II", len(nj), 0x4E4F534A) + nj + binchunk
out += struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body
open(p, "wb").write(bytes(out))
print("patched, size MB", round(len(out)/1048576, 2))

# OBJ + MTL（带 vn）
mesh.export(T + "/grape_textured.obj", file_type="obj", include_normals=True, include_texture=True)
print("obj exported")

# 验证
raw2 = open(p, "rb").read()
c2 = struct.unpack("<I", raw2[12:16])[0]
js2 = json.loads(raw2[20:20 + c2])
pr = js2["materials"][0]["pbrMetallicRoughness"]
print("verify glb -> metallic:", pr.get("metallicFactor"), "rough:", round(pr.get("roughnessFactor", 0), 2),
      "doubleSided:", js2["materials"][0].get("doubleSided"),
      "attrs:", sorted(js2["meshes"][0]["primitives"][0]["attributes"].keys()))
n_vn = sum(1 for l in open(T + "/grape_textured.obj", errors="ignore") if l.startswith("vn "))
print("verify obj vn lines:", n_vn)
