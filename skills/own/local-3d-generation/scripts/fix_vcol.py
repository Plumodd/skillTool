import os
import json
import struct
import numpy as np
import trimesh
from PIL import Image

W = os.environ.get("RENDER_BASE", ".")
src = W + "/grape_vcol.glb"
out = W + "/grape_final/grape_smooth_vertexcolor.glb"

sc = trimesh.load(src, process=False)
g = trimesh.util.concatenate(list(sc.geometry.values())) if isinstance(sc, trimesh.Scene) else sc
V = np.asarray(g.vertices, dtype=np.float64)
F = np.asarray(g.faces)
C = np.asarray(g.visual.vertex_colors)

m = trimesh.Trimesh(vertices=V, faces=F, process=False, validate=False)
m.visual.vertex_colors = C
N = np.asarray(m.vertex_normals, dtype=np.float64)
print("V", len(V), "F", len(F), "colors", C.shape, "normal mean", round(float(np.linalg.norm(N, axis=1).mean()), 4))
m.export(out, file_type="glb", include_normals=True)

raw = open(out, "rb").read()
clen = struct.unpack("<I", raw[12:16])[0]
js = json.loads(raw[20:20 + clen])
binchunk = raw[20 + clen:]
if not js.get("materials"):
    js["materials"] = [{
        "name": "grape_vcol",
        "pbrMetallicRoughness": {
            "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
            "metallicFactor": 0.0,
            "roughnessFactor": 0.62,
        },
        "doubleSided": True,
    }]
for prim0 in js["meshes"]:
    for pr0 in prim0["primitives"]:
        pr0["material"] = 0
for mat in js.get("materials", []):
    pr = mat.setdefault("pbrMetallicRoughness", {})
    pr["metallicFactor"] = 0.0
    pr["roughnessFactor"] = 0.62
    pr["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
    mat["doubleSided"] = True
nj = json.dumps(js, separators=(",", ":")).encode()
nj += b" " * ((4 - len(nj) % 4) % 4)
body = struct.pack("<II", len(nj), 0x4E4F534A) + nj + binchunk
open(out, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)

raw2 = open(out, "rb").read()
c2 = struct.unpack("<I", raw2[12:16])[0]
js2 = json.loads(raw2[20:20 + c2])
prim = js2["meshes"][0]["primitives"][0]["attributes"]
pr = js2["materials"][0]["pbrMetallicRoughness"]
print("attrs", sorted(prim.keys()), "metallic", pr.get("metallicFactor"), "rough", pr.get("roughnessFactor"),
      "mtl count", len(js2.get("materials", [])))
