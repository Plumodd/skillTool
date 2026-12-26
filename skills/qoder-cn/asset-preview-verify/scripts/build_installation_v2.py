"""Wind-crystal light installation - v13.

Non-destructive: nothing existing is deleted. Default objects are moved into a
hidden collection; all new geometry lives under FG_Installation.
"""
import bpy
import math
import os
import random
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

random.seed(20261029)

# 输出目录锚定本脚本所在目录下的 OUT；复用到其他项目时改成当前项目目录即可
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "OUT", "installation_v13")
PREVIEW = OUT + "/previews/install_v13_a.png"
BLEND = OUT + "/installation_v13.blend"

W, D, H = 6.0, 6.0, 4.35
TUBE = 0.07
SCREEN_H = 2.62
hx, hy = W / 2, D / 2

scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

# remove only objects this script generated on a previous run
_prev = bpy.data.collections.get("FG_Installation")
if _prev:
    for _c in [_prev] + list(_prev.children_recursive):
        for _ob in list(_c.objects):
            bpy.data.objects.remove(_ob, do_unlink=True)

# rebuild the project materials from scratch (the old objects are gone)
for _m in list(bpy.data.materials):
    if _m.name.startswith("FG_"):
        bpy.data.materials.remove(_m)


# ---------------------------------------------------------------- collections
def get_coll(name, parent):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        parent.children.link(c)
    return c


root = get_coll("FG_Installation", scene.collection)
c_frame = get_coll("FG_Frame", root)
c_screen = get_coll("FG_Screens", root)
c_crystal = get_coll("FG_Crystals", root)
c_env = get_coll("FG_Environment", root)
c_light = get_coll("FG_Lights", root)
c_cam = get_coll("FG_Camera", root)

# park the default startup objects instead of deleting the user's data
defaults = get_coll("00_Defaults_Hidden", scene.collection)
for ob in list(bpy.data.objects):
    if ob.type in {'MESH', 'LIGHT', 'CAMERA'} and not ob.name.startswith(("FG_", "Shard", "Thread", "Disc")):
        for uc in list(ob.users_collection):
            uc.objects.unlink(ob)
        defaults.objects.link(ob)
        ob.hide_viewport = True
        ob.hide_render = True
        print("parked default object:", ob.name)


