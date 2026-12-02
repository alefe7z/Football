#!/usr/bin/env python3
"""Generate a stadium for the game from a few parameters.

Every run creates a new folder under data/media/objects/stadiums/ that the
game lists by itself (see src/onthepitch/stadiumcatalog.hpp): there is no
limit on how many stadiums you make.

Examples:
  stadiumgen.py --id arena_azul --name "Arena Azul" --preset large --color "#1e50c8"
  stadiumgen.py --id vila_do_povo --name "Vila do Povo" --preset small --color "#c81e1e"
  stadiumgen.py --id ao_acaso --name "Estádio da Sorte" --random --seed 42
  stadiumgen.py --id meu --name "Meu Estádio" --rows 18 --tiers 2 --sides NSEW --roof NS --lights
  stadiumgen.py --id mineirao --spec tools/stadiumgen/reais/mineirao.json   (oval, real stadium)

Parameters: rows per tier, tiers (1-3), which sides have stands (N, S = the
long sides; E, W = behind the goals), closed corners, roof over which sides,
floodlight towers, and the club colour for walls, roof edges and seats.

The output uses the 3ds Max ASCII (.ase) subset that src/loaders/aseloader.cpp
reads: one material per object, vertices in world coordinates (metres; Z up;
the pitch spans x -55..55 and y -36..36). Only the Python standard library.
"""

import argparse
import math
import os
import random
import re
import shutil
import struct
import sys
import zlib

PITCH_HALF_W = 55.0   # x, goal line to goal line / 2
PITCH_HALF_H = 36.0   # y, touchline to touchline / 2
ROW_DEPTH = 0.85      # metres per row of seats
ROW_RISE = 0.42       # height gained per row (about 26 degrees)
CROWD = "media/textures/stadium/crowd01.png"
CONCRETE = "media/textures/concrete/concrete.wall01a.jpg"
GROUND = "media/textures/stadium/greenish_floor.png"
ADBOARD = "media/textures/stadium/ad_placeholder.jpg"

PRESETS = {
    "small": dict(rows=10, tiers=1, sides="NS", corners=False, roof="", lights=False),
    "medium": dict(rows=16, tiers=1, sides="NSEW", corners=True, roof="N", lights=True),
    "large": dict(rows=20, tiers=2, sides="NSEW", corners=True, roof="NSEW", lights=True),
    "huge": dict(rows=22, tiers=3, sides="NSEW", corners=True, roof="NSEW", lights=True),
}

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


# ---------------------------------------------------------------------------
# geometry


class Mesh:
    """Triangles of one material: positions, UVs and one normal per face."""

    def __init__(self, name, material):
        self.name = name
        self.material = material
        self.vertices = []
        self.uvs = []
        self.faces = []  # (a, b, c, normal)

    def quad(self, p0, p1, p2, p3, uv=((0, 0), (1, 0), (1, 1), (0, 1)), double=False):
        """Quad p0-p1-p2-p3, counter-clockwise seen from the side it faces."""
        normal = _normal(p0, p1, p2)
        base = len(self.vertices)
        self.vertices += [p0, p1, p2, p3]
        self.uvs += list(uv)
        self.faces += [(base, base + 1, base + 2, normal), (base, base + 2, base + 3, normal)]
        if double:
            back = tuple(-c for c in normal)
            self.faces += [(base, base + 2, base + 1, back), (base, base + 3, base + 2, back)]

    def box(self, center, size, uv_scale=1.0):
        cx, cy, cz = center
        sx, sy, sz = (s / 2 for s in size)
        c = [(cx + dx * sx, cy + dy * sy, cz + dz * sz)
             for dz in (-1, 1) for dy in (-1, 1) for dx in (-1, 1)]
        u = ((0, 0), (uv_scale, 0), (uv_scale, uv_scale), (0, uv_scale))
        self.quad(c[4], c[5], c[7], c[6], u)  # top
        self.quad(c[0], c[1], c[5], c[4], u)  # -y
        self.quad(c[1], c[3], c[7], c[5], u)  # +x
        self.quad(c[3], c[2], c[6], c[7], u)  # +y
        self.quad(c[2], c[0], c[4], c[6], u)  # -x


