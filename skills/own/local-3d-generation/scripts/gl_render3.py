import os
import sys, numpy as np, trimesh, moderngl
from PIL import Image
MDL = sys.argv[1]; TAG = sys.argv[2]
W = os.environ.get("RENDER_BASE", ".")
sc = trimesh.load(MDL, process=False)
g = trimesh.util.concatenate(list(sc.geometry.values())) if isinstance(sc, trimesh.Scene) else sc
V = np.asarray(g.vertices, "f4"); N = np.asarray(g.vertex_normals, "f4"); F = np.asarray(g.faces, "u4")
C = np.asarray(g.visual.vertex_colors)[:, :3].astype("f4") / 255.0
print("V", len(V), "F", len(F), "color mean", C.mean(0).round(3))
V = V - (V.min(0) + V.max(0)) / 2.0; radius = float(np.abs(V).max())
ctx = moderngl.create_standalone_context(backend="egl")
prog = ctx.program(vertex_shader="""#version 330
in vec3 in_pos; in vec3 in_nrm; in vec3 in_col;
uniform mat4 u_mvp; uniform mat3 u_nrm; out vec3 v_n; out vec3 v_c;
void main(){ v_n=normalize(u_nrm*in_nrm); v_c=in_col; gl_Position=u_mvp*vec4(in_pos,1.0);}""",
fragment_shader="""#version 330
in vec3 v_n; in vec3 v_c; uniform float u_gain; out vec4 o;
void main(){ vec3 n=normalize(v_n);
 vec3 L1=normalize(vec3(-0.42,0.52,0.74)), L2=normalize(vec3(0.68,-0.1,0.4)), L3=normalize(vec3(0.1,0.3,-0.9));
 float d=0.70*max(dot(n,L1),0.0)+0.22*max(dot(n,L2),0.0)+0.08*max(dot(n,L3),0.0);
 vec3 c=v_c*(0.42+0.78*d)*u_gain; c=pow(clamp(c,0.0,1.0), vec3(0.92)); o=vec4(c,1.0);}""")
vbo = ctx.buffer(np.hstack([V, N, C]).astype("f4").tobytes()); ibo = ctx.buffer(F.reshape(-1).astype("u4").tobytes())
vao = ctx.vertex_array(prog, [(vbo, "3f 3f 3f", "in_pos", "in_nrm", "in_col")], index_buffer=ibo)
SS = 2
def rotm(yaw, pitch):
    cy, sy = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); cp, sp = np.cos(np.radians(pitch)), np.sin(np.radians(pitch))
    return np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]],"f4") @ np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]],"f4")
def render(yaw, pitch, Wd, Hd, gain=1.85, bg=(0.90,0.90,0.92)):
    w,h = Wd*SS, Hd*SS
    fbo = ctx.framebuffer([ctx.texture((w,h),3)], ctx.depth_texture((w,h)))
    fbo.use(); ctx.clear(*bg,1.0); ctx.enable(moderngl.DEPTH_TEST)
    R = rotm(yaw,pitch); hh = radius*1.12; hw = hh*w/h
    P = np.array([[1/hw,0,0,0],[0,1/hh,0,0],[0,0,-1/(4*hh),0],[0,0,0,1]],"f4")
    M = np.eye(4, dtype="f4"); M[:3,:3] = R
    prog["u_mvp"].write((P@M).T.astype("f4").tobytes()); prog["u_nrm"].write(R.T.astype("f4").tobytes()); prog["u_gain"].value = gain
    vao.render()
    img = Image.frombytes("RGB",(w,h),fbo.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).resize((Wd,Hd), Image.LANCZOS)
    fbo.release(); return img
tiles = []
for yaw, pitch, nm in [(0,0,"front"),(90,0,"side"),(0,78,"top"),(35,16,"tq")]:
    im = render(yaw,pitch,620,760); im.save(f"{W}/_{TAG}_{nm}.png"); tiles.append(im)
pad=12; sheet = Image.new("RGB",(620*2+pad*3,760*2+pad*3),(240,240,243))
for i,t in enumerate(tiles):
    r,c = divmod(i,2); sheet.paste(t,(pad+c*(620+pad),pad+r*(760+pad)))
sheet.save(f"{W}/_{TAG}_sheet.png"); print("saved")
