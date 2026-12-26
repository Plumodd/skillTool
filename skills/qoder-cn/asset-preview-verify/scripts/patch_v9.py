import io
import os

# 上一版 build 脚本与本脚本同目录；复用时按当前项目目录调整
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_installation_v2.py")
src = io.open(p, encoding='utf-8').read()

# ---- output paths / version
src = src.replace('PREVIEW = OUT + "/previews/install_v02.png"',
                  'PREVIEW = OUT + "/previews/install_v03_a.png"')
src = src.replace('BLEND = OUT + "/installation_v02.blend"',
                  'BLEND = OUT + "/installation_v03.blend"')

# ---- 1. suspended ceiling grid
anchor = 'box("FG_CrossBeam2", (TUBE * 0.85, D, TUBE * 0.85), (0, 0, H - 0.03), M_METAL, c_frame)'
ceiling = anchor + '''

# suspended ceiling grid: every hanging piece anchors onto one of these beams
GRID_X = (-2.0, 0.0, 2.0)
GRID_Y = (-2.0, 0.0, 2.0)
CEIL_Z = H - 0.16
for _gy in GRID_Y:
    box(f"FG_CeilBeamX_{_gy:.0f}", (W - 0.12, TUBE * 0.5, TUBE * 0.6), (0, _gy, CEIL_Z), M_METAL, c_frame)
for _gx in GRID_X:
    box(f"FG_CeilBeamY_{_gx:.0f}", (TUBE * 0.5, D - 0.12, TUBE * 0.6), (_gx, 0, CEIL_Z), M_METAL, c_frame)'''
src = src.replace(anchor, ceiling)

# ---- 2. fourth screen with an entrance opening
anchor2 = "# ---------------------------------------------------------------- crystals"
front_fn = '''def front_wall_with_door():
    """Fourth face: two screen panels + transom, leaving a 1.7 m entrance."""
    y = -hy + 0.055
    door_w, door_h = 1.7, 2.2
    z0, z1 = 0.09, SCREEN_H
    span = hx - 0.1
    for i, (x0, x1) in enumerate([(-span, -door_w / 2), (door_w / 2, span)]):
        add_quad_uv(mesh_object(f"FG_ScreenPanel_front_{i}",
                                [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)],
                                [(0, 1, 2, 3)], M_SCREEN, c_screen))
    add_quad_uv(mesh_object("FG_ScreenPanel_front_top",
                            [(-door_w / 2, y, door_h), (door_w / 2, y, door_h),
                             (door_w / 2, y, z1), (-door_w / 2, y, z1)],
                            [(0, 1, 2, 3)], M_SCREEN, c_screen))
    zc = (SCREEN_H + 0.08) / 2
    for xx in (-hx + 0.04, -door_w / 2, door_w / 2, hx - 0.04):
        box(f"FG_FrontMullion_{xx:.2f}", (0.048, 0.048, SCREEN_H), (xx, y, zc), M_METAL, c_screen)
    box("FG_FrontHead", (W, 0.05, 0.05), (0, y, SCREEN_H + 0.02), M_METAL, c_screen)
    box("FG_FrontSill", (W, 0.05, 0.05), (0, y, 0.09), M_METAL, c_screen)
    box("FG_DoorHeader", (door_w, 0.06, 0.06), (0, y, door_h), M_METAL, c_screen)


''' + anchor2
src = src.replace(anchor2, front_fn, 1)

src = src.replace("screen_wall('y', 1, M_SCREEN)",
                  "screen_wall('y', 1, M_SCREEN)\nfront_wall_with_door()")