def mesh_object(name, verts, faces, mat, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    return ob


def box(name, size, loc, mat, coll):
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    x, y, z = loc
    verts = [(x - sx, y - sy, z - sz), (x + sx, y - sy, z - sz),
             (x + sx, y + sy, z - sz), (x - sx, y + sy, z - sz),
             (x - sx, y - sy, z + sz), (x + sx, y - sy, z + sz),
             (x + sx, y + sy, z + sz), (x - sx, y + sy, z + sz)]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1),
             (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return mesh_object(name, verts, faces, mat, coll)


def principled(mat):
    return mat.node_tree.nodes["Principled BSDF"]


# ---------------------------------------------------------------- materials
def mat_metal(name="FG_BlackMetal"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (0.010, 0.011, 0.014, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.178
    return m


def mat_floor(name="FG_Floor"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (0.010, 0.012, 0.018, 1)
    b.inputs["Metallic"].default_value = 0.32
    b.inputs["Roughness"].default_value = 0.30
    return m


def mat_screen(name, grape=False):
    """LED wall: near-black panel, bright nebula filaments, star sparkle."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    for n in list(nodes):
        nodes.remove(n)

    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    coord = nodes.new("ShaderNodeTexCoord")

    def noise_layer(map_scale, nscale, detail, distort, power):
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = map_scale
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = nscale
        noise.inputs["Detail"].default_value = detail
        noise.inputs["Roughness"].default_value = 0.6
        noise.inputs["Distortion"].default_value = distort
        pw = nodes.new("ShaderNodeMath")
        pw.operation = 'POWER'
        pw.inputs[1].default_value = power
        pw.use_clamp = True
        links.new(coord.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], pw.inputs[0])
        return pw

    neb = noise_layer((1.0, 0.48, 1.0), 4.2, 12.0, 1.4, 2.1)
    streak = noise_layer((1.7, 0.16, 1.0), 3.0, 8.0, 2.0, 1.6)

    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    if not grape:
        stops = [(0.10, (0.001, 0.002, 0.012, 1)),
                 (0.38, (0.006, 0.018, 0.10, 1)),
                 (0.58, (0.05, 0.11, 0.60, 1)),
                 (0.76, (0.38, 0.46, 0.98, 1)),
                 (0.92, (0.92, 0.96, 1.00, 1))]
    else:
        stops = [(0.10, (0.001, 0.002, 0.010, 1)),
                 (0.38, (0.006, 0.010, 0.05, 1)),
                 (0.58, (0.10, 0.04, 0.30, 1)),
                 (0.76, (0.55, 0.42, 0.18, 1)),
                 (0.92, (0.95, 0.92, 0.70, 1))]
    els[0].position, els[0].color = stops[0]
    els[1].position, els[1].color = stops[-1]
    for pos, col in stops[1:-1]:
        e = els.new(pos)
        e.color = col

    sramp = nodes.new("ShaderNodeValToRGB")
    se = sramp.color_ramp.elements
    se[0].position, se[0].color = 0.50, (0, 0, 0, 1)
    se[1].position, se[1].color = 0.92, (0.42, 0.55, 1.0, 1)
    mid_e = se.new(0.74)
    mid_e.color = (0.05, 0.09, 0.5, 1)

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 70.0
    vramp = nodes.new("ShaderNodeValToRGB")
    vramp.color_ramp.elements[0].position = 0.0
    vramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1)
    vramp.color_ramp.elements[1].position = 0.03
    vramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    vramp.color_ramp.interpolation = 'EASE'

    add = nodes.new("ShaderNodeMixRGB")
    add.blend_type = 'ADD'
    add.inputs["Fac"].default_value = 0.55
    spark = nodes.new("ShaderNodeMixRGB")
    spark.blend_type = 'ADD'
    spark.inputs["Fac"].default_value = 1.0

    links.new(neb.outputs[0], ramp.inputs["Fac"])
    links.new(streak.outputs[0], sramp.inputs["Fac"])
    links.new(coord.outputs["Object"], vor.inputs["Vector"])
    links.new(vor.outputs["Distance"], vramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], add.inputs["Color1"])
    links.new(sramp.outputs["Color"], add.inputs["Color2"])
    links.new(add.outputs["Color"], spark.inputs["Color1"])
    links.new(vramp.outputs["Color"], spark.inputs["Color2"])
    links.new(spark.outputs["Color"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 1.7
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return m


def mat_floor_screen():
    """Same nebula pattern as the walls, but partly lit surface so the top
    downlights can pool on it instead of being swallowed by pure emission."""
    m = M_SCREEN.copy()
    m.name = "FG_FloorScreen"
    nt = m.node_tree
    emit = next(n for n in nt.nodes if n.type == 'EMISSION')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (emit.location[0], emit.location[1] - 260)
    color_src = emit.inputs["Color"].links[0].from_socket
    nt.links.new(color_src, bsdf.inputs["Emission Color"])
    # flat slate base so the downlight pools read; the moving pattern lives
    # in emission only
    bsdf.inputs["Base Color"].default_value = (0.070, 0.076, 0.100, 1)
    bsdf.inputs["Emission Strength"].default_value = 0.45
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.38
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.nodes.remove(emit)
    return m


def mat_crystal(name="FG_Crystal"):
    """Plastic sheet / mirror board: glossy, gradient bottom-blue to top-ice,
    with a per-shard offset so the cluster does not read as one flat colour."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    info = nodes.new("ShaderNodeObjectInfo")
    shift = nodes.new("ShaderNodeMath")
    shift.operation = 'MULTIPLY_ADD'
    shift.inputs[1].default_value = 0.45
    shift.inputs[2].default_value = -0.2
    ramp = nodes.new("ShaderNodeValToRGB")
    lw = nodes.new("ShaderNodeLayerWeight")
    mixc = nodes.new("ShaderNodeMixRGB")

    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.010, 0.035, 0.55, 1)
    els[1].position, els[1].color = 1.0, (0.94, 0.84, 1.00, 1)
    for pos, col in [(0.32, (0.03, 0.10, 0.75, 1)),
                     (0.58, (0.16, 0.30, 1.00, 1)),
                     (0.80, (0.58, 0.60, 1.00, 1))]:
        e = els.new(pos)
        e.color = col

    lw.inputs["Blend"].default_value = 0.42
    mixc.blend_type = 'SCREEN'
    mixc.inputs["Fac"].default_value = 0.16

    links.new(coord.outputs["Generated"], sep.inputs["Vector"])
    links.new(info.outputs["Random"], shift.inputs[0])
    links.new(sep.outputs["Z"], shift.inputs[2])
    links.new(shift.outputs[0], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], mixc.inputs["Color1"])
    links.new(lw.outputs["Facing"], mixc.inputs["Color2"])
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = 'MIX'
    tint.inputs["Fac"].default_value = 0.44
    trand = nodes.new("ShaderNodeValToRGB")
    te = trand.color_ramp.elements
    te[0].position, te[0].color = 0.0, (0.52, 0.62, 1.0, 1)
    te[1].position, te[1].color = 1.0, (1.00, 0.50, 0.80, 1)
    tm = te.new(0.5)
    tm.color = (0.86, 0.62, 0.95, 1)
    links.new(coord.outputs["Generated"], sep.inputs["Vector"])
    links.new(info.outputs["Random"], trand.inputs["Fac"])
    links.new(mixc.outputs["Color"], tint.inputs["Color1"])
    links.new(trand.outputs["Color"], tint.inputs["Color2"])
    links.new(tint.outputs["Color"], b.inputs["Base Color"])
    links.new(tint.outputs["Color"], b.inputs["Emission Color"])

    b.inputs["Metallic"].default_value = 0.50
    b.inputs["Roughness"].default_value = 0.055
    b.inputs["Emission Strength"].default_value = 0.30
    b.inputs["IOR"].default_value = 1.45
    b.inputs["Alpha"].default_value = 0.60
    for _k, _v in (("Coat Weight", 0.45), ("Coat Roughness", 0.03),
                   ("Specular IOR Level", 0.75)):
        if _k in b.inputs:
            b.inputs[_k].default_value = _v
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = 'BLENDED'
    if hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True
    return m


def mat_mirror(name="FG_Mirror"):
    """Small silver mirror boards mixed into the canopy: real specular glints."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (0.80, 0.76, 0.88, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.045
    b.inputs["Emission Color"].default_value = (0.45, 0.40, 0.62, 1)
    b.inputs["Emission Strength"].default_value = 0.10
    for _k, _v in (("Coat Weight", 0.6), ("Coat Roughness", 0.02)):
        if _k in b.inputs:
            b.inputs[_k].default_value = _v
    return m


def mat_chrome_disc(name="FG_MirrorDisc"):
    """Polished chrome for the little round accents: bright, sharp, never black."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (0.94, 0.95, 1.0, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.025
    b.inputs["Emission Color"].default_value = (0.62, 0.66, 0.85, 1)
    b.inputs["Emission Strength"].default_value = 0.35
    for _k, _v in (("Coat Weight", 0.7), ("Coat Roughness", 0.015)):
        if _k in b.inputs:
            b.inputs[_k].default_value = _v
    return m


def mat_backdrop(name="FG_Backdrop"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    for n in list(nodes):
        nodes.remove(n)
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    ramp = nodes.new("ShaderNodeValToRGB")
    vor = nodes.new("ShaderNodeTexVoronoi")
    vramp = nodes.new("ShaderNodeValToRGB")
    add = nodes.new("ShaderNodeMixRGB")

    noise.inputs["Scale"].default_value = 4.0
    noise.inputs["Detail"].default_value = 9.0
    noise.inputs["Distortion"].default_value = 1.1
    vor.inputs["Scale"].default_value = 120.0

    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (0.002, 0.003, 0.012, 1)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.020, 0.030, 0.105, 1)

    vramp.color_ramp.elements[0].position = 0.0
    vramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    vramp.color_ramp.elements[1].position = 0.02
    vramp.color_ramp.elements[1].color = (0.35, 0.45, 0.95, 1)

    add.blend_type = 'ADD'
    add.inputs["Fac"].default_value = 0.6

    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    links.new(coord.outputs["Object"], vor.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(vor.outputs["Distance"], vramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], add.inputs["Color1"])
    links.new(vramp.outputs["Color"], add.inputs["Color2"])
    links.new(add.outputs["Color"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 0.10
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return m


def mat_band(name="FG_BackBand"):
    """Long distant LED guide wall: soft vertical blue-violet wash, a little
    low-frequency cloud drift and sparse star points (no busy marble)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    for n in list(nodes):
        nodes.remove(n)

    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 0.35)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.55
    noise.inputs["Distortion"].default_value = 0.6
    cloud = nodes.new("ShaderNodeValToRGB")
    ce = cloud.color_ramp.elements
    ce[0].position, ce[0].color = 0.30, (0.30, 0.36, 0.60, 1)
    ce[1].position, ce[1].color = 0.72, (1.0, 1.0, 1.0, 1)

    sep = nodes.new("ShaderNodeSeparateXYZ")
    grad = nodes.new("ShaderNodeValToRGB")
    ge = grad.color_ramp.elements
    ge[0].position, ge[0].color = 0.0, (0.002, 0.003, 0.020, 1)
    ge[1].position, ge[1].color = 1.0, (0.130, 0.070, 0.300, 1)
    for pos, col in [(0.35, (0.008, 0.012, 0.070, 1)),
                     (0.70, (0.050, 0.035, 0.180, 1))]:
        e = ge.new(pos)
        e.color = col

    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = 'MULTIPLY'
    mix.inputs["Fac"].default_value = 1.0

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 55.0
    vramp = nodes.new("ShaderNodeValToRGB")
    vramp.color_ramp.elements[0].position = 0.0
    vramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    vramp.color_ramp.elements[1].position = 0.016
    vramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    vramp.color_ramp.interpolation = 'EASE'
    stars = nodes.new("ShaderNodeMixRGB")
    stars.blend_type = 'ADD'
    stars.inputs["Fac"].default_value = 0.55

    links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], cloud.inputs["Fac"])
    links.new(coord.outputs["Generated"], sep.inputs["Vector"])
    links.new(sep.outputs["Z"], grad.inputs["Fac"])
    links.new(grad.outputs["Color"], mix.inputs["Color1"])
    links.new(cloud.outputs["Color"], mix.inputs["Color2"])
    links.new(coord.outputs["Generated"], vor.inputs["Vector"])
    links.new(vor.outputs["Distance"], vramp.inputs["Fac"])
    links.new(mix.outputs["Color"], stars.inputs["Color1"])
    links.new(vramp.outputs["Color"], stars.inputs["Color2"])
    links.new(stars.outputs["Color"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 0.55
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return m


M_METAL = mat_metal()
M_FLOOR = mat_floor()
M_SCREEN = mat_screen("FG_ScreenNebula")
M_SCREEN2 = mat_screen("FG_ScreenGrape", grape=True)
M_CRYSTAL = mat_crystal()
M_MIRROR = mat_mirror()
M_CHROME = mat_chrome_disc()
M_BACK = mat_backdrop()
M_BAND = mat_band()
M_FLOOR_SCREEN = mat_floor_screen()


def mat_screen_glow(name="FG_ScreenGlow"):
    """Wall LED that shares the floor screen's colour: the same nebula palette,
    lifted out of the near-black and raised to a soft violet glow."""
    m = M_FLOOR_SCREEN.copy()
    m.name = name
    b = principled(m)
    b.inputs["Emission Strength"].default_value = 0.90
    ramp = next(n for n in m.node_tree.nodes
                if n.type == 'VALTORGB' and len(n.color_ramp.elements) == 5)
    for el, col in zip(ramp.color_ramp.elements,
                       [(0.006, 0.006, 0.045, 1), (0.020, 0.028, 0.170, 1),
                        (0.10, 0.12, 0.58, 1), (0.44, 0.40, 0.97, 1),
                        (0.93, 0.93, 1.00, 1)]):
        el.color = col
    return m


M_SCREEN_GLOW = mat_screen_glow()

# ---------------------------------------------------------------- environment
mesh_object("FG_Floor", [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)],
            [(0, 1, 2, 3)], M_FLOOR, c_env)
box("FG_BackWall", (64, 0.15, 18), (0, 22, 8), M_BACK, c_env)
box("FG_LeftWall", (0.15, 64, 18), (-24, 0, 8), M_BACK, c_env)
box("FG_RightWall", (0.15, 64, 18), (24, 0, 8), M_BACK, c_env)

# one long LED backdrop band across the back (the red-arrow reference):
# it runs well past both sides of the pavilion and reads as a guide wall
mesh_object("FG_BackBand",
            [(-30.0, 21.4, 0.05), (30.0, 21.4, 0.05),
             (30.0, 21.4, 9.2), (-30.0, 21.4, 9.2)],
            [(0, 1, 2, 3)], M_BAND, c_env)

# ---------------------------------------------------------------- plan
# Regular pentagon, five equal sides. Four of them carry screens; the fifth
# (the front side) is simply not built - that missing side is the entrance.
PENT_R = 4.25
PENT = [(PENT_R * math.cos(math.radians(234 + 72 * k)),
         PENT_R * math.sin(math.radians(234 + 72 * k))) for k in range(5)]
EDGES = [(PENT[k], PENT[(k + 1) % 5]) for k in range(5)]
ENTRANCE = 0                      # edge 0 = front, left out
CEIL_Z = H - 0.16


def add_quad_uv(ob):
    """0-1 UVs on a single-quad panel so video textures map cleanly."""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uvs = me.uv_layers.active.data
    coords = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for i, uv in enumerate(uvs):
        if i < 4:
            uv.uv = coords[i]


def panel_quad(name, p0, p1, z0, z1, mat):
    """Screen panel between two plan points, with clean 0-1 UVs."""
    verts = [(p0[0], p0[1], z0), (p1[0], p1[1], z0),
             (p1[0], p1[1], z1), (p0[0], p0[1], z1)]
    ob = mesh_object(name, verts, [(0, 1, 2, 3)], mat, c_screen)
    add_quad_uv(ob)
    return ob


def beam_between(name, p0, p1, height, thick, z, mat, coll):
    """Thin metal member running from p0 to p1 in plan, centred on z."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return None
    sx, sy, sz = L / 2, thick / 2, height / 2
    verts = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1),
             (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    ob = mesh_object(name, verts, faces, mat, coll)
    ob.location = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, z)
    ob.rotation_euler = (0, 0, math.atan2(dy, dx))
    return ob


def inset_poly(poly, factor):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    return [(cx + (p[0] - cx) * factor, cy + (p[1] - cy) * factor) for p in poly]


def clip_line(poly, axis, value):
    """[min,max] of x=value (axis=0) or y=value (axis=1) inside a convex poly."""
    hits = []
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        av, bv = a[axis], b[axis]
        if (av - value) * (bv - value) < 0:
            t = (value - av) / (bv - av)
            hits.append(a[1 - axis] + (b[1 - axis] - a[1 - axis]) * t)
    if len(hits) < 2:
        return None
    return (min(hits), max(hits))


def prism(name, ring, z0, z1, mat, coll):
    n = len(ring)
    verts = [(p[0], p[1], z0) for p in ring] + [(p[0], p[1], z1) for p in ring]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for k in range(n):
        faces.append((k, (k + 1) % n, n + (k + 1) % n, n + k))
    return mesh_object(name, verts, faces, mat, coll)


# ---------------------------------------------------------------- frame
for i, p in enumerate(PENT):
    box(f"FG_Post_{i}", (TUBE, TUBE, H), (p[0], p[1], H / 2), M_METAL, c_frame)

for i, (p0, p1) in enumerate(EDGES):
    beam_between(f"FG_RingTop_{i}", p0, p1, TUBE * 0.9, TUBE * 0.9, H,
                 M_METAL, c_frame)
    if i != ENTRANCE:
        beam_between(f"FG_RingMid_{i}", p0, p1, TUBE * 0.9, TUBE * 0.9,
                     SCREEN_H + 0.08, M_METAL, c_frame)
        beam_between(f"FG_RingBase_{i}", p0, p1, TUBE * 0.9, TUBE * 0.9,
                     TUBE / 2, M_METAL, c_frame)

# ceiling plate: the pieces hang from beams mounted under this roof
M_ROOF = bpy.data.materials.get("FG_Roof") or bpy.data.materials.new("FG_Roof")
M_ROOF.use_nodes = True
_rb = principled(M_ROOF)
_rb.inputs["Base Color"].default_value = (0.018, 0.02, 0.028, 1)
_rb.inputs["Metallic"].default_value = 0.6
_rb.inputs["Roughness"].default_value = 0.32
ROOF_RING = inset_poly(PENT, 0.985)
prism("FG_Roof", ROOF_RING, H - 0.075, H - 0.03, M_ROOF, c_frame)

# suspended ceiling: beams clipped to the plan, every hanging piece anchors here
CEIL_SEGMENTS = []
CEIL_STEP = 1.58
for i in range(-2, 3):
    x = i * CEIL_STEP
    seg = clip_line(ROOF_RING, 0, x)
    if seg and seg[1] - seg[0] > 0.35:
        beam_between(f"FG_CeilBeamX{i:+d}", (x, seg[0]), (x, seg[1]),
                     TUBE * 0.62, TUBE * 0.5, CEIL_Z, M_METAL, c_frame)
        CEIL_SEGMENTS.append(((x, seg[0]), (x, seg[1])))
for i in range(-2, 3):
    y = i * CEIL_STEP
    seg = clip_line(ROOF_RING, 1, y)
    if seg and seg[1] - seg[0] > 0.35:
        beam_between(f"FG_CeilBeamY{i:+d}", (seg[0], y), (seg[1], y),
                     TUBE * 0.5, TUBE * 0.62, CEIL_Z, M_METAL, c_frame)
        CEIL_SEGMENTS.append(((seg[0], y), (seg[1], y)))

# ---------------------------------------------------------------- screens
# four screens, one per built edge; the gap between the two front posts is it
SCREEN_MATS = {1: M_SCREEN_GLOW, 2: M_SCREEN_GLOW, 3: M_SCREEN_GLOW, 4: M_SCREEN_GLOW}
for i, (p0, p1) in enumerate(EDGES):
    if i == ENTRANCE:
        continue
    d = (p1[0] - p0[0], p1[1] - p0[1])
    L = math.hypot(d[0], d[1])
    ux, uy = d[0] / L, d[1] / L
    nx, ny = uy, -ux                      # outward normal of a CCW edge
    a = (p0[0] + ux * 0.015 - nx * 0.055, p0[1] + uy * 0.015 - ny * 0.055)
    b = (p1[0] - ux * 0.015 - nx * 0.055, p1[1] - uy * 0.015 - ny * 0.055)
    panel_quad(f"FG_ScreenPanel_{i}", a, b, 0.09, SCREEN_H, SCREEN_MATS[i])
    n_seg = max(4, round(L / 1.2))
    for k in range(n_seg + 1):
        t = k / n_seg
        px = a[0] + (b[0] - a[0]) * t
        py = a[1] + (b[1] - a[1]) * t
        box(f"FG_Mullion_{i}_{k}", (0.048, 0.048, SCREEN_H),
            (px, py, SCREEN_H / 2), M_METAL, c_screen)
    beam_between(f"FG_ScreenHead_{i}", a, b, 0.05, 0.05, SCREEN_H + 0.02,
                 M_METAL, c_screen)
    beam_between(f"FG_ScreenSill_{i}", a, b, 0.05, 0.05, 0.09,
                 M_METAL, c_screen)

print("pentagon side %.2f m, entrance width %.2f m, %d screens, %d ceiling beams"
      % (2 * PENT_R * math.sin(math.radians(36)), math.dist(PENT[0], PENT[1]),
         len(EDGES) - 1, len(CEIL_SEGMENTS)))


# ---------------------------------------------------------------- floor screen
# fifth screen lying on the ground inside the pavilion, framed by a thin trim
FLOOR_RING = inset_poly(PENT, 0.93)
_fs = mesh_object("FG_FloorScreen", [(p[0], p[1], 0.016) for p in FLOOR_RING],
                  [tuple(range(len(FLOOR_RING)))], M_FLOOR_SCREEN, c_screen)
M_EDGE = bpy.data.materials.get("FG_EdgeGlow") or bpy.data.materials.new("FG_EdgeGlow")
M_EDGE.use_nodes = True
_eb = principled(M_EDGE)
_eb.inputs["Base Color"].default_value = (0.20, 0.50, 1.0, 1)
_eb.inputs["Emission Color"].default_value = (0.30, 0.60, 1.0, 1)
_eb.inputs["Emission Strength"].default_value = 3.0
for k in range(5):
    beam_between(f"FG_FloorScreenTrim_{k}", FLOOR_RING[k], FLOOR_RING[(k + 1) % 5],
                 0.026, 0.032, 0.016, M_METAL, c_screen)
    beam_between(f"FG_FloorEdgeGlow_{k}", FLOOR_RING[k], FLOOR_RING[(k + 1) % 5],
                 0.008, 0.035, 0.030, M_EDGE, c_screen)



# ---------------------------------------------------------------- crystals
M_THREAD = bpy.data.materials.get("FG_Thread") or bpy.data.materials.new("FG_Thread")
M_THREAD.use_nodes = True
tb = principled(M_THREAD)
tb.inputs["Base Color"].default_value = (0.55, 0.6, 0.72, 1)
tb.inputs["Metallic"].default_value = 1.0
tb.inputs["Roughness"].default_value = 0.35
tb.inputs["Emission Color"].default_value = (0.25, 0.3, 0.5, 1)
tb.inputs["Emission Strength"].default_value = 0.6


def hang(name, x, y, top_z, bottom_z):
    length = top_z - bottom_z
    if length <= 0.02:
        return
    r, seg = 0.0042, 6
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.append((x + r * math.cos(a), y + r * math.sin(a), bottom_z))
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.append((x + r * math.cos(a), y + r * math.sin(a), top_z))
    faces = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    return mesh_object(name, verts, faces, M_THREAD, c_crystal)


def shard(name, w, h, mat=M_CRYSTAL):
    pts = [(random.uniform(-0.06, 0.06) * w, h * 0.5),
           (w * random.uniform(0.34, 0.56), h * random.uniform(0.0, 0.24)),
           (w * random.uniform(-0.14, 0.2), -h * 0.5),
           (-w * random.uniform(0.3, 0.56), h * random.uniform(-0.26, 0.08))]
    verts = [(px, random.uniform(-0.02, 0.02), pz) for px, pz in pts]
    return mesh_object(name, verts, [(0, 1, 2, 3)], mat, c_crystal)


def ribbon(name, w, h, mat=M_CRYSTAL):
    """Long narrow strip with a soft S-bend, like a hanging plastic streamer."""
    rows = 7
    verts = []
    for k in range(rows):
        t = k / (rows - 1)
        z = h * (0.5 - t)
        xo = math.sin(t * math.pi) * w * 0.75
        verts.append((xo - w / 2, random.uniform(-0.015, 0.015), z))
        verts.append((xo + w / 2, random.uniform(-0.015, 0.015), z))
    faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(rows - 1)]
    return mesh_object(name, verts, faces, mat, c_crystal)


def disc(name, r, seg=24, mat=M_CRYSTAL):
    verts = [(r * math.cos(2 * math.pi * k / seg),
              r * math.sin(2 * math.pi * k / seg), 0.0) for k in range(seg)]
    return mesh_object(name, verts, [tuple(range(seg))], mat, c_crystal)


_BEAM_TOTAL = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in CEIL_SEGMENTS)


def even_point_on_beam(i, n):
    """Spread anchors by arc length so the canopy has no bald patches."""
    target = (i + random.uniform(0.2, 0.8)) / n * _BEAM_TOTAL
    acc = 0.0
    for a, b in CEIL_SEGMENTS:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if acc + L >= target:
            u = min(max((target - acc) / L, 0.16), 0.84)
            return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        acc += L
    a, b = CEIL_SEGMENTS[-1]
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def clearance(x, y):
    """Distance from a plan point to the nearest pentagon side."""
    d = 1e9
    for k in range(5):
        a, b = PENT[k], PENT[(k + 1) % 5]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        nx, ny = dy / L, -dx / L
        d = min(d, -((x - a[0]) * nx + (y - a[1]) * ny))
    return d


# spotlight fixtures sit just inside every edge midpoint; the canopy keeps
# clear of them, so their position is known before the pieces are placed
FX_Z = CEIL_Z - 0.42
FIX_PLAN = []
for k in range(5):
    p0, p1 = EDGES[k]
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = uy, -ux                       # outward normal
    FIX_PLAN.append((mx + ux * 0.35 - nx * 0.62, my + uy * 0.35 - ny * 0.62))


def world_bvh(ob):
    mw = Matrix.Translation(ob.location) @ ob.rotation_euler.to_matrix().to_4x4()
    vs = [mw @ v.co for v in ob.data.vertices]
    fs = [tuple(p.vertices) for p in ob.data.polygons]
    return BVHTree.FromPolygons(vs, fs, all_triangles=False), vs


def drop_object(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)


N = 215
placed = 0
kinds = {"shard": 0, "ribbon": 0, "disc": 0}
mirror_count = 0
accepted = []          # {'bvh': BVH, 'bb': (min, max), 'thr': (x, y, z0, z1)}
thread_lens = []

for i in range(N):
    x, y = even_point_on_beam(i, N)
    cl = clearance(x, y)
    if cl < 0.30:
        continue
    for attempt in range(6):
        kind = random.choices(("shard", "ribbon", "disc"), (0.55, 0.25, 0.20))[0]
        tlen = random.uniform(0.10, 0.55)      # short drop, randomised per piece
        top = CEIL_Z - 0.04 - tlen
        h_cap = min(1.15, top - 2.70)          # keep the floor path clear
        if h_cap < 0.24:
            break
        if kind == "disc":
            r = min(random.uniform(0.11, 0.30), 0.5 * h_cap,
                    max(cl - 0.16, 0.05))
            if r < 0.105:
                continue
            h = w = 2 * r
        elif kind == "ribbon":
            h = min(random.uniform(0.55, 1.10), h_cap)
            if h < 0.40:
                continue
            w = random.uniform(0.09, 0.17)
        else:
            h = random.uniform(0.30, 0.85)
            if random.random() < 0.15:
                h *= 1.4
            h = min(h, h_cap)
            if h < 0.26:
                continue
            w = h * random.uniform(0.44, 0.76)
        # horizontal footprint, including the tilt of the sheet
        foot = 2 * r if kind == "disc" else w + (0.20 if kind == "ribbon" else 0.30) * h
        if 0.5 * foot > cl - 0.12:
            continue
        if kind == "disc":
            rot = (math.pi / 2 + math.radians(random.uniform(-16, 16)),
                   math.radians(random.uniform(-14, 14)),
                   math.radians(random.uniform(0, 360)))
        elif kind == "ribbon":
            rot = (math.radians(random.uniform(-10, 10)),
                   math.radians(random.uniform(-14, 14)),
                   math.radians(random.uniform(0, 360)))
        else:
            rot = (math.radians(random.uniform(-14, 14)),
                   math.radians(random.uniform(-18, 18)),
                   math.radians(random.uniform(0, 360)))
        # every small round piece is polished chrome: they catch the glints and
        # read as little silver accents among the translucent sheets
        small_disc = kind == "disc" and r <= 0.18
        use_mirror = random.random() < 0.24
        if small_disc:
            mat = M_CHROME
        else:
            mat = M_MIRROR if use_mirror else M_CRYSTAL
        if kind == "disc":
            ob = disc(f"Disc_{i}", r, mat=mat)
        elif kind == "ribbon":
            ob = ribbon(f"Ribbon_{i}", w, h, mat=mat)
        else:
            ob = shard(f"Shard_{i}", w, h, mat=mat)
        ob.rotation_euler = rot
        R = Euler(rot).to_matrix()
        if kind == "disc":
            att = max((Vector((r * math.cos(2 * math.pi * j / 24),
                               r * math.sin(2 * math.pi * j / 24), 0.0))
                       for j in range(24)), key=lambda v: (R @ v).z)
        else:
            att = Vector((0.0, 0.0, h * 0.5))
        ob.location = Vector((x, y, top)) - R @ att

        bvh, vs = world_bvh(ob)
        bb = (Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs))),
              Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs))))

        bad = False
        for fx, fy in FIX_PLAN:
            if (bb[0].x - 0.10 < fx < bb[1].x + 0.10 and
                    bb[0].y - 0.10 < fy < bb[1].y + 0.10):
                bad = True
                break
        if not bad:
            for rec in accepted:
                if rec["bvh"].overlap(bvh):
                    bad = True
                    break
                tx, ty, tz0, tz1 = rec["thr"]
                abb = rec["bb"]
                # an existing thread must not pierce this new sheet
                if (bb[0].x - 0.012 < tx < bb[1].x + 0.012 and
                        bb[0].y - 0.012 < ty < bb[1].y + 0.012 and
                        tz0 < bb[1].z and tz1 > bb[0].z):
                    bad = True
                    break
                # this sheet's own thread must not pierce existing sheets
                if (abb[0].x - 0.012 < x < abb[1].x + 0.012 and
                        abb[0].y - 0.012 < y < abb[1].y + 0.012 and
                        top < abb[1].z and CEIL_Z - 0.02 > abb[0].z):
                    bad = True
                    break
        if bad:
            drop_object(ob)
            continue

        hang(f"Thread_{i}", x, y, CEIL_Z - 0.02, top)
        # anchor clip clamped onto the beam
        box(f"FG_Clip_{i}", (0.06, 0.06, 0.035), (x, y, CEIL_Z - 0.02),
            M_METAL, c_crystal)
        accepted.append({"bvh": bvh, "bb": bb,
                         "thr": (x, y, top, CEIL_Z - 0.02)})
        thread_lens.append(CEIL_Z - 0.02 - top)
        kinds[kind] += 1
        mirror_count += use_mirror
        placed += 1
        break

