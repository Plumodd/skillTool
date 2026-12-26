import os
import sys
import traceback

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_DISABLE_XET"] = "1"
os.environ["HF_XET"] = "0"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
# 权重已全部缓存到本地，强制离线，避免重复拉取被限速
os.environ["HF_HUB_OFFLINE"] = "1"

WORK = os.environ.get("RENDER_BASE", ".")
IMG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WORK, "grape_rgba.png")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WORK, "grape_tex")
os.makedirs(OUT, exist_ok=True)

from PIL import Image
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
from hy3dgen.texgen import Hunyuan3DPaintPipeline

print("=== loading shape pipeline ===")
shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2")
print("=== generating shape (image=%s) ===" % IMG)
mesh = shape_pipe(image=IMG)[0]
print("shape mesh verts:", len(mesh.vertices) if hasattr(mesh, "vertices") else "n/a")

print("=== loading paint pipeline ===")
paint_pipe = Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2")
try:
    paint_pipe.enable_model_cpu_offload(gpu_id=0, device="cuda")
    print("cpu offload enabled")
except Exception as e:
    print("cpu offload skipped:", e)

print("=== painting texture ===")
textured = paint_pipe(mesh, Image.open(IMG))

glb = os.path.join(OUT, "output_textured.glb")
obj = os.path.join(OUT, "output_textured.obj")
textured.export(glb)
textured.export(obj)
print("=== exported ===")
print(glb)
print(obj)
print("DONE")
