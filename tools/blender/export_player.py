"""Blender -> Godot: a rigged player (Mixamo bones) as a .glb.

  blender -b --factory-startup -P tools/blender/export_player.py -- <in.fbx|.glb|.blend> <out.glb> [height_m]

Scales the character to the given height (1.80 m by default) with the feet on
the ground, applies the transforms (Godot then sees 1 unit = 1 metre), keeps the
armature and the skin weights, shrinks textures larger than 2048 px and exports
a glTF binary that Godot imports by itself.
"""

import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = argv[0], argv[1]
height = float(argv[2]) if len(argv) > 2 else 1.80

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = os.path.splitext(src)[1].lower()
if ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=src)
elif ext in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=src)
elif ext == ".blend":
    bpy.ops.wm.open_mainfile(filepath=src)
else:
    sys.exit(f"unsupported file: {src}")

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
if not meshes or not arms:
    sys.exit("needs one skinned mesh and its armature")

# size: from the lowest to the highest vertex, in world space
zs = [(o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices]
factor = height / (max(zs) - min(zs))
for o in arms:
    o.scale = [s * factor for s in o.scale]
    o.location = [c * factor for c in o.location]
bpy.context.view_layer.update()
zs = [(o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices]
for o in arms:
    o.location.z -= min(zs)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = arms[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

for img in bpy.data.images:
    if img.size[0] > 2048 or img.size[1] > 2048:
        img.scale(2048, 2048)

for o in meshes:
    o.name = "Body"
arms[0].name = "Skeleton"
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_skins=True,
                          export_animations=False, export_apply=False,
                          export_image_format="JPEG", export_jpeg_quality=90)
print("exported", out, "height", height)
