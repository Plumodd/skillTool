import os, sys, json, time, argparse
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
os.environ['HF_HUB_DISABLE_XET'] = '1'
import torch, trimesh
import hy3dgen.texgen.pipelines as PL

ap = argparse.ArgumentParser()
ap.add_argument("--mesh", default="grape_low.obj")
ap.add_argument("--out", default="grape_tex_cfg")
ap.add_argument("--tag", default="cfg")
ap.add_argument("--tex", type=int, default=4096)
ap.add_argument("--exp", type=float, default=4.0)
ap.add_argument("--weights", default="1,0.1,0.5,0.1,0.05,0.05")
ap.add_argument("--img", default="grape_rgba.png")
a = ap.parse_args()

W = os.environ.get("RENDER_BASE", ".")
wts = [float(x) for x in a.weights.split(",")]

_o = PL.Hunyuan3DTexGenConfig.__init__
def _p(self, x, y):
    _o(self, x, y)
    self.texture_size = a.tex
    self.bake_exp = a.exp
    self.candidate_view_weights = wts
PL.Hunyuan3DTexGenConfig.__init__ = _p

from hy3dgen.texgen import Hunyuan3DPaintPipeline

print(f"[cfg] tex={a.tex} bake_exp={a.exp} weights={wts} mesh={a.mesh}", flush=True)
mesh = trimesh.load(W + "/" + a.mesh, process=False)
print("      V", len(mesh.vertices), "F", len(mesh.faces), flush=True)

t0 = time.time()
pipe = Hunyuan3DPaintPipeline.from_pretrained('tencent/Hunyuan3D-2')
t1 = time.time()
tex = pipe(mesh, image=W + "/" + a.img)
print("      paint %.1fs" % (time.time() - t1), flush=True)

OUT = W + "/" + a.out
os.makedirs(OUT, exist_ok=True)
tex.export(OUT + f"/{a.tag}.glb")
tex.export(OUT + f"/{a.tag}.obj")
print("DONE", OUT, flush=True)
