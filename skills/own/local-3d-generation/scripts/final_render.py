import os
import numpy as np
import trimesh
import moderngl
from PIL import Image, ImageDraw, ImageFont

W = os.environ.get("RENDER_BASE", ".")
OUT = W + "/grape_final"
ctx = moderngl.create_standalone_context(backend="egl")

VS_UV = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
uniform mat4 u_mvp; uniform mat3 u_nrm; out vec3 v_n; out vec2 v_uv;
void main(){ v_n=normalize(u_nrm*in_nrm); v_uv=in_uv; gl_Position=u_mvp*vec4(in_pos,1.0);}
"""

FS_UV = """
#version 330
in vec3 v_n; in vec2 v_uv; uniform sampler2D u_tex; uniform float u_gain; out vec4 o;
void main(){
  vec3 alb=texture(u_tex,v_uv).rgb; vec3 n=normalize(v_n);
  vec3 L1=normalize(vec3(-0.42,0.52,0.74)); vec3 L2=normalize(vec3(0.68,-0.1,0.4)); vec3 L3=normalize(vec3(0.1,0.3,-0.9));
  float d=0.70*max(dot(n,L1),0.0)+0.22*max(dot(n,L2),0.0)+0.08*max(dot(n,L3),0.0);
  vec3 c=alb*(0.42+0.78*d)*u_gain; c=pow(clamp(c,0.0,1.0), vec3(0.92)); o=vec4(c,1.0);
}
"""

VS_VC = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in vec3 in_col;
uniform mat4 u_mvp; uniform mat3 u_nrm; out vec3 v_n; out vec3 v_c;
void main(){ v_n=normalize(u_nrm*in_nrm); v_c=in_col; gl_Position=u_mvp*vec4(in_pos,1.0);}
"""

FS_VC = """
#version 330
in vec3 v_n; in vec3 v_c; uniform float u_gain; out vec4 o;
void main(){
  vec3 n=normalize(v_n);
  vec3 L1=normalize(vec3(-0.42,0.52,0.74)); vec3 L2=normalize(vec3(0.68,-0.1,0.4)); vec3 L3=normalize(vec3(0.1,0.3,-0.9));
  float d=0.70*max(dot(n,L1),0.0)+0.22*max(dot(n,L2),0.0)+0.08*max(dot(n,L3),0.0);
  vec3 c=v_c*(0.42+0.78*d)*u_gain; c=pow(clamp(c,0.0,1.0), vec3(0.92)); o=vec4(c,1.0);
}
"""

PROG_UV = ctx.program(vertex_shader=VS_UV, fragment_shader=FS_UV)
PROG_VC = ctx.program(vertex_shader=VS_VC, fragment_shader=FS_VC)
SS = 2


def rotm(yaw, pitch):
    cy, sy = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    cp, sp = np.cos(np.radians(pitch)), np.sin(np.radians(pitch))
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], "f4")
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], "f4")
    return Rx @ Ry


def setup(model_path, mode):
    sc = trimesh.load(model_path, process=False)
    g = trimesh.util.concatenate(list(sc.geometry.values())) if isinstance(sc, trimesh.Scene) else sc
    V = np.asarray(g.vertices, "f4")
    N = np.asarray(g.vertex_normals, "f4")
    F = np.asarray(g.faces, "u4")
    V = V - (V.min(0) + V.max(0)) / 2.0
    radius = float(np.abs(V).max())
    ibo = ctx.buffer(F.reshape(-1).astype("u4").tobytes())
    if mode == "uv":
        UV = np.asarray(g.visual.uv, "f4")
        vbo = ctx.buffer(np.hstack([V, N, UV]).astype("f4").tobytes())
        vao = ctx.vertex_array(PROG_UV, [(vbo, "3f 3f 2f", "in_pos", "in_nrm", "in_uv")], index_buffer=ibo)
        d0 = os.path.dirname(model_path)
        tex_path = d0 + "/material_0.png"
        if not os.path.exists(tex_path):
            tex_path = d0 + "/texture_4096.png"
        im = Image.open(tex_path).convert("RGB")
        tex = ctx.texture(im.size, 3, im.tobytes())
        tex.build_mipmaps()
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex.anisotropy = 8.0
        tex.use(0)
        PROG_UV["u_tex"] = 0
        return vao, PROG_UV, radius
    try:
        C = np.asarray(g.visual.vertex_colors)[:, :3].astype("f4") / 255.0
    except AttributeError:
        src = trimesh.load(W + "/grape_vcol.glb", process=False)
        gs = trimesh.util.concatenate(list(src.geometry.values())) if isinstance(src, trimesh.Scene) else src
        C = np.asarray(gs.visual.vertex_colors)[:, :3].astype("f4") / 255.0
        assert len(C) == len(V), (len(C), len(V))
    vbo = ctx.buffer(np.hstack([V, N, C]).astype("f4").tobytes())
    vao = ctx.vertex_array(PROG_VC, [(vbo, "3f 3f 3f", "in_pos", "in_nrm", "in_col")], index_buffer=ibo)
    return vao, PROG_VC, radius


