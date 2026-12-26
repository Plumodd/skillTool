import os
import trimesh, pymeshlab, numpy as np, time

W = os.environ.get("RENDER_BASE", ".")
m = trimesh.load(W + "/grape2_out/shape_raw.glb", process=False)
if isinstance(m, trimesh.Scene):
    m = trimesh.util.concatenate(list(m.geometry.values()))
print("raw V", len(m.vertices), "F", len(m.faces))

# 只保留最大连通块，去掉漂浮碎屑
parts = m.split(only_watertight=False)
parts.sort(key=lambda p: p.area, reverse=True)
big = parts[0]
print("components", len(parts), "-> keep", len(big.vertices), "V", len(big.faces), "F")
big.export(W + "/grape2_out/_clean.obj", file_type="obj")
del m, parts, big

t = time.time()
ms = pymeshlab.MeshSet()
ms.load_new_mesh(W + "/grape2_out/_clean.obj")
print("loaded", ms.current_mesh().vertex_number(), "V", ms.current_mesh().face_number(), "F")
ms.meshing_decimation_quadric_edge_collapse(
    targetfacenum=200000, preservenormal=True, planarquadric=True,
    preserveboundary=True, optimalplacement=True)
print("decimated", ms.current_mesh().vertex_number(), "V", ms.current_mesh().face_number(),
      "F", round(time.time() - t, 1), "s")
ms.save_current_mesh(W + "/grape2_low.obj", save_textures=False)

c = trimesh.load(W + "/grape2_low.obj", process=False)
print("check V", len(c.vertices), "F", len(c.faces), "watertight", c.is_watertight,
      "bounds", c.bounds.round(3).tolist())
