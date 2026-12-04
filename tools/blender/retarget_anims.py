"""Blender: the game's animations on the Mixamo player, exported with it to Godot.

  blender -b --factory-startup -P tools/blender/retarget_anims.py -- \
      <player.glb> <folder with game_anims.py output> <out.glb>

Every animation becomes a Blender action on the player's skeleton. Each mapped
bone is turned so it points along the matching game segment (thigh to knee,
shin to ankle, upper arm to elbow...), keeping the twist it inherits from its
parent; the hips follow the pelvis's position and orientation. Unmapped bones
(clavicles, fingers, toes) follow their parents. Locomotion is exported in
place (no forward travel): the game moves the player and scales the speed.
"""

import json
import os
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
player, anim_dir, out = argv[0], argv[1], argv[2]

# Mixamo bone (without the "mixamorig:" prefix) -> game segment it points along
TARGETS = {
    "Spine": ("body", "middle"), "Spine1": ("middle", "neck"), "Spine2": ("middle", "neck"),
    "Neck": ("neck", "head"), "Head": ("neck", "head"),
    "LeftArm": ("left_shoulder", "left_elbow"), "LeftForeArm": ("left_elbow", "left_hand"),
    "LeftHand": ("left_elbow", "left_hand"),
    "RightArm": ("right_shoulder", "right_elbow"), "RightForeArm": ("right_elbow", "right_hand"),
    "RightHand": ("right_elbow", "right_hand"),
    "LeftUpLeg": ("left_thigh", "left_knee"), "LeftLeg": ("left_knee", "left_ankle"),
    "LeftFoot": ("left_ankle", "left_toe"),
    "RightUpLeg": ("right_thigh", "right_knee"), "RightLeg": ("right_knee", "right_ankle"),
    "RightFoot": ("right_ankle", "right_toe"),
}
GAME_HIP_HEIGHT = 0.96

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(player))
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
if arm.matrix_world != Matrix.Identity(4):
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for action in list(bpy.data.actions):  # nothing left from the import
    bpy.data.actions.remove(action)

bones = arm.data.bones


def short(name):
    return name.split(":")[-1].split("_")[-1] if ":" in name else name.replace("mixamorig_", "")


order = []


def walk(b):
    order.append(b)
    for c in b.children:
        walk(c)


for b in bones:
    if b.parent is None:
        walk(b)
rest_rot = {b.name: b.matrix_local.to_3x3() for b in bones}
rest_head = {b.name: b.head_local.copy() for b in bones}
hips = next(b for b in bones if short(b.name) == "Hips")
scale = rest_head[hips.name].z / GAME_HIP_HEIGHT


def vec(frame, name):
    return Vector(frame[name])


def solve(frame):
    """World (armature space) rotation of every bone, and the hips position."""
    root = vec(frame, "root")
    body = vec(frame, "body")
    # pelvis frame: sideways from the right thigh to the left one, up the spine
    side = (vec(frame, "left_thigh") - vec(frame, "right_thigh")).normalized()
    up = vec(frame, "middle") - body
    up = (up - side * up.dot(side)).normalized()
    back = up.cross(side)  # +Y at rest (the player faces -Y): identity at rest
    pelvis = Matrix((side, back, up)).transposed()
    pose = {}
    for b in order:
        key = short(b.name)
        if b == hips:
            rot = pelvis @ rest_rot[b.name]
        else:
            p = b.parent.name
            inherit = pose[p] @ rest_rot[p].inverted()
            rot = inherit @ rest_rot[b.name]
            if key in TARGETS:
                a, c = TARGETS[key]
                want = (vec(frame, c) - vec(frame, a)).normalized()
                have = (rot @ Vector((0.0, 1.0, 0.0))).normalized()
                rot = have.rotation_difference(want).to_matrix() @ rot
        pose[b.name] = rot
    offset = body - Vector((root.x, root.y, 0.0)) - Vector((0.0, 0.0, GAME_HIP_HEIGHT))
    hips_pos = rest_head[hips.name] + offset * scale
    return pose, hips_pos


def key_action(name, data):
    action = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = action
    for b in arm.pose.bones:
        b.rotation_mode = "QUATERNION"
    for i, frame in enumerate(data["frames"]):
        pose, hips_pos = solve(frame)
        for pb in arm.pose.bones:
            b = pb.bone
            key = short(b.name)
            if b == hips:
                basis = rest_rot[b.name].inverted() @ pose[b.name]
                pb.location = rest_rot[b.name].inverted() @ (hips_pos - rest_head[b.name])
                pb.keyframe_insert("location", frame=i)
            elif key in TARGETS:
                p = b.parent.name
                basis = (rest_rot[b.name].inverted() @ rest_rot[p] @ pose[p].inverted() @ pose[b.name])
            else:
                continue
            pb.rotation_quaternion = basis.to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=i)
    for fc in action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, action)
    arm.animation_data.action = None
    return action


bpy.context.scene.render.fps = 30
names = sorted(n[:-5] for n in os.listdir(anim_dir) if n.endswith(".json"))
for name in names:
    with open(os.path.join(anim_dir, name + ".json"), encoding="utf-8") as f:
        data = json.load(f)
    act = key_action(name, data)
    print(f"  {name}: {len(data['frames'])} frames")

for pb in arm.pose.bones:  # export the rest pose as the default pose
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.location = (0, 0, 0)
bpy.ops.export_scene.gltf(filepath=os.path.abspath(out), export_format="GLB", export_skins=True,
                          export_animations=True, export_animation_mode="ACTIONS",
                          export_image_format="JPEG", export_jpeg_quality=90)
print("exported", out, len(names), "animations")
