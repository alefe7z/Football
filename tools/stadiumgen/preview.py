"""Render a picture of a generated stadium with Blender (no game needed).

  blender -b -P tools/stadiumgen/preview.py -- <stadium.ase> <out.png> [aerial|inside|side]

Reads only files written by stadiumgen (the .ase subset it writes); uses Cycles
on the CPU, about a minute per picture.
"""

import math
import os
import re
import sys
import tempfile

import bpy


def ase_to_obj(src, dst):
    with open(src, encoding="ascii") as f:
        t = f.read()
    mats = dict((int(i), n) for i, n in
                re.findall(r'\*MATERIAL (\d+) \{\s*\*MATERIAL_NAME "([^"]+)"', t))
    out, off = [], 1
    for obj in t.split("*GEOMOBJECT {")[1:]:
        ref = int(re.search(r"\*MATERIAL_REF (\d+)", obj).group(1))
        vs = re.findall(r"\*MESH_VERTEX\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)", obj)
        fs = re.findall(r"\*MESH_FACE\s+\d+:\s+A:\s+(\d+) B:\s+(\d+) C:\s+(\d+)", obj)
        out.append(f"o part{off}\nusemtl {mats[ref]}")
        out += [f"v {float(x)} {float(z)} {-float(y)}" for x, y, z in vs]
        out += [f"f {int(a) + off} {int(b) + off} {int(c) + off}" for a, b, c in fs]
        off += len(vs)
    with open(dst, "w") as f:
        f.write("\n".join(out) + "\n")

argv = sys.argv[sys.argv.index("--") + 1:]
ase_path, out = argv[0], os.path.abspath(argv[1])
view = argv[2] if len(argv) > 2 else "aerial"
bpy.ops.wm.read_factory_settings(use_empty=True)
obj_path = os.path.join(tempfile.mkdtemp(), 'stadium.obj')
ase_to_obj(ase_path, obj_path)
bpy.ops.wm.obj_import(filepath=obj_path)
cols={'crowd':(0.55,0.52,0.5),'concrete':(0.62,0.62,0.6),'wall':(0.66,0.67,0.69),'boxes':(0.12,0.17,0.22),
'roof':(0.92,0.93,0.94),'lights':(1,1,0.9),'ground':(0.35,0.4,0.36),'adboard':(0.8,0.1,0.1)}
for m in bpy.data.materials:
    m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    key=m.name.split('.')[0]
    c=cols.get(key,(0.7,0.7,0.7))
    b.inputs['Base Color'].default_value=(*c,1)
    b.inputs['Roughness'].default_value=0.8
    if key=='crowd':
        # coloured dots: fake crowd with a noise texture
        nt=m.node_tree; n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=300
        r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(0.15,0.2,0.45,1); r.color_ramp.elements[1].color=(0.85,0.85,0.85,1)
        nt.links.new(n.outputs['Fac'],r.inputs['Fac']); nt.links.new(r.outputs['Color'],b.inputs['Base Color'])
    if key=='lights':
        b.inputs['Emission Color'].default_value=(1,1,0.9,1); b.inputs['Emission Strength'].default_value=5
# walls, boxes and roof take the colours the generator wrote next to the model
for key in ("wall", "boxes", "roof"):
    png = os.path.join(os.path.dirname(os.path.abspath(ase_path)), key + ".png")
    if os.path.isfile(png):
        px = bpy.data.images.load(png).pixels[:3]
        cols[key] = tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in px)
for m in bpy.data.materials:
    key = m.name.split('.')[0]
    if key in ("wall", "boxes", "roof"):
        m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*cols[key], 1)
for o in bpy.context.scene.objects:
    if o.type=='MESH':
        for p in o.data.polygons: p.use_smooth=False
# pitch with stripes
bpy.ops.mesh.primitive_plane_add(size=1,location=(0,0.02,0)); pl=bpy.context.object
pl.dimensions=(110,72,0)
pm=bpy.data.materials.new('pitch'); pm.use_nodes=True
nt=pm.node_tree; bs=nt.nodes['Principled BSDF']
w=nt.nodes.new('ShaderNodeTexWave'); w.bands_direction='X'; w.inputs['Scale'].default_value=6; w.wave_profile='SAW'
rr=nt.nodes.new('ShaderNodeValToRGB'); rr.color_ramp.interpolation='CONSTANT'; rr.color_ramp.elements[0].color=(0.08,0.3,0.06,1); rr.color_ramp.elements[1].position=0.5; rr.color_ramp.elements[1].color=(0.11,0.38,0.08,1)
nt.links.new(w.outputs['Fac'],rr.inputs['Fac']); nt.links.new(rr.outputs['Color'],bs.inputs['Base Color'])
pl.data.materials.append(pm)
# blender: OBJ import with Y up -> Z up; our 'v x z -y' means game z became blender y? import converts Y-up to Z-up
sun=bpy.data.lights.new('sun','SUN'); sun.energy=4; so=bpy.data.objects.new('sun',sun); bpy.context.collection.objects.link(so); so.rotation_euler=(math.radians(40),math.radians(15),math.radians(30))
w=bpy.data.worlds.new('w'); w.use_nodes=True; w.node_tree.nodes['Background'].inputs['Color'].default_value=(0.55,0.7,0.9,1); w.node_tree.nodes['Background'].inputs['Strength'].default_value=0.8
bpy.context.scene.world=w
cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); bpy.context.collection.objects.link(co); bpy.context.scene.camera=co
if view=='aerial':
    co.location=(230,-260,190); cam.lens=38
elif view=='inside':
    co.location=(-45,-78,24); cam.lens=18
else:
    co.location=(0,-330,60); cam.lens=45
tgt=bpy.data.objects.new('t',None); bpy.context.collection.objects.link(tgt); tgt.location=(0,0,8 if view!='inside' else 14)
if view=='inside': tgt.location=(30,40,6)
c=co.constraints.new('TRACK_TO'); c.target=tgt; c.track_axis='TRACK_NEGATIVE_Z'; c.up_axis='UP_Y'
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=48; sc.cycles.use_denoising=False; sc.cycles.device='CPU'
sc.render.resolution_x=1280; sc.render.resolution_y=720; sc.render.filepath=out
sc.view_settings.view_transform='Standard'
bpy.ops.render.render(write_still=True)
