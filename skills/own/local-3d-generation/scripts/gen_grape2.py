import os, sys, time
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_DISABLE_XET"] = "1"
os.environ["HF_XET"] = "0"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
os.environ["HF_HUB_OFFLINE"] = "1"   # 权重已缓存，强制离线

import torch
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline

W = os.environ.get("RENDER_BASE", ".")
IMG = W + "/grape2_rgba.png"
OUT = W + "/grape2_out"
os.makedirs(OUT, exist_ok=True)

print("[1] load shape pipeline", flush=True)
t0 = time.time()
pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2")
print("    ready %.1fs" % (time.time() - t0), flush=True)

print("[2] generate shape (50 steps, cfg 7.5, octree 384)", flush=True)
t1 = time.time()
mesh = pipe(image=IMG, num_inference_steps=50, guidance_scale=7.5,
            octree_resolution=384, num_chunks=8000)[0]
print("    shape %.1fs -> V %d F %d" % (time.time() - t1, len(mesh.vertices), len(mesh.faces)), flush=True)

mesh.export(OUT + "/shape_raw.glb")
mesh.export(OUT + "/shape_raw.obj")
print("[3] exported", OUT, flush=True)
print("DONE", flush=True)
