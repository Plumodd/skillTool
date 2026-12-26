import os, numpy as np, trimesh, moderngl
from PIL import Image

os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "0")
W = os.environ.get("RENDER_BASE", ".")
TEX = W + "/grape_tex"

sc = trimesh.load(TEX + "/grape_textured.glb")
g = trimesh.util.concatenate([x for x in sc.geometry.values()]) if isinstance(sc, trimesh.Scene) else sc
V = np.asarray(g.vertices, dtype=np.float32)
N = np.asarray(g.vertex_normals, dtype=np.float32)
F = np.asarray(g.faces, dtype=np.uint32)
UV = np.asarray(g.visual.uv, dtype=np.float32)
print("verts", len(V), "tris", len(F))

# 居中
V = V - (V.min(0) + V.max(0)) / 2.0
radius = float(np.abs(V).max())

ctx = moderngl.create_standalone_context(backend="egl")
print("GL:", ctx.info["GL_VERSION"], "|", ctx.info["GL_RENDERER"])

VS = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
uniform mat4 u_mvp; uniform mat3 u_nrm;
out vec3 v_n; out vec2 v_uv;
void main() {
    v_n = normalize(u_nrm * in_nrm);
    v_uv = in_uv;
    gl_Position = u_mvp * vec4(in_pos, 1.0);
}
"""
FS = """
#version 330
in vec3 v_n; in vec2 v_uv;
uniform sampler2D u_tex; uniform float u_gain;
out vec4 f_color;
void main() {
    vec3 alb = texture(u_tex, v_uv).rgb;
    vec3 n = normalize(v_n);
    vec3 L1 = normalize(vec3(-0.42, 0.52, 0.74));
    vec3 L2 = normalize(vec3(0.68, -0.10, 0.40));
    vec3 L3 = normalize(vec3(0.10, 0.30, -0.90));
    float d = 0.70 * max(dot(n, L1), 0.0)
            + 0.22 * max(dot(n, L2), 0.0)
            + 0.08 * max(dot(n, L3), 0.0);
    float amb = 0.42;
    vec3 c = alb * (amb + 0.78 * d) * u_gain;
    c = pow(clamp(c, 0.0, 1.0), vec3(0.92));
    f_color = vec4(c, 1.0);
}
"""
prog = ctx.program(vertex_shader=VS, fragment_shader=FS)

vbo = ctx.buffer(np.hstack([V, N, UV]).astype("f4").tobytes())
ibo = ctx.buffer(F.reshape(-1).astype("u4").tobytes())
vao = ctx.vertex_array(prog, [(vbo, "3f 3f 2f", "in_pos", "in_nrm", "in_uv")], index_buffer=ibo)

im = Image.open(TEX + "/material_0.png").convert("RGB")
tw, th = im.size
tex = ctx.texture((tw, th), 3, im.tobytes())
tex.build_mipmaps()
tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
tex.anisotropy = 8.0
prog["u_tex"] = 0
tex.use(0)

def ortho_y(sc_, aspect):
    hw = sc_ * aspect; hh = sc_
    return np.array([[1/hw, 0, 0, 0], [0, 1/hh, 0, 0], [0, 0, -1/(4*sc_), 0], [0, 0, 0, 1]], dtype="f4")

def rotm(yaw, pitch):
    cy, sy = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    cp, sp = np.cos(np.radians(pitch)), np.sin(np.radians(pitch))
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype="f4")
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], dtype="f4")
    return Rx @ Ry

SS = 2

def render(yaw, pitch, Wd, Hd, zoom=1.0, gain=1.85, bg=(0.90, 0.90, 0.92)):
    w, h = Wd * SS, Hd * SS
    fbo = ctx.framebuffer(color_attachments=[ctx.texture((w, h), 3)],
                          depth_attachment=ctx.depth_texture((w, h)))
    fbo.use()
    ctx.clear(*bg, 1.0)
    ctx.enable(moderngl.DEPTH_TEST)
    R = rotm(yaw, pitch)
    mvp = ortho_y(radius * 1.12 / zoom, w / h) @ np.vstack([np.hstack([R, np.zeros((3, 1), "f4")]), [0, 0, 0, 1]]).astype("f4")
    prog["u_mvp"].write(mvp.T.astype("f4").tobytes())
    prog["u_nrm"].write(R.T.astype("f4").tobytes())
    prog["u_gain"].value = gain
    vao.render()
    data = fbo.read(components=3)
    img = Image.frombytes("RGB", (w, h), data).transpose(Image.FLIP_TOP_BOTTOM)
    if SS != 1:
        img = img.resize((Wd, Hd), Image.LANCZOS)
    fbo.release()
    return img

# 四视图
views = [(0, 0, "front"), (90, 0, "side"), (0, 78, "top"), (35, 16, "three_quarter")]
tiles = []
for yaw, pitch, name in views:
    img = render(yaw, pitch, 620, 760, zoom=1.0)
    img.save(f"{W}/_gl_{name}.png")
    tiles.append(img)
    print("saved", name)
pad = 12
sheet = Image.new("RGB", (620 * 2 + pad * 3, 760 * 2 + pad * 3), (240, 240, 243))
for i, t in enumerate(tiles):
    r, c = divmod(i, 2)
    sheet.paste(t, (pad + c * (620 + pad), pad + r * (760 + pad)))
sheet.save(W + "/grape_preview_4views.png")
print("sheet", sheet.size)

# 转台 GIF
frames = []
for i in range(24):
    frames.append(render(i * 15, 12, 460, 560, zoom=1.0).convert("P", palette=Image.ADAPTIVE, colors=128))
frames[0].save(W + "/grape_turntable.gif", save_all=True, append_images=frames[1:],
               duration=90, loop=0, optimize=True)
print("gif saved")
