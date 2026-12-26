import os
import sys, numpy as np, trimesh, moderngl
from PIL import Image, ImageDraw

MD = sys.argv[1]; MN = sys.argv[2]; TAG = sys.argv[3]
W = os.environ.get("RENDER_BASE", ".")
sc = trimesh.load(MD + "/" + MN, process=False)
g = trimesh.util.concatenate(list(sc.geometry.values())) if isinstance(sc, trimesh.Scene) else sc
V = np.asarray(g.vertices, "f4"); N = np.asarray(g.vertex_normals, "f4"); F = np.asarray(g.faces, "u4")
print("V", len(V), "F", len(F))
V = V - (V.min(0) + V.max(0)) / 2.0
radius = float(np.abs(V).max())

ctx = moderngl.create_standalone_context(backend="egl")
prog = ctx.program(vertex_shader="""#version 330
in vec3 in_pos; in vec3 in_nrm; uniform mat4 u_mvp; uniform mat3 u_nrm; out vec3 v_n;
void main(){ v_n=normalize(u_nrm*in_nrm); gl_Position=u_mvp*vec4(in_pos,1.0);}""",
fragment_shader="""#version 330
in vec3 v_n; out vec4 o;
void main(){ vec3 n=normalize(v_n);
 vec3 L1=normalize(vec3(-0.42,0.52,0.74)), L2=normalize(vec3(0.68,-0.1,0.4));
 float d=0.78*max(dot(n,L1),0.0)+0.22*max(dot(n,L2),0.0);
 float c=0.28+0.72*d; o=vec4(vec3(c)*vec3(0.94,0.92,0.96),1.0);}""")
vbo = ctx.buffer(np.hstack([V, N]).astype("f4").tobytes())
vao = ctx.vertex_array(prog, [(vbo, "3f 3f", "in_pos", "in_nrm")],
                       index_buffer=ctx.buffer(F.reshape(-1).astype("u4").tobytes()))
SS = 2

def rotm(yaw, pitch):
    cy, sy = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    cp, sp = np.cos(np.radians(pitch)), np.sin(np.radians(pitch))
    return (np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]],"f4") @
            np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]],"f4"))

def render(yaw, pitch, Wd, Hd, bg=(0.905,0.905,0.925), fit=1.10):
    w, h = Wd*SS, Hd*SS
    fbo = ctx.framebuffer([ctx.texture((w,h),3)], ctx.depth_texture((w,h)))
    fbo.use(); ctx.clear(*bg,1.0); ctx.enable(moderngl.DEPTH_TEST)
    R = rotm(yaw,pitch); hh = radius*fit; hw = hh*w/h
    P = np.array([[1/hw,0,0,0],[0,1/hh,0,0],[0,0,-1/(4*hh),0],[0,0,0,1]],"f4")
    M = np.eye(4, dtype="f4"); M[:3,:3] = R
    prog["u_mvp"].write((P@M).T.astype("f4").tobytes())
    prog["u_nrm"].write(R.T.astype("f4").tobytes())
    vao.render()
    img = Image.frombytes("RGB",(w,h),fbo.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM)
    img = img.resize((Wd,Hd), Image.LANCZOS); fbo.release(); return img

views = [(0,0,"Front"), (55,10,"45deg"), (90,0,"Side"), (0,0,"Back")]
views[3] = (180, 0, "Back")
TW, TH = 520, 660
tiles = [render(y,p,TW,TH) for y,p,_ in views]
pad = 12
sheet = Image.new("RGB", (TW*4+pad*5, TH+pad*2+30), (243,243,246))
d = ImageDraw.Draw(sheet)
for i,t in enumerate(tiles):
    x = pad + i*(TW+pad)
    d.text((x+2, 8), views[i][2], fill=(70,70,80))
    sheet.paste(t, (x, pad+26))
sheet.save(f"{W}/_clay4_{TAG}.png")
print("saved", f"_clay4_{TAG}.png")