print("hanging pieces placed:", placed, kinds, "| mirror:", mirror_count,
      "| thread %.2f-%.2f m" % (min(thread_lens), max(thread_lens)))

# ---------------------------------------------------------------- lights
def light_object(name, data):
    ob = bpy.data.objects.new(name, data)
    c_light.objects.link(ob)
    return ob


def area(name, loc, rot, size, power, color):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy, ld.color = power, color
    ld.shape, ld.size, ld.size_y = 'RECTANGLE', size[0], size[1]
    ob = light_object(name, ld)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def spot(name, loc, target, power, color, angle=42, blend=0.6):
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.energy, ld.color = power, color
    ld.spot_size, ld.spot_blend = math.radians(angle), blend
    ob = light_object(name, ld)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def point(name, loc, power, color, radius=1.2):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy, ld.color = power, color
    ld.shadow_soft_size = radius
    ob = light_object(name, ld)
    ob.location = loc
    return ob


point("FG_SpillLeft", (-3.3, 0.8, 1.7), 40, (0.30, 0.45, 1.0), 1.2)
point("FG_SpillBack", (0.3, 3.0, 1.8), 50, (0.38, 0.50, 1.0), 1.3)
point("FG_SpillRight", (3.2, 0.5, 1.6), 32, (0.55, 0.40, 1.0), 1.1)


