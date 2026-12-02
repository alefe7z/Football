"""Oval ("bowl") stadiums described by a JSON spec, for recreating real stadiums.

A bowl is a ring of stands around the pitch. Its plan is a superellipse
|x/a|^n + |y/b|^n = 1 that grows away from the pitch; the exponent can change
from the inside (n_inner: squarer, follows the pitch) to the outside (n_outer:
2 = ellipse). The cross-section, swept all the way round, is a list of tiers
with a band of boxes between them, a roof ring and radial frames ("portals")
outside. See reais/mineirao.json for a documented example.
"""

import json
import math
import os
import re
import shutil

import stadiumgen as sg

LIMITS = {  # (min, max) for every number a spec may set
    "a": (60, 150), "b": (40, 130), "n_inner": (2, 6), "n_outer": (2, 6),
    "segments": (16, 400), "rows": (2, 80), "depth": (0.5, 1.5), "rise": (0.1, 1.0),
    "front_wall": (0.5, 6), "walkway": (0, 10), "boxes_height": (0, 10),
    "inner_offset": (-5, 80), "height": (1, 20), "count": (0, 400), "width": (0.3, 5),
    "radial": (0.3, 8), "seat_width": (0.4, 0.8),
}


def _num(spec, key, default=None):
    value = spec.get(key, default)
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{key} must be a number")
    lo, hi = LIMITS[key]
    if not lo <= value <= hi:
        raise ValueError(f"{key} must be between {lo} and {hi}, got {value}")
    return float(value)


class Plan:
    """Points of the bowl: angle index i (0..segments) and distance d from the inner edge."""

    def __init__(self, a, b, n_inner, n_outer, depth_total, segments):
        self.a, self.b = a, b
        self.n_inner, self.n_outer, self.depth_total = n_inner, n_outer, depth_total
        # radial lines evenly spaced along the outermost curve (where the portals stand)
        fine = 4000
        pts = [self._raw(2 * math.pi * k / fine, depth_total) for k in range(fine + 1)]
        length = [0.0]
        for p, q in zip(pts, pts[1:]):
            length.append(length[-1] + math.dist(p, q))
        self.thetas, k = [], 0
        for i in range(segments):
            target = length[-1] * i / segments
            while length[k + 1] < target:
                k += 1
            t = (target - length[k]) / ((length[k + 1] - length[k]) or 1)
            self.thetas.append(2 * math.pi * (k + t) / fine)
        self.thetas.append(self.thetas[0] + 2 * math.pi)

    def _raw(self, theta, d):
        n = self.n_inner + (self.n_outer - self.n_inner) * min(1.0, d / self.depth_total)
        c, s = math.cos(theta), math.sin(theta)
        return ((self.a + d) * math.copysign(abs(c) ** (2 / n), c),
                (self.b + d) * math.copysign(abs(s) ** (2 / n), s))

    def __call__(self, i, d, z):
        x, y = self._raw(self.thetas[i], d)
        return (x, y, z)

    def perimeter(self, d):
        return sum(math.dist(self(i, d, 0)[:2], self(i + 1, d, 0)[:2])
                   for i in range(len(self.thetas) - 1))


def _facing(mesh, p0, p1, p2, p3, want, uv):
    """Quad whose front faces `want` ('up', 'in', 'down' or 'both')."""
    if want == "both":
        mesh.quad(p0, p1, p2, p3, uv=uv, double=True)
        return
    n = sg._normal(p0, p1, p2)
    cx, cy, cz = ((p0[k] + p2[k]) / 2 for k in range(3))
    target = {"up": (0, 0, 1), "down": (0, 0, -1), "in": (-cx, -cy, 0)}[want]
    if sum(n[k] * target[k] for k in range(3)) < 0:
        p0, p1, p2, p3 = p1, p0, p3, p2
        uv = (uv[1], uv[0], uv[3], uv[2])
    mesh.quad(p0, p1, p2, p3, uv=uv)


def _sweep(plan, mesh, d0, z0, d1, z1, want, v_range=(0, 1), tile=4.0, only=None):
    """Sweep the profile segment (d0, z0)-(d1, z1) round (or over the slices in `only`)."""
    for i in range(len(plan.thetas) - 1):
        if only is not None and i not in only:
            continue
        a0, b0 = plan(i, d0, z0), plan(i + 1, d0, z0)
        a1, b1 = plan(i, d1, z1), plan(i + 1, d1, z1)
        u = max(1.0, math.dist(a0, b0) / tile)
        _facing(mesh, a0, b0, b1, a1, want,
                uv=((0, v_range[0]), (u, v_range[0]), (u, v_range[1]), (0, v_range[1])))


