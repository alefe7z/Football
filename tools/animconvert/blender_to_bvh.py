"""Blender script: convert an FBX, glTF/GLB or BVH animation to a plain BVH.

Run it through run_sandboxed.sh (no network, read-only system, writes only to
the output folder), never directly on a downloaded file:

  tools/animconvert/run_sandboxed.sh clip.fbx out_dir/

Inside the sandbox this runs as:
  blender -b --factory-startup -noaudio --python-exit-code 1 \\
      --python blender_to_bvh.py -- <input> <output.bvh>

--factory-startup ignores user settings and add-ons; Blender's "auto run
Python scripts" stays off, so scripts embedded in files do not run.
"""

import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(args) != 2:
    sys.exit("usage: blender -b --python blender_to_bvh.py -- <input> <output.bvh>")
source, target = args
extension = os.path.splitext(source)[1].lower()

bpy.ops.wm.read_factory_settings(use_empty=True)
if extension == ".fbx":
    bpy.ops.import_scene.fbx(filepath=source, use_image_search=False,
                             automatic_bone_orientation=False)
elif extension in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=source)
elif extension == ".bvh":
    bpy.ops.import_anim.bvh(filepath=source)
else:
    sys.exit(f"unsupported input type: {extension}")

armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
if len(armatures) != 1:
    sys.exit(f"expected one armature, found {len(armatures)}")
armature = armatures[0]
action = armature.animation_data.action if armature.animation_data else None
if action is None:
    sys.exit("the armature has no animation")

start, end = (int(round(f)) for f in action.frame_range)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = start, end
bpy.ops.object.select_all(action="DESELECT")
armature.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.export_anim.bvh(filepath=target, frame_start=start, frame_end=end,
                        root_transform_only=True)
print(f"BLENDER_TO_BVH ok: {armature.name}, frames {start}-{end}")