# ---- 3. crystals: hang strictly from ceiling beams, stay inside the frame
start = src.index('N = 240')
end = src.index('print("shards placed:", placed)')
new_block = '''BEAM_X = [-2.0, 0.0, 2.0]
BEAM_Y = [-2.0, 0.0, 2.0]
N = 120
placed = 0
for i in range(N):
    # pick a real ceiling beam to hang from, then a point along it
    if random.random() < 0.5:
        x = random.choice(BEAM_X)
        y = random.uniform(-hy + 0.3, hy - 0.3)
    else:
        y = random.choice(BEAM_Y)
        x = random.uniform(-hx + 0.3, hx - 0.3)

    top = random.uniform(SCREEN_H + 0.4, CEIL_Z - 0.25)
    h = random.uniform(0.26, 0.72)
    if random.random() < 0.14:
        h = min(h * 1.7, 1.35)
    bottom = max(top - h, SCREEN_H + 0.14)
    h = top - bottom
    if h < 0.15:
        continue
    w = h * random.uniform(0.42, 0.78)

    hang(f"Thread_{i}", x, y, CEIL_Z - 0.02, top)
    # anchor clip clamped onto the beam
    box(f"FG_Clip_{i}", (0.06, 0.06, 0.035), (x, y, CEIL_Z - 0.02), M_METAL, c_crystal)

    ob = shard(f"Shard_{i}", w, h)
    ob.location = (x, y, bottom + h / 2)
    ob.rotation_euler = (math.radians(random.uniform(-14, 14)),
                         math.radians(random.uniform(-18, 18)),
                         math.radians(random.uniform(0, 360)))
    placed += 1

for i in range(4):
    if random.random() < 0.5:
        x = random.choice(BEAM_X)
        y = random.uniform(-1.6, 1.6)
    else:
        y = random.choice(BEAM_Y)
        x = random.uniform(-1.6, 1.6)
    r = random.uniform(0.34, 0.52)
    top = random.uniform(3.5, 4.2)
    hang(f"DiscThread_{i}", x, y, CEIL_Z - 0.02, top)
    box(f"FG_DiscClip_{i}", (0.06, 0.06, 0.035), (x, y, CEIL_Z - 0.02), M_METAL, c_crystal)
    circ = [(x + r * math.cos(2 * math.pi * k / 24), y,
             top - r + r * math.sin(2 * math.pi * k / 24)) for k in range(24)]
    ob = mesh_object(f"Disc_{i}", circ, [tuple(range(24))], M_CRYSTAL, c_crystal)
    ob.rotation_euler = (0, math.radians(random.uniform(-12, 12)), 0)

'''
src = src[:start] + new_block + src[end:]

# ---- 4. visible hanging wires
src = src.replace("    r, seg = 0.003, 6", "    r, seg = 0.0042, 6")
src = src.replace('tb.inputs["Base Color"].default_value = (0.3, 0.33, 0.4, 1)',
                  'tb.inputs["Base Color"].default_value = (0.55, 0.6, 0.72, 1)')
src = src.replace('tb.inputs["Emission Strength"].default_value = 0.25',
                  'tb.inputs["Emission Strength"].default_value = 0.6')

# ---- 5. two more ceiling track spots
src = src.replace(
    'spot("FG_TrackR", (2.2, -2.2, H + 0.12), (2.0, -1.5, 0), 110, (0.82, 0.82, 1.0))',
    'spot("FG_TrackR", (2.2, -2.2, H + 0.12), (2.0, -1.5, 0), 110, (0.82, 0.82, 1.0))\n'
    'spot("FG_TrackB", (0.0, 2.0, CEIL_Z + 0.08), (0.0, 1.4, 0), 90, (0.75, 0.8, 1.0))\n'
    'spot("FG_TrackL2", (-2.0, 0.0, CEIL_Z + 0.08), (-1.6, 0.2, 0), 90, (0.78, 0.82, 1.0))')

# ---- 6. new camera setups (front face now closed, doorway is the entry)
old_shots = '''SHOTS = [
    ("install_v02_a", (-5.3, -8.1, 1.8), (0.1, 0.2, 2.5), 30),
    ("install_v02_b", (-3.4, -6.2, 1.55), (-0.2, 0.6, 2.2), 24),
]'''
new_shots = '''SHOTS = [
    ("install_v03_a", (-6.6, -7.9, 2.3), (0.15, 0.05, 2.4), 30),
    ("install_v03_b", (-0.5, -4.4, 1.6), (0.2, 1.6, 2.2), 22),
]'''
if old_shots not in src:
    print('MISS shots')
src = src.replace(old_shots, new_shots)

io.open(p, 'w', encoding='utf-8').write(src)
print('patched v9')
