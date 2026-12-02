"""Prepare a Blender comparison scene from the detailed body and Football mesh."""
import re
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
GAME_MODEL = HERE.parents[1] / "data/media/objects/players/models/fullbody.ase"
arguments = sys.argv[sys.argv.index("--") + 1:]
if len(arguments) != 1:
    raise SystemExit("Expected one output directory after --.")
output = Path(arguments[0]).resolve()
output.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(HERE / "athlete-base.obj"), forward_axis="NEGATIVE_Y", up_axis="Z")
detailed = bpy.context.selected_objects[0]
detailed.name = "MakeHuman • corpo de referência"
detailed.location.x = 0.62
detailed.color = (0.59, 0.44, 0.35, 1)

legacy = bpy.data.collections.new("Football • malha original e UV por peça")
bpy.context.scene.collection.children.link(legacy)
for part in GAME_MODEL.read_text().split("*GEOMOBJECT")[1:]:
    name = re.search(r'\*NODE_NAME\s+"([^"]+)"', part)[1]
    points = [tuple(map(float, coords)) for coords in re.findall(
        r"\*MESH_VERTEX\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)", part)]
    faces = [tuple(map(int, ids)) for ids in re.findall(
        r"\*MESH_FACE\s+\d+:\s+A:\s*(\d+)\s+B:\s*(\d+)\s+C:\s*(\d+)", part)]
    uv = [tuple(map(float, coords)) for coords in re.findall(
        r"\*MESH_TVERT\s+\d+\s+(\S+)\s+(\S+)", part)]
    uv_faces = [tuple(map(int, ids)) for ids in re.findall(
        r"\*MESH_TFACE\s+\d+\s+(\d+)\s+(\d+)\s+(\d+)", part)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    if len(uv_faces) == len(faces):
        layout = mesh.uv_layers.new(name="Football UV")
        for polygon, ids in zip(mesh.polygons, uv_faces):
            for loop, index in zip(polygon.loop_indices, ids):
                layout.data[loop].uv = uv[index]
    obj = bpy.data.objects.new(name, mesh)
    legacy.objects.link(obj)
    obj.location.x = -0.62
    obj.color = (0.35, 0.45, 0.57, 1)
    for polygon in mesh.polygons:
        polygon.use_smooth = True

scene = bpy.context.scene
camera_data = bpy.data.cameras.new("Comparação")
camera = bpy.data.objects.new("Comparação", camera_data)
scene.collection.objects.link(camera)
camera.location = (0.65, -7, 2.02)
camera.rotation_euler = (Vector((0, 0, 0.87)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera_data.type = "ORTHO"
camera_data.ortho_scale = 2.65
scene.camera = camera

scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "OBJECT"
scene.display.shading.show_cavity = True
scene.display.shading.background_type = "WORLD"
scene.world = bpy.data.worlds.new("Neutro")
scene.world.color = (0.10, 0.10, 0.10)
scene.render.resolution_x = 1120
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.filepath = str(output / "comparacao-malhas.png")
bpy.ops.wm.save_as_mainfile(filepath=str(output / "comparacao-malhas.blend"))
bpy.ops.render.render(write_still=True)