def _normal(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = math.sqrt(sum(x * x for x in n)) or 1.0
    return tuple(x / length for x in n)


class Frame:
    """A side of the stadium: u runs along it, v points away from the pitch."""

    def __init__(self, side, inner):
        self.side, self.inner = side, inner

    def __call__(self, u, v, z):
        d = self.inner + v
        if self.side == "N":
            return (u, d, z)
        if self.side == "S":
            return (-u, -d, z)
        if self.side == "E":
            return (d, -u, z)
        return (-d, u, z)  # W


def build_stand(meshes, side, inner, half_length, rows, tiers, color_mesh):
    """Stepped seating with walls; returns the outer edge (v) and top (z)."""
    f = Frame(side, inner)
    crowd, concrete = meshes["crowd"], meshes["concrete"]
    v, z = 0.0, 1.1  # the first row sits behind a 1.1 m wall
    color_mesh.quad(f(-half_length, 0, 0), f(half_length, 0, 0), f(half_length, 0, z),
                    f(-half_length, 0, z), uv=((0, 0), (8, 0), (8, 1), (0, 1)))
    tiles = max(1, round(half_length * 2 / 4.0))  # crowd texture every 4 m
    for tier in range(tiers):
        if tier > 0:
            # concourse and balcony between tiers
            z += 3.2
            v += 1.5
            color_mesh.quad(f(-half_length, v, z - 1.2), f(half_length, v, z - 1.2),
                            f(half_length, v, z), f(-half_length, v, z),
                            uv=((0, 0), (8, 0), (8, 1), (0, 1)))
            concrete.quad(f(-half_length, v - 1.5, z - 3.2), f(half_length, v - 1.5, z - 3.2),
                          f(half_length, v - 1.5, z - 1.2), f(-half_length, v - 1.5, z - 1.2),
                          uv=((0, 0), (tiles, 0), (tiles, 1), (0, 1)))
        tier_rows = rows if tier == 0 else max(6, int(rows * 0.8))
        for _ in range(tier_rows):
            # tread (seats, facing up) and riser (facing the pitch)
            crowd.quad(f(-half_length, v, z), f(half_length, v, z),
                       f(half_length, v + ROW_DEPTH, z), f(-half_length, v + ROW_DEPTH, z),
                       uv=((0, 0), (tiles, 0), (tiles, 0.5), (0, 0.5)))
            crowd.quad(f(-half_length, v + ROW_DEPTH, z), f(half_length, v + ROW_DEPTH, z),
                       f(half_length, v + ROW_DEPTH, z + ROW_RISE),
                       f(-half_length, v + ROW_DEPTH, z + ROW_RISE),
                       uv=((0, 0.5), (tiles, 0.5), (tiles, 1), (0, 1)))
            v += ROW_DEPTH
            z += ROW_RISE
    # back wall, seen from the pitch side and from outside
    concrete.quad(f(-half_length, v, 0), f(half_length, v, 0), f(half_length, v, z + 1.5),
                  f(-half_length, v, z + 1.5), uv=((0, 0), (tiles, 0), (tiles, 2), (0, 2)),
                  double=True)
    # end walls closing the stand at both ends
    for u in (-half_length, half_length):
        concrete.quad(f(u, 0, 0), f(u, v, 0), f(u, v, z + 1.5), f(u, 0, 1.1),
                      uv=((0, 0), (4, 0), (4, 2), (0, 1)), double=True)
    return v, z + 1.5


def build_roof(meshes, side, inner, half_length, outer, top, color_mesh):
    f = Frame(side, inner)
    front, back = -2.0, outer + 0.5      # overhangs the front rows
    low, high = top + 4.0, top + 6.5     # slopes up towards the pitch
    meshes["roof"].quad(f(-half_length, back, low), f(half_length, back, low),
                        f(half_length, front, high), f(-half_length, front, high),
                        uv=((0, 0), (10, 0), (10, 4), (0, 4)), double=True)
    color_mesh.quad(f(-half_length, front, high - 0.8), f(half_length, front, high - 0.8),
                    f(half_length, front, high), f(-half_length, front, high),
                    uv=((0, 0), (10, 0), (10, 1), (0, 1)), double=True)
    # columns at the back
    n = max(2, int(half_length * 2 / 25))
    for i in range(n + 1):
        u = -half_length + i * (2 * half_length / n)
        x, y, _ = f(u, back - 0.3, 0)
        meshes["concrete"].box((x, y, low / 2), (0.8, 0.8, low))


def build_lights(meshes, extent_x, extent_y, height):
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (extent_x + 4), sy * (extent_y + 4)
            meshes["concrete"].box((x, y, height / 2), (1.4, 1.4, height))
            # lamp bank tilted towards the centre of the pitch
            cx, cy = x - sx * 1.2, y - sy * 1.2
            a = (cx - sx * 3, cy + sy * 3, height + 1)
            b = (cx + sx * 3, cy - sy * 3, height + 1)
            meshes["lights"].quad(
                (a[0], a[1], height - 2), (b[0], b[1], height - 2), (b[0], b[1], height + 3),
                (a[0], a[1], height + 3), double=True)


def build_ground_and_boards(meshes, extent_x, extent_y):
    meshes["ground"].quad((-extent_x, -extent_y, -0.03), (extent_x, -extent_y, -0.03),
                          (extent_x, extent_y, -0.03), (-extent_x, extent_y, -0.03),
                          uv=((0, 0), (extent_x / 4, 0), (extent_x / 4, extent_y / 4),
                              (0, extent_y / 4)))
    boards = []
    gap_x, gap_y, height, length = 4.0, 4.5, 0.9, 10.0

    def board(p0, p1):
        m = Mesh(f"adboard_{len(boards):02d}", "adboard")
        m.quad((p0[0], p0[1], 0.0), (p1[0], p1[1], 0.0), (p1[0], p1[1], height),
               (p0[0], p0[1], height))
        boards.append(m)

    x0, x1 = -PITCH_HALF_W - gap_x, PITCH_HALF_W + gap_x
    y0, y1 = -PITCH_HALF_H - gap_y, PITCH_HALF_H + gap_y
    for side_y, sign in ((y1, 1), (y0, -1)):  # along the touchlines, facing the pitch
        n = int((x1 - x0) // length)
        for i in range(n):
            a = x0 + i * (x1 - x0) / n
            b = x0 + (i + 1) * (x1 - x0) / n
            # the printed side must face the pitch (counter-clockwise from it)
            board((a, side_y), (b, side_y)) if sign > 0 else board((b, side_y), (a, side_y))
    for side_x, sign in ((x1, 1), (x0, -1)):  # behind the goals, leaving the goal clear
        for a, b in ((y0, -9.0), (9.0, y1)):
            n = max(1, int((b - a) // length))
            for i in range(n):
                p = a + i * (b - a) / n
                q = a + (i + 1) * (b - a) / n
                board((side_x, q), (side_x, p)) if sign > 0 else board((side_x, p), (side_x, q))
    return boards


# ---------------------------------------------------------------------------
# output


def _hex_color(text):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", text)
    if not m:
        raise ValueError(f"colour must look like #1e50c8, got {text!r}")
    v = int(m.group(1), 16)
    return ((v >> 16) & 255, (v >> 8) & 255, v & 255)


def write_png(path, rgb, size=16, stripe=None):
    """A small solid (or striped) PNG; enough for walls and roof edges."""
    rows = []
    for y in range(size):
        color = stripe if stripe and (y // 4) % 2 else rgb
        rows.append(b"\x00" + bytes(color) * size)
    raw = zlib.compress(b"".join(rows))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


def write_ase(path, materials, meshes):
    out = ["*3DSMAX_ASCIIEXPORT\t200", '*COMMENT "tools/stadiumgen"', "*SCENE {",
           f'\t*SCENE_FILENAME "{os.path.basename(path)}"', "}", "*MATERIAL_LIST {",
           f"\t*MATERIAL_COUNT {len(materials)}"]
    index = {}
    for i, (name, mat) in enumerate(materials.items()):
        index[name] = i
        out += [f"\t*MATERIAL {i} {{", f'\t\t*MATERIAL_NAME "{name}"',
                '\t\t*MATERIAL_CLASS "Standard"',
                "\t\t*MATERIAL_SHINE {:.3f}".format(mat.get("shine", 0.1)),
                "\t\t*MATERIAL_SHINESTRENGTH {:.3f}".format(mat.get("shine_strength", 0.2)),
                "\t\t*MATERIAL_SELFILLUM {:.3f}".format(mat.get("selfillum", 0.0)),
                "\t\t*MAP_DIFFUSE {", f'\t\t\t*BITMAP "{mat["diffuse"]}"', "\t\t}"]
        if mat.get("selfillum_map"):
            out += ["\t\t*MAP_SELFILLUM {", f'\t\t\t*BITMAP "{mat["selfillum_map"]}"', "\t\t}"]
        out.append("\t}")
    out.append("}")
    for mesh in meshes:
        if not mesh.faces:
            continue
        out += ["*GEOMOBJECT {", f'\t*NODE_NAME "{mesh.name}"', "\t*NODE_TM {",
                f'\t\t*NODE_NAME "{mesh.name}"', "\t\t*INHERIT_POS 0 0 0",
                "\t\t*INHERIT_ROT 0 0 0", "\t\t*INHERIT_SCL 0 0 0",
                "\t\t*TM_ROW0 1.000\t0.000\t0.000", "\t\t*TM_ROW1 0.000\t1.000\t0.000",
                "\t\t*TM_ROW2 0.000\t0.000\t1.000", "\t\t*TM_ROW3 0.000\t0.000\t0.000",
                "\t\t*TM_POS 0.000\t0.000\t0.000", "\t}", "\t*MESH {", "\t\t*TIMEVALUE 0",
                f"\t\t*MESH_NUMVERTEX {len(mesh.vertices)}",
                f"\t\t*MESH_NUMFACES {len(mesh.faces)}", "\t\t*MESH_VERTEX_LIST {"]
        out += ["\t\t\t*MESH_VERTEX {:5d}\t{:.3f}\t{:.3f}\t{:.3f}".format(i, *p)
                for i, p in enumerate(mesh.vertices)]
        out += ["\t\t}", "\t\t*MESH_FACE_LIST {"]
        out += ["\t\t\t*MESH_FACE {:5d}:    A: {:5d} B: {:5d} C: {:5d} AB: 1 BC: 1 CA: 1\t"
                " *MESH_SMOOTHING 1 \t*MESH_MTLID 0".format(i, a, b, c)
                for i, (a, b, c, _) in enumerate(mesh.faces)]
        out += ["\t\t}", f"\t\t*MESH_NUMTVERTEX {len(mesh.uvs)}", "\t\t*MESH_TVERTLIST {"]
        out += ["\t\t\t*MESH_TVERT {}\t{:.4f}\t{:.4f}\t0.0000".format(i, u, v)
                for i, (u, v) in enumerate(mesh.uvs)]
        out += ["\t\t}", f"\t\t*MESH_NUMTVFACES {len(mesh.faces)}", "\t\t*MESH_TFACELIST {"]
        out += ["\t\t\t*MESH_TFACE {}\t{}\t{}\t{}".format(i, a, b, c)
                for i, (a, b, c, _) in enumerate(mesh.faces)]
        out += ["\t\t}", "\t\t*MESH_NUMCVERTEX 0", "\t\t*MESH_NORMALS {"]
        for i, (a, b, c, n) in enumerate(mesh.faces):
            out.append("\t\t\t*MESH_FACENORMAL {}\t{:.4f}\t{:.4f}\t{:.4f}".format(i, *n))
            for vertex in (a, b, c):
                out.append("\t\t\t\t*MESH_VERTEXNORMAL {}\t{:.4f}\t{:.4f}\t{:.4f}".format(vertex, *n))
        out += ["\t\t}", "\t}", f"\t*MATERIAL_REF {index[mesh.material]}", "}"]
    with open(path, "w", encoding="ascii") as f:
        f.write("\n".join(out) + "\n")


OBJECT_TEMPLATE = """<object>

	<geometry>
		<filename>pitch.ase</filename>
		<name>pitch</name>
		<position>0, 0, 0</position>
		<rotation>0, 0, 0, 0</rotation>
		<properties>
			<physicable>false</physicable>
			<movable>false</movable>
		</properties>
	</geometry>

	<geometry>
		<filename>stadium.ase</filename>
		<name>{name}</name>
		<position>0, 0, 0</position>
		<rotation>0, 0, 0, 0</rotation>
		<properties>
			<physicable>true</physicable>
			<physics_collision_type>box</physics_collision_type>
			<physics_collision_box_x>200</physics_collision_box_x>
			<physics_collision_box_y>100</physics_collision_box_y>
			<physics_collision_box_z>0.01</physics_collision_box_z>
			<movable>false</movable>
		</properties>
	</geometry>

</object>
"""


def generate(out_dir, stadium_id, name, rows, tiers, sides, corners, roof, lights, color,
             data_root, force=False):
    if not _ID_RE.match(stadium_id):
        raise ValueError("id: letters, digits, '_' or '-' only (it becomes a folder name)")
    if not 4 <= rows <= 40 or not 1 <= tiers <= 3:
        raise ValueError("rows must be 4..40 and tiers 1..3")
    if any(s not in "NSEW" for s in sides + roof) or not sides:
        raise ValueError("sides and roof use the letters N, S, E, W")
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()[:48] or stadium_id
    folder = os.path.join(out_dir, stadium_id)
    if os.path.exists(folder):
        if not force:
            raise ValueError(f"{folder} exists (use --force to replace it)")
        shutil.rmtree(folder)
    os.makedirs(folder)

    rgb = _hex_color(color)
    dark = tuple(int(c * 0.55) for c in rgb)
    write_png(os.path.join(folder, "club_color.png"), rgb, stripe=dark)
    write_png(os.path.join(folder, "roof.png"), (205, 208, 212))
    write_png(os.path.join(folder, "lamp.png"), (255, 252, 235))
    rel = f"media/objects/stadiums/{stadium_id}"
    materials = {
        "crowd": {"diffuse": CROWD, "shine": 0.05},
        "concrete": {"diffuse": CONCRETE, "shine": 0.1},
        "club_color": {"diffuse": f"{rel}/club_color.png", "shine": 0.3},
        "roof": {"diffuse": f"{rel}/roof.png", "shine": 0.4},
        "lights": {"diffuse": f"{rel}/lamp.png", "selfillum": 1.0,
                   "selfillum_map": f"{rel}/lamp.png"},
        "ground": {"diffuse": GROUND, "shine": 0.0},
        "adboard": {"diffuse": ADBOARD, "shine": 0.2},
    }
    meshes = {k: Mesh(k, k) for k in ("crowd", "concrete", "roof", "lights", "ground")}
    color_mesh = Mesh("club_color", "club_color")

    inner_long, inner_end = PITCH_HALF_H + 8.0, PITCH_HALF_W + 7.0
    extent_x, extent_y = inner_end, inner_long
    capacity = 0
    for side in "NSEW":
        if side not in sides:
            continue
        long_side = side in "NS"
        inner = inner_long if long_side else inner_end
        half = (inner_end if long_side else inner_long) - (0 if corners else 6)
        if corners and long_side:
            half += 14.0  # run on behind the corners
        outer, top = build_stand(meshes, side, inner, half, rows, tiers, color_mesh)
        if long_side:
            extent_y = max(extent_y, inner + outer)
        else:
            extent_x = max(extent_x, inner + outer)
        seats_per_row = int(2 * half / 0.5)
        tier_rows = rows + sum(max(6, int(rows * 0.8)) for _ in range(tiers - 1))
        capacity += seats_per_row * tier_rows
        if side in roof:
            build_roof(meshes, side, inner, half, outer, top, color_mesh)
    if lights:
        build_lights(meshes, extent_x, extent_y, 38.0 + 4 * tiers)
    boards = build_ground_and_boards(meshes, extent_x + 10, extent_y + 10)

    all_meshes = list(meshes.values()) + [color_mesh] + boards
    write_ase(os.path.join(folder, "stadium.ase"), materials, all_meshes)
    src_pitch = os.path.join(data_root, "media/objects/stadiums/test/pitch.ase")
    shutil.copyfile(src_pitch, os.path.join(folder, "pitch.ase"))
    with open(os.path.join(folder, "stadium.object"), "w", encoding="utf-8") as f:
        f.write(OBJECT_TEMPLATE.format(name=re.sub(r"[<>&]", "", name)))
    with open(os.path.join(folder, "name.txt"), "w", encoding="utf-8") as f:
        f.write(name + "\n")
    triangles = sum(len(m.faces) for m in all_meshes)
    return {"folder": folder, "name": name, "capacity": capacity, "triangles": triangles}


def main(argv=None):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--id", required=True, help="folder name: letters, digits, _ or -")
    p.add_argument("--name", help="name shown in the game (required without --spec)")
    p.add_argument("--spec", help="JSON description of an oval stadium, e.g. reais/mineirao.json")
    p.add_argument("--preset", choices=sorted(PRESETS), default="medium")
    p.add_argument("--rows", type=int, help="rows of seats per tier (4-40)")
    p.add_argument("--tiers", type=int, help="tiers of stands (1-3)")
    p.add_argument("--sides", help="sides with stands: N S (long sides) E W (behind goals)")
    p.add_argument("--corners", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--roof", help="sides with a roof, e.g. NS; empty for none")
    p.add_argument("--lights", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--color", default="#2e7d32", help="club colour, e.g. #1e50c8")
    p.add_argument("--random", action="store_true", help="random layout (see --seed)")
    p.add_argument("--seed", type=int, help="seed for --random (same seed, same stadium)")
    p.add_argument("--out", default=os.path.join(root, "data/media/objects/stadiums"))
    p.add_argument("--force", action="store_true", help="replace an existing stadium")
    args = p.parse_args(argv)
    if args.spec:
        import bowl
        try:
            info = bowl.generate(args.out, args.id, bowl.load_spec(args.spec),
                                 os.path.join(root, "data"), name=args.name, force=args.force)
        except (ValueError, OSError) as e:
            sys.exit(f"error: {e}")
        print(f"wrote {info['folder']}: {info['name']}, about {info['capacity']:,} seats, "
              f"{info['triangles']:,} triangles, {2 * info['outer'][0]:.0f} x "
              f"{2 * info['outer'][1]:.0f} m, perimeter {info['perimeter']:.0f} m, "
              f"roof at {info['height']:.1f} m")
        return
    if not args.name:
        p.error("--name is required (or use --spec)")

    settings = dict(PRESETS[args.preset])
    color = args.color
    if args.random:
        rng = random.Random(args.seed)
        sides = rng.choice(["NS", "NSE", "NSEW", "NSEW", "NSEW"])
        settings = dict(rows=rng.randint(8, 24), tiers=rng.choice([1, 1, 2, 2, 3]), sides=sides,
                        corners=rng.random() < 0.6,
                        roof="".join(s for s in sides if rng.random() < 0.5),
                        lights=rng.random() < 0.8)
        if args.color == "#2e7d32":
            color = "#%02x%02x%02x" % tuple(rng.randint(30, 220) for _ in range(3))
    for key in ("rows", "tiers", "sides", "corners", "roof", "lights"):
        value = getattr(args, key)
        if value is not None:
            settings[key] = value
    try:
        info = generate(args.out, args.id, args.name, color=color, data_root=os.path.join(root, "data"),
                        force=args.force, **settings)
    except ValueError as e:
        sys.exit(f"error: {e}")
    print(f"wrote {info['folder']}: {info['name']}, about {info['capacity']:,} seats, "
          f"{info['triangles']:,} triangles")


if __name__ == "__main__":
    main()