def render(vao, prog, radius, yaw, pitch, Wd, Hd, gain=1.85, bg=(0.905, 0.905, 0.925)):
    w, h = Wd * SS, Hd * SS
    fbo = ctx.framebuffer([ctx.texture((w, h), 3)], ctx.depth_texture((w, h)))
    fbo.use()
    ctx.clear(*bg, 1.0)
    ctx.enable(moderngl.DEPTH_TEST)
    R = rotm(yaw, pitch)
    hh = radius * 1.10
    hw = hh * w / h
    P = np.array([[1 / hw, 0, 0, 0], [0, 1 / hh, 0, 0], [0, 0, -1 / (4 * hh), 0], [0, 0, 0, 1]], "f4")
    M = np.eye(4, dtype="f4")
    M[:3, :3] = R
    prog["u_mvp"].write((P @ M).T.astype("f4").tobytes())
    prog["u_nrm"].write(R.T.astype("f4").tobytes())
    prog["u_gain"].value = gain
    vao.render()
    img = Image.frombytes("RGB", (w, h), fbo.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM)
    img = img.resize((Wd, Hd), Image.LANCZOS)
    fbo.release()
    return img


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


VIEWS = [(0, 0), (35, 16), (90, 0), (20, 80)]
NAMES = ["Front", "Three-quarter", "Side", "Top"]
pad, lab = 14, 42

vao, prog, r = setup(OUT + "/grape_textured_80k.glb", "uv")
tiles_a = [render(vao, prog, r, y, p, 640, 780) for y, p in VIEWS]
sheet = Image.new("RGB", (640 * 2 + pad * 3, (780 + lab) * 2 + pad * 3), (243, 243, 246))
d = ImageDraw.Draw(sheet)
f = font(20)
for i, t in enumerate(tiles_a):
    rr, cc = divmod(i, 2)
    x = pad + cc * (640 + pad)
    y = pad + rr * (780 + lab + pad)
    d.text((x + 2, y + 10), NAMES[i], fill=(70, 70, 80), font=f)
    sheet.paste(t, (x, y + lab))
sheet.save(OUT + "/preview_textured_4views.png")
print("textured sheet ok")

vao2, prog2, r2 = setup(OUT + "/grape_smooth_vertexcolor.glb", "vc")
tiles_b = [render(vao2, prog2, r2, y, p, 640, 780) for y, p in VIEWS]
sheet2 = Image.new("RGB", (640 * 2 + pad * 3, (780 + lab) * 2 + pad * 3), (243, 243, 246))
d2 = ImageDraw.Draw(sheet2)
for i, t in enumerate(tiles_b):
    rr, cc = divmod(i, 2)
    x = pad + cc * (640 + pad)
    y = pad + rr * (780 + lab + pad)
    d2.text((x + 2, y + 10), NAMES[i], fill=(70, 70, 80), font=f)
    sheet2.paste(t, (x, y + lab))
sheet2.save(OUT + "/preview_smooth_4views.png")
print("smooth sheet ok")

cmp_w, cmp_h = 560, 690
comp = Image.new("RGB", (cmp_w * 2 + pad * 3, (cmp_h + lab) * 2 + pad * 3), (243, 243, 246))
dc = ImageDraw.Draw(comp)
fb = font(21)
imgs_l = [render(vao, prog, r, 0, 0, cmp_w, cmp_h), render(vao, prog, r, 35, 16, cmp_w, cmp_h)]
imgs_r = [render(vao2, prog2, r2, 0, 0, cmp_w, cmp_h), render(vao2, prog2, r2, 35, 16, cmp_w, cmp_h)]
for row in range(2):
    y = pad + row * (cmp_h + lab + pad)
    dc.text((pad + 2, y + 10), "Official texture (UV 4096)", fill=(70, 70, 80), font=fb)
    comp.paste(imgs_l[row], (pad, y + lab))
    x2 = pad + cmp_w + pad
    dc.text((x2 + 2, y + 10), "Smoothed vertex color", fill=(70, 70, 80), font=fb)
    comp.paste(imgs_r[row], (x2, y + lab))
comp.save(OUT + "/compare_texture_vs_smooth.png")
print("compare ok")

frames = []
for i in range(24):
    fr = render(vao, prog, r, i * 15, 12, 420, 520)
    frames.append(fr.convert("P", palette=Image.ADAPTIVE, colors=128))
frames[0].save(OUT + "/turntable.gif", save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)
print("ALL DONE")
