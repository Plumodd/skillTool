import os
import sys, numpy as np, trimesh, moderngl
from PIL import Image

MODEL_DIR = sys.argv[1]
MODEL = MODEL_DIR + "/" + sys.argv[2]
OUT_PREFIX = sys.argv[3]
W = os.environ.get("RENDER_BASE", ".")
sc = trimesh.load(MODEL)
g = trimesh.util.concatenate([x for x in sc.geometry.values()]) if isinstance(sc, trimesh.Scene) else sc
V = np.asarray(g.vertices, dtype=np.float32); N = np.asarray(g.vertex_normals, dtype=np.float32)
F = np.asarray(g.faces, dtype=np.uint32); UV = np.asarray(g.visual.uv, dtype=np.float32)
print(MODEL, "V", len(V), "F", len(F))
V = V - (V.min(0) + V.max(0)) / 2.0
radius = float(np.abs(V).max())

ctx = moderngl.create_standalone_context(backend="egl")
VS = """#version 330
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
uniform mat4 u_mvp; uniform mat3 u_nrm; out vec3 v_n; out vec2 v_uv;
void main(){ v_n = normalize(u_nrm*in_nrm); v_uv = in_uv; gl_Position = u_mvp*vec4(in_pos,1.0); }"""
FS = """#version 330
in vec3 v_n; in vec2 v_uv; uniform sampler2D u_tex; uniform float u_gain; out vec4 f_color;
void main(){
  vec3 alb = texture(u_tex, v_uv).rgb; vec3 n = normalize(v_n);
  vec3 L1=normalize(vec3(-0.42,0.52,0.74)), L2=normalize(vec3(0.68,-0.10,0.40)), L3=normalize(vec3(0.10,0.30,-0.90));
  float d = 0.70*max(dot(n,L1),0.0) + 0.22*max(dot(n,L2),0.0) + 0.08*max(dot(n,L3),0.0);
  vec3 c = alb*(0.42 + 0.78*d)*u_gain; c = pow(clamp(c,0.0,1.0), vec3(0.92)); f_color = vec4(c,1.0);
}"""
prog = ctx.program(vertex_shader=VS, fragment_shader=FS)
vbo = ctx.buffer(np.hstack([V, N, UV]).astype("f4").tobytes())
ibo = ctx.buffer(F.reshape(-1).astype("u4").tobytes())
vao = ctx.vertex_array(prog, [(vbo, "3f 3f 2f", "in_pos", "in_nrm", "in_uv")], index_buffer=ibo)
im = Image.open(MODEL_DIR + "/material_0.png").convert("RGB")
tex = ctx.texture(im.size, 3, im.tobytes()); tex.build_mipmaps()
tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); tex.anisotropy = 8.0
prog["u_tex"] = 0; tex.use(0)
SS = 2

def rotm(yaw, pitch):
    cy, sy = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    cp, sp = np.cos(np.radians(pitch)), np.sin(np.radians(pitch))
    return (np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]],"f4") @ np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]],"f4"))

def render(yaw, pitch, Wd, Hd, gain=1.85, bg=(0.90,0.90,0.92)):
    w, h = Wd*SS, Hd*SS
    fbo = ctx.framebuffer([ctx.texture((w,h),3)], ctx.depth_texture((w,h)))
    fbo.use(); ctx.clear(*bg,1.0); ctx.enable(moderngl.DEPTH_TEST)
    R = rotm(yaw,pitch); asp = w/h; hh = radius*1.12; hw = hh*asp
    P = np.array([[1/hw,0,0,0],[0,1/hh,0,0],[0,0,-1/(4*hh),0],[0,0,0,1]],"f4")
    M = np.eye(4, dtype="f4"); M[:3,:3] = R
    prog["u_mvp"].write((P@M).T.astype("f4").tobytes())
    prog["u_nrm"].write(R.T.astype("f4").tobytes()); prog["u_gain"].value = gain
    vao.render(); data = fbo.read(components=3)
    img = Image.frombytes("RGB",(w,h),data).transpose(Image.FLIP_TOP_BOTTOM).resize((Wd,Hd), Image.LANCZOS)
    fbo.release(); return img

tiles = []
for yaw, pitch, name in [(0,0,"front"),(90,0,"side"),(0,78,"top"),(35,16,"tq")]:
    img = render(yaw, pitch, 620, 760); img.save(f"{W}/_{OUT_PREFIX}_{name}.png"); tiles.append(img)
pad = 12
sheet = Image.new("RGB", (620*2+pad*3, 760*2+pad*3), (240,240,243))
for i,t in enumerate(tiles):
    r,c = divmod(i,2); sheet.paste(t, (pad+c*(620+pad), pad+r*(760+pad)))
sheet.save(f"{W}/_{OUT_PREFIX}_sheet.png"); print("sheet saved")
