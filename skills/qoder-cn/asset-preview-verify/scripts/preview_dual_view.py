"""Blender headless dual-view orthographic preview for imported assets.

Adapted from ip_model/preview.py (2026-11-10). Renders front (-Y) and side (+X)
orthographic previews of an imported OBJ so scale / orientation / texture can be
verified before any rigging or binding work.

Usage (Blender 3.x or 4.x):
    blender --background --python preview_dual_view.py -- <obj_path> <out_dir> [texture]

    texture  optional keyword: use TEXTURE color_type instead of SINGLE to check UV mapping.

stdout markers for parsing: BOUNDS ... SIZE ... RENDERED <name>, final OK / FAIL.
"""
import bpy
import sys
import os
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if len(argv) < 2:
    print('FAIL: usage: blender --background --python preview_dual_view.py -- <obj_path> <out_dir> [texture]')
    sys.exit(1)

obj_path = os.path.abspath(argv[0])
out_dir = os.path.abspath(argv[1])
color_type = 'TEXTURE' if len(argv) > 2 and argv[2] == 'texture' else 'SINGLE'
if not os.path.isfile(obj_path):
    print('FAIL: OBJ not found: ' + obj_path)
    sys.exit(1)
os.makedirs(out_dir, exist_ok=True)

try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if hasattr(bpy.ops.wm, 'obj_import'):        # Blender 4.x
        bpy.ops.wm.obj_import(filepath=obj_path)
    else:                                        # Blender 3.x legacy
        bpy.ops.import_scene.obj(filepath=obj_path)
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not mesh_objs:
        print('FAIL: no MESH objects after import')
        sys.exit(1)
    obj = mesh_objs[0]

    mat = bpy.data.materials.new('preview')
    mat.diffuse_color = (0.75, 0.75, 0.78, 1)
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    # world-space bounds -> center / size
    world_co = [obj.matrix_world @ v.co for v in obj.data.vertices]
    mn = Vector((min(c[i] for c in world_co) for i in range(3)))
    mx = Vector((max(c[i] for c in world_co) for i in range(3)))
    center = (mn + mx) / 2
    size = mx - mn
    print('BOUNDS', list(mn), list(mx), 'SIZE', list(size))

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x = 800
    scene.render.resolution_y = 900
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = color_type
    scene.display.render_aa = '16'

    world = bpy.data.worlds.new('w')
    scene.world = world
    scene.world.color = (0.9, 0.9, 0.9)

    cam_data = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam_data.type = 'ORTHO'

    max_dim = max(size.x, size.y, size.z)
    dist = max_dim * 3
    cam_data.ortho_scale = max_dim * 1.15
    cam_data.sensor_fit = 'VERTICAL'

    views = {
        'front': Vector((center.x, center.y - dist, center.z)),
        'side':  Vector((center.x + dist, center.y, center.z)),
    }
    for name, loc in views.items():
        cam.location = loc
        direction = center - loc
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(out_dir, 'preview_' + name + '.png')
        bpy.ops.render.render(write_still=True)
        print('RENDERED', name, scene.render.filepath)

    print('OK: previews written to ' + out_dir)
except Exception as e:
    print('FAIL: ' + repr(e))
    sys.exit(1)