def _oriented_box(mesh, corners):
    """corners: 4 bottom then 4 top points (same order). Faces point outwards."""
    centre = [sum(p[k] for p in corners) / 8 for k in range(3)]
    b, t = corners[:4], corners[4:]
    faces = [(b[0], b[1], b[2], b[3]), (t[0], t[1], t[2], t[3])]
    faces += [(b[k], b[(k + 1) % 4], t[(k + 1) % 4], t[k]) for k in range(4)]
    for p0, p1, p2, p3 in faces:
        n = sg._normal(p0, p1, p2)
        mid = [(p0[k] + p2[k]) / 2 - centre[k] for k in range(3)]
        if sum(n[k] * mid[k] for k in range(3)) < 0:
            p0, p1, p2, p3 = p1, p0, p3, p2
        mesh.quad(p0, p1, p2, p3)


def _sectors(plan, sectors, segments):
    """Slices whose middle lies in one of the [from, to] angle ranges (degrees,
    0 = behind the +x goal, 90 = the +y touchline, 270 = the -y touchline)."""
    if sectors is None:
        return set(range(segments))
    if not isinstance(sectors, list) or not all(
            isinstance(r, list) and len(r) == 2 and
            all(isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 360
                for v in r) for r in sectors):
        raise ValueError("roof.sectors: a list of [from, to] angles between 0 and 360")
    chosen = set()
    for i in range(segments):
        x0, y0, _ = plan(i, 0, 0)
        x1, y1, _ = plan(i + 1, 0, 0)
        angle = math.degrees(math.atan2(y0 + y1, x0 + x1)) % 360
        for lo, hi in sectors:
            if (lo <= angle <= hi) if lo <= hi else (angle >= lo or angle <= hi):
                chosen.add(i)
    return chosen


def load_spec(path):
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    if not isinstance(spec, dict) or spec.get("shape") != "bowl":
        raise ValueError("the spec must be a JSON object with \"shape\": \"bowl\"")
    return spec


