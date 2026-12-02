"""Render a picture of a generated stadium with Blender (no game needed).

  blender -b -P tools/stadiumgen/preview.py -- <stadium.ase> <out.png> [view]

Views: aerial, inside, side, east (the stand facing the game camera) and west
(the stand on the camera side). Uses the model's own textures (seats,
lettering, colours). Reads only files written by stadiumgen (the .ase subset it
writes); Cycles on the CPU, about a minute per picture.
"""

import math
import os
import re
import sys
import tempfile

import bpy

VIEWS = {  # camera position, point looked at, lens (mm)
    "aerial": ((230, -260, 190), (0, 0, 8), 38),
    "inside": ((-45, -78, 24), (30, 40, 6), 18),
    "side": ((0, -330, 60), (0, 0, 8), 45),
    "east": ((0, -30, 12), (0, 100, 18), 24),
    "west": ((0, 30, 12), (0, -100, 26), 24),
}


def read_ase(path):
    """Objects of a stadiumgen .ase: (material name, vertices, uvs, faces, uv faces)
    and each material's texture path."""
    with open(path, encoding="ascii") as f:
        text = f.read()
    names, bitmaps = {}, {}
    for block in text.split("*MATERIAL ")[1:]:
        m = re.match(r'(\d+) \{\s*\*MATERIAL_NAME "([^"]+)"', block)
        if not m:
            continue
        names[int(m.group(1))] = m.group(2)
        bitmap = re.search(r'\*MAP_DIFFUSE \{[^}]*?\*BITMAP "([^"]+)"', block)
        if bitmap:
            bitmaps[m.group(2)] = bitmap.group(1)
    objects = []
    for obj in text.split("*GEOMOBJECT {")[1:]:
        ref = int(re.search(r"\*MATERIAL_REF (\d+)", obj).group(1))
        verts = [tuple(map(float, v)) for v in
                 re.findall(r"\*MESH_VERTEX\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)", obj)]
        faces = [tuple(map(int, f)) for f in
                 re.findall(r"\*MESH_FACE\s+\d+:\s+A:\s+(\d+) B:\s+(\d+) C:\s+(\d+)", obj)]
        uvs = [(float(u), float(v)) for u, v in
               re.findall(r"\*MESH_TVERT \d+\s+(\S+)\s+(\S+)", obj)]
        uv_faces = [tuple(map(int, f)) for f in
                    re.findall(r"\*MESH_TFACE \d+\s+(\d+)\s+(\d+)\s+(\d+)", obj)]
        objects.append((names[ref], verts, uvs, faces, uv_faces))
    return objects, bitmaps


def build_mesh(name, verts, uvs, faces, uv_faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    layer = mesh.uv_layers.new()
    for poly, uv_face in zip(mesh.polygons, uv_faces):
        for loop, k in zip(poly.loop_indices, uv_face):
            layer.data[loop].uv = uvs[k]
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def material(name, image_path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    if name == "lights":
        bsdf.inputs["Emission Color"].default_value = (1, 1, 0.9, 1)
        bsdf.inputs["Emission Strength"].default_value = 5
    if image_path and os.path.isfile(image_path):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(image_path)
        tex.interpolation = "Closest"
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.6, 0.6, 0.6, 1)
    return mat


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ase_path, out = os.path.abspath(argv[0]), os.path.abspath(argv[1])
    view = argv[2] if len(argv) > 2 else "aerial"
    if view not in VIEWS:
        sys.exit(f"view must be one of {', '.join(VIEWS)}")
    marker = os.sep + "media" + os.sep
    data_root = ase_path[:ase_path.rindex(marker)] if marker in ase_path else os.path.dirname(ase_path)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects, bitmaps = read_ase(ase_path)
    mats = {}
    for name, verts, uvs, faces, uv_faces in objects:
        if name not in mats:
            path = bitmaps.get(name)
            mats[name] = material(name, os.path.join(data_root, path) if path else None)
        obj = build_mesh(name, verts, uvs, faces, uv_faces)
        obj.data.materials.append(mats[name])

    # the pitch, mown in stripes
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.02))
    pitch = bpy.context.object
    pitch.dimensions = (110, 72, 0)
    pm = bpy.data.materials.new("pitch")
    pm.use_nodes = True
    nt = pm.node_tree
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "X"
    wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = (0.08, 0.3, 0.06, 1)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (0.11, 0.38, 0.08, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    pitch.data.materials.append(pm)

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (math.radians(40), math.radians(15), math.radians(30))
    bpy.context.collection.objects.link(sun)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    bpy.context.scene.world = world

    position, target, lens = VIEWS[view]
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.lens = lens
    cam.location = position
    bpy.context.collection.objects.link(cam)
    look = bpy.data.objects.new("target", None)
    look.location = target
    bpy.context.collection.objects.link(look)
    track = cam.constraints.new("TRACK_TO")
    track.target, track.track_axis, track.up_axis = look, "TRACK_NEGATIVE_Z", "UP_Y"

    scene = bpy.context.scene
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


main()