# --- track spotlights clamped to the top frame, aimed down through the canopy
def cylinder(name, radius, z0, z1, mat, coll, seg=16):
    verts = []
    for z in (z0, z1):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((radius * math.cos(a), radius * math.sin(a), z))
    faces = [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))]
    for i in range(seg):
        faces.append((i, (i + 1) % seg, seg + (i + 1) % seg, seg + i))
    return mesh_object(name, verts, faces, mat, coll)


M_LENS = bpy.data.materials.get("FG_Lens") or bpy.data.materials.new("FG_Lens")
M_LENS.use_nodes = True
_lb = principled(M_LENS)
_lb.inputs["Base Color"].default_value = (0.85, 0.9, 1.0, 1)
_lb.inputs["Emission Color"].default_value = (0.78, 0.86, 1.0, 1)
_lb.inputs["Emission Strength"].default_value = 12.0
_lb.inputs["Roughness"].default_value = 0.22

for k in range(5):
    fx, fy = FIX_PLAN[k]
    loc = (fx, fy, FX_Z)
    # widest beam (80 deg) aimed far below the floor: the floor crosses the
    # cone mid-way, so each lamp covers a huge, even pool instead of a hot spot
    tgt = (fx * 0.45, fy * 0.45, -25.0)
    col = (0.80, 0.72, 1.0) if k % 2 == 0 else (1.0, 0.55, 0.82)

    body = cylinder(f"FG_FixBody_{k}", 0.072, 0.06, 0.36, M_METAL, c_frame)
    rim = cylinder(f"FG_FixRim_{k}", 0.088, 0.0, 0.06, M_METAL, c_frame)
    stem = cylinder(f"FG_FixStem_{k}", 0.016, 0.36, (H - 0.075) - FX_Z,
                    M_METAL, c_frame)
    lens = cylinder(f"FG_FixLens_{k}", 0.058, -0.014, 0.004, M_LENS, c_frame)
    _rot = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    for ob in (body, rim, stem, lens):
        ob.location = loc
        ob.rotation_euler = _rot

    _dir = (Vector(tgt) - Vector(loc)).normalized()
    sp_loc = tuple(Vector(loc) + _dir * 0.09)   # clear of the housing lens
    sp = spot(f"FG_FixSpot_{k}", sp_loc, tgt, 2600, col, angle=80, blend=0.90)
    try:
        sp.data.shadow_soft_size = 0.04
    except Exception:
        pass