def generate(out_dir, stadium_id, spec, data_root, name=None, force=False):
    if not sg._ID_RE.match(stadium_id):
        raise ValueError("id: letters, digits, '_' or '-' only (it becomes a folder name)")
    name = re.sub(r"[\x00-\x1f\x7f]", "", str(name or spec.get("name", ""))).strip()[:48]
    name = name or stadium_id
    plan_spec = spec.get("plan", {})
    a, b = _num(plan_spec, "a"), _num(plan_spec, "b")
    n_in, n_out = _num(plan_spec, "n_inner", 2.0), _num(plan_spec, "n_outer", 2.0)
    segments = int(_num(plan_spec, "segments", 88))
    tiers = spec.get("tiers")
    if not isinstance(tiers, list) or not 1 <= len(tiers) <= 4:
        raise ValueError("tiers: a list of 1 to 4 tiers")
    tiers = [{k: _num(t, k, dflt) for k, dflt in
              (("rows", None), ("depth", 0.85), ("rise", 0.4), ("front_wall", 1.1),
               ("walkway", 0), ("boxes_height", 0))} for t in tiers]
    seat_width = _num(spec, "seat_width", 0.5)

    # the pitch and the advertising boards must fit inside the first tier
    corner_x, corner_y = sg.PITCH_HALF_W + 5.5, sg.PITCH_HALF_H + 5.5
    if (corner_x / a) ** n_in + (corner_y / b) ** n_in > 1:
        raise ValueError("plan a/b/n_inner too small: the stands would cut the pitch corners")

    folder = os.path.join(out_dir, stadium_id)
    if os.path.exists(folder):
        if not force:
            raise ValueError(f"{folder} exists (use --force to replace it)")
        shutil.rmtree(folder)
    os.makedirs(folder)

    colors = spec.get("colors", {})
    pngs = {"wall": "#9ea3a8", "boxes": "#2c3a47", "roof": "#e8eaec", "lamp": "#fffbe6"}
    for key in pngs:
        rgb = sg._hex_color(colors.get(key, pngs[key]))
        sg.write_png(os.path.join(folder, f"{key}.png"), rgb)
    rel = f"media/objects/stadiums/{stadium_id}"
    materials = {
        "crowd": {"diffuse": sg.CROWD, "shine": 0.05},
        "concrete": {"diffuse": sg.CONCRETE, "shine": 0.1},
        "wall": {"diffuse": f"{rel}/wall.png", "shine": 0.2},
        "boxes": {"diffuse": f"{rel}/boxes.png", "shine": 0.8, "shine_strength": 0.6},
        "roof": {"diffuse": f"{rel}/roof.png", "shine": 0.4},
        "lights": {"diffuse": f"{rel}/lamp.png", "selfillum": 1.0,
                   "selfillum_map": f"{rel}/lamp.png"},
        "ground": {"diffuse": sg.GROUND, "shine": 0.0},
        "adboard": {"diffuse": sg.ADBOARD, "shine": 0.2},
    }
    meshes = {k: sg.Mesh(k, k) for k in materials if k != "adboard"}

    depth_total = sum(t["rows"] * t["depth"] + t["walkway"] for t in tiers)
    plan = Plan(a, b, n_in, n_out, depth_total, segments)

    d, z, capacity = 0.0, 0.0, 0
    for t in tiers:
        if t["walkway"]:
            _sweep(plan, meshes["concrete"], d, z, d + t["walkway"], z, "up")
            d += t["walkway"]
        if t["boxes_height"]:  # glass fronts of the boxes, under the next tier
            _sweep(plan, meshes["boxes"], d, z, d, z + t["boxes_height"], "in")
            z += t["boxes_height"]
        _sweep(plan, meshes["wall"], d, z, d, z + t["front_wall"], "in")
        z += t["front_wall"]
        for _ in range(int(t["rows"])):
            capacity += int(plan.perimeter(d + t["depth"] / 2) * 0.92 / seat_width)
            _sweep(plan, meshes["crowd"], d, z, d + t["depth"], z, "up", (0, 0.5))
            _sweep(plan, meshes["crowd"], d + t["depth"], z, d + t["depth"], z + t["rise"],
                   "in", (0.5, 1))
            d += t["depth"]
            z += t["rise"]
    top = z
    # back wall closing the bowl, seen from inside and outside
    _sweep(plan, meshes["concrete"], d, 0, d, top + 1.5, "both", (0, 2))

    roof = spec.get("roof")
    roof_z = top + 1.5
    if roof:
        inner = _num(roof, "inner_offset")
        roof_z = top + _num(roof, "height", 3.5)
        inner_z = roof_z - 1.0
        covered = _sectors(plan, roof.get("sectors"), segments)
        _sweep(plan, meshes["roof"], inner, inner_z, d + 1.0, roof_z, "both", tile=10.0,
               only=covered)
        _sweep(plan, meshes["roof"], inner, inner_z - 1.2, inner, inner_z, "both",
               only=covered)  # fascia
        if roof.get("lights", True):  # floodlights along the inner edge
            for i in sorted(covered)[::2]:
                p0, p1 = plan(i, inner + 0.6, inner_z - 1.3), plan(i + 1, inner + 0.6, inner_z - 1.3)
                q0, q1 = plan(i, inner + 1.6, inner_z - 1.3), plan(i + 1, inner + 1.6, inner_z - 1.3)
                _facing(meshes["lights"], p0, p1, q1, q0, "down", uv=((0, 0), (1, 0), (1, 1), (0, 1)))

    if spec.get("rim_lights"):  # floodlights all round the top of the bowl
        for i in range(0, segments, 2):
            p0, p1 = plan(i, d - 0.4, top + 1.5), plan(i + 1, d - 0.4, top + 1.5)
            q0, q1 = plan(i, d - 0.4, top + 3.5), plan(i + 1, d - 0.4, top + 3.5)
            _facing(meshes["lights"], p0, p1, q1, q0, "in", uv=((0, 0), (1, 0), (1, 1), (0, 1)))
            _facing(meshes["concrete"], p1, p0, q0, q1, "both", uv=((0, 0), (1, 0), (1, 1), (0, 1)))
        roof_z = max(roof_z, top + 3.5)

    portals = spec.get("portals")
    if portals:
        count = int(_num(portals, "count", segments))
        width, radial = _num(portals, "width", 1.0), _num(portals, "radial", 2.4)
        for k in range(count):
            i = round(k * segments / count) % segments
            x, y, _ = plan(i, d, 0)
            r = math.hypot(x, y) or 1.0
            ox, oy = x / r, y / r       # outwards
            tx, ty = -oy, ox            # along the ring
            corners = []
            for zz in (0.0, roof_z + 0.8):
                for su, sv in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
                    corners.append((x + tx * su * width / 2 + ox * (0.3 + sv * radial),
                                    y + ty * su * width / 2 + oy * (0.3 + sv * radial), zz))
            _oriented_box(meshes["concrete"], corners)

    ox, oy, _ = plan(0, d, 0)
    _, ey, _ = plan(segments // 4, d, 0)
    boards = sg.build_ground_and_boards(meshes, abs(ox) + 25, abs(ey) + 25)
    all_meshes = list(meshes.values()) + boards
    sg.write_ase(os.path.join(folder, "stadium.ase"), materials, all_meshes)
    shutil.copyfile(os.path.join(data_root, "media/objects/stadiums/test/pitch.ase"),
                    os.path.join(folder, "pitch.ase"))
    with open(os.path.join(folder, "stadium.object"), "w", encoding="utf-8") as f:
        f.write(sg.OBJECT_TEMPLATE.format(name=re.sub(r"[<>&]", "", name)))
    with open(os.path.join(folder, "name.txt"), "w", encoding="utf-8") as f:
        f.write(name + "\n")
    return {"folder": folder, "name": name, "capacity": capacity,
            "triangles": sum(len(m.faces) for m in all_meshes),
            "outer": (abs(ox), abs(ey)), "height": roof_z, "perimeter": plan.perimeter(d)}
