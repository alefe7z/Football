"""Blender -> Godot: a stadium made by tools/stadiumgen (.ase) as a .glb.

  blender -b --factory-startup -P tools/blender/ase_to_glb.py -- <stadium.ase> <out.glb> [data root]

Reads the .ase subset stadiumgen writes (tools/stadiumgen/preview.py), keeps
the textures (packed into the .glb) and leaves out the advertising boards
placeholder texture's randomisation (Godot shows the placeholder). Coordinates:
.ase is Z up and metres; glTF (and Godot) is Y up, so the pitch stays on the
X axis and the stands keep their sides.
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
preview = os.path.join(HERE, "..", "stadiumgen", "preview.py")
ns = {}
exec(compile(open(preview).read().replace("\nmain()\n", "\n"), preview, "exec"), ns)

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = os.path.abspath(argv[0]), os.path.abspath(argv[1])
data_root = os.path.abspath(argv[2]) if len(argv) > 2 else os.path.join(HERE, "..", "..", "data")

bpy.ops.wm.read_factory_settings(use_empty=True)
objects, bitmaps = ns["read_ase"](src)
mats = {}
for name, verts, uvs, faces, uv_faces in objects:
    if name not in mats:
        path = bitmaps.get(name)
        mats[name] = ns["material"](name, os.path.join(data_root, path) if path else None)
    obj = ns["build_mesh"](name, verts, uvs, faces, uv_faces)
    obj.data.materials.append(mats[name])
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="AUTO")
print("exported", out, len(objects), "objects")