# ---------------------------------------------------------------- cameras
# three small box cameras on the rear post and the two entrance posts, aimed
# down at the middle of the floor screen
c_units = get_coll("FG_Cameras", root)

M_CAMBODY = bpy.data.materials.get("FG_CamBody") or bpy.data.materials.new("FG_CamBody")
M_CAMBODY.use_nodes = True
_cbb = principled(M_CAMBODY)
_cbb.inputs["Base Color"].default_value = (0.40, 0.41, 0.44, 1)
_cbb.inputs["Metallic"].default_value = 0.35
_cbb.inputs["Roughness"].default_value = 0.38

M_CAMGLASS = bpy.data.materials.get("FG_CamGlass") or bpy.data.materials.new("FG_CamGlass")
M_CAMGLASS.use_nodes = True
_cgb = principled(M_CAMGLASS)
_cgb.inputs["Base Color"].default_value = (0.010, 0.014, 0.030, 1)
_cgb.inputs["Metallic"].default_value = 0.65
_cgb.inputs["Roughness"].default_value = 0.035


def local_box(name, size, mat, coll):
    """Box centred on its own origin, so rotation can be applied cleanly."""
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    verts = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1),
             (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return mesh_object(name, verts, faces, mat, coll)


CAM_Z = 2.82
CAM_TARGET = Vector((0.0, 0.0, 0.55))
CAM_POSTS = [PENT[0], PENT[1], PENT[3]]
for cidx, post in enumerate(CAM_POSTS):
    n = Vector((-post[0], -post[1], 0.0)).normalized()   # inwards
    base = Vector((post[0], post[1], CAM_Z))
    body_c = base + n * 0.21
    aim = (CAM_TARGET - body_c).normalized()
    rot = aim.to_track_quat('Y', 'Z').to_euler()

    # wall plate + short arm off the post
    box(f"FG_Cam{cidx}_Plate", (0.060, 0.060, 0.110),
        (base + n * 0.060), M_METAL, c_units)
    box(f"FG_Cam{cidx}_Arm", (0.080, 0.080, 0.050),
        (base + n * 0.115 - Vector((0.0, 0.0, 0.005))), M_METAL, c_units)

    body = local_box(f"FG_Cam{cidx}_Body", (0.085, 0.190, 0.075),
                     M_CAMBODY, c_units)
    body.location = body_c
    body.rotation_euler = rot

    visor = local_box(f"FG_Cam{cidx}_Visor", (0.095, 0.090, 0.007),
                      M_METAL, c_units)
    visor.location = body_c + rot.to_matrix() @ Vector((0.0, 0.052, 0.048))
    visor.rotation_euler = rot

    barrel = cylinder(f"FG_Cam{cidx}_Lens", 0.026, 0.0, 0.050,
                      M_METAL, c_units)
    barrel.location = body_c + aim * 0.095
    barrel.rotation_euler = aim.to_track_quat('Z', 'Y').to_euler()

    glass = cylinder(f"FG_Cam{cidx}_Glass", 0.020, 0.0, 0.006,
                     M_CAMGLASS, c_units)
    glass.location = body_c + aim * 0.144
    glass.rotation_euler = aim.to_track_quat('Z', 'Y').to_euler()

print("cameras placed:", len(CAM_POSTS), "at z %.2f, aimed at" % CAM_Z,
      tuple(round(v, 2) for v in CAM_TARGET))

# low-intensity tint lamps inside the canopy: rose / violet / ice, so the
# hanging pieces pick up the blue-purple-pink gradient of the reference
point("FG_TintRose", (1.6, 1.4, 3.4), 38, (1.0, 0.45, 0.75), 1.4)
point("FG_TintViolet", (-1.8, 1.8, 3.3), 20, (0.55, 0.40, 1.0), 1.5)
point("FG_TintIce", (-0.4, -1.6, 3.2), 12, (0.55, 0.85, 1.0), 1.2)

area("FG_GlintA", (-2.6, -2.4, CEIL_Z - 0.10), (0, 0, 0), (1.0, 1.0), 55, (0.85, 0.88, 1.0))
area("FG_GlintB", (2.6, -1.2, CEIL_Z - 0.10), (0, 0, 0), (1.0, 1.0), 48, (0.8, 0.85, 1.0))
area("FG_GlintC", (0.6, 2.2, CEIL_Z - 0.14), (0, 0, 0), (1.2, 1.2), 42, (1.0, 0.62, 0.86))
area("FG_Key", (-8.4, -10.0, 4.4), (math.radians(78), 0, math.radians(-34)),
     (6, 5), 55, (0.55, 0.62, 1.0))
area("FG_Rim", (4.2, 10.0, 4.6), (math.radians(-64), 0, math.radians(158)),
     (5, 4), 60, (0.50, 0.32, 0.95))

world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bgn = world.node_tree.nodes["Background"]
bgn.inputs["Color"].default_value = (0.004, 0.005, 0.014, 1)
bgn.inputs["Strength"].default_value = 1.0

_vol = world.node_tree.nodes.new("ShaderNodeVolumeScatter")
_vol.inputs["Color"].default_value = (0.62, 0.58, 0.92, 1)
_vol.inputs["Density"].default_value = 0.0045
_vol.inputs["Anisotropy"].default_value = 0.35
world.node_tree.links.new(_vol.outputs["Volume"], world.node_tree.nodes["World Output"].inputs["Volume"])

# ---------------------------------------------------------------- camera
cam_data = bpy.data.cameras.new("FG_Camera")
cam_data.lens = 30
cam = bpy.data.objects.new("FG_Camera", cam_data)
c_cam.objects.link(cam)
cam.location = (-7.2, -10.8, 2.6)
cam.rotation_euler = (Vector((0.1, 0.3, 2.4)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam

# ---------------------------------------------------------------- render
engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'
ee = scene.eevee
ee.taa_render_samples = 96
for attr, val in (("use_raytracing", True), ("use_shadows", True)):
    if hasattr(ee, attr):
        setattr(ee, attr, val)

scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'Standard'
looks = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['look'].enum_items]
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0.0

scene.use_nodes = True
tree = scene.node_tree
for n in list(tree.nodes):
    tree.nodes.remove(n)
rl = tree.nodes.new("CompositorNodeRLayers")
glare = tree.nodes.new("CompositorNodeGlare")
comp = tree.nodes.new("CompositorNodeComposite")
glare.glare_type = 'BLOOM'
for name, val in (("Threshold", 1.05), ("Strength", 0.65), ("Size", 0.6), ("Smoothness", 0.5)):
    if name in glare.inputs:
        try:
            glare.inputs[name].default_value = val
        except Exception:
            pass
tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
tree.links.new(glare.outputs["Image"], comp.inputs["Image"])

scene.render.image_settings.file_format = 'PNG'
bpy.ops.wm.save_as_mainfile(filepath=BLEND)

SHOTS = [
    ("install_v13_a", (-8.0, -11.8, 3.0), (0.3, 0.4, 1.95), 30),
    ("install_v13_b", (0.45, -2.9, 1.45), (0.0, 2.3, 3.1), 16),
    ("install_v13_c", (0.6, -12.4, 2.1), (0.2, 0.4, 1.95), 30),
    ("install_v13_d", (0.1, -7.6, 1.5), (0.0, 1.0, 0.7), 24),
]
for tag, loc, tgt, lens in SHOTS:
    cam_data.type = 'PERSP'
    cam.location = loc
    cam_data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = OUT + "/previews/" + tag + ".png"
    bpy.ops.render.render(write_still=True)
    print("RENDER_DONE", scene.render.filepath)

# plan view: shows how the screens relate to each other and where the gap is
_cry = bpy.data.collections.get("FG_Crystals")
_hidden = [o for o in scene.objects
           if o.name.startswith(("FG_Roof", "FG_CeilBeam", "FG_Fix"))]
if _cry:
    _hidden += list(_cry.objects)
for _o in _hidden:
    _o.hide_render = True
cam_data.type = 'ORTHO'
cam_data.ortho_scale = 11.7
cam.location = (0, -6.1, 14.4)
cam.rotation_euler = (Vector((0, 0.15, 1.95)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.render.resolution_x = 1200
scene.render.resolution_y = 1200
scene.render.filepath = OUT + "/previews/install_v13_plan.png"
bpy.ops.render.render(write_still=True)
print("RENDER_DONE", scene.render.filepath)
for _o in _hidden:
    _o.hide_render = False

# leave the scene framed on the hero shot, then save
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
cam_data.type = 'PERSP'
cam_data.lens = SHOTS[0][3]
cam.location = SHOTS[0][1]
cam.rotation_euler = (Vector(SHOTS[0][2]) - Vector(SHOTS[0][1])).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = OUT + "/previews/install_v13_a.png"
try:
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
except Exception:
    pass
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED", BLEND)
