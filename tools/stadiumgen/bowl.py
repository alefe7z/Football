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

import random

import seats as st
import stadiumgen as sg

LIMITS = {  # (min, max) for every number a spec may set
    "a": (60, 150), "b": (40, 130), "n_inner": (2, 6), "n_outer": (2, 6),
    "segments": (16, 400), "rows": (2, 80), "depth": (0.5, 1.5), "rise": (0.1, 1.0),
    "front_wall": (0.5, 6), "walkway": (0, 10), "boxes_height": (0, 10),
    "inner_offset": (-5, 80), "height": (1, 20), "count": (0, 400), "width": (0.3, 5),
    "radial": (0.3, 8), "seat_width": (0.4, 0.8), "band_segments": (1, 100),
    "occupancy": (0, 1), "tier": (1, 4),
}

# The image's top row sits at v = 1 (OpenGL convention; the .ase loader does not flip).
BANNER_TOP_V = 1.0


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


def _seat_materials(spec, folder, rel, data_root, segments, materials, meshes, n_tiers):
    """Seat colours and lettering from the spec. Returns (seat_mesh, banners):
    seat_mesh(taken, tier) lists (mesh, slices) for one row, skipping the lettered slices.

    seats.colors: colours for every tier, alternating in bands of band_segments slices;
    seats.tiers: one such list per tier instead (e.g. a different colour on each tier)."""
    seat_spec = spec.get("seats")
    banner_specs = spec.get("banners", [])
    if not isinstance(banner_specs, list) or len(banner_specs) > 4:
        raise ValueError("banners: a list of at most 4")
    everywhere = set(range(segments))
    if not seat_spec and not banner_specs:
        return (lambda taken, tier: [(meshes["crowd"], everywhere - taken)]), []
    crowd = st.read_png(os.path.join(data_root, sg.CROWD))
    rng = random.Random(stadium_seed(folder))
    by_tier = [[(meshes["crowd"], everywhere)] for _ in range(n_tiers)]
    if seat_spec:
        if not isinstance(seat_spec, dict):
            raise ValueError("seats: an object")
        per_tier = seat_spec.get("tiers")
        if per_tier is None:
            per_tier = [seat_spec.get("colors")] * n_tiers
        if not isinstance(per_tier, list) or len(per_tier) != n_tiers:
            raise ValueError("seats.tiers: one list of colours per tier")
        band = int(_num(seat_spec, "band_segments", 4))
        occupancy = _num(seat_spec, "occupancy", 0.6)
        made = {}
        for t, colors in enumerate(per_tier):
            if not isinstance(colors, list) or not 1 <= len(colors) <= 8:
                raise ValueError("seats: each tier needs a list of 1 to 8 colours")
            by_tier[t] = []
            for k, color in enumerate(colors):
                rgb = sg._hex_color(color)
                if rgb not in made:
                    name = f"seats_{len(made)}"
                    st.write_png_rgba(os.path.join(folder, f"{name}.png"),
                                      st.seat_tile(crowd, rgb, occupancy, rng))
                    materials[name] = {"diffuse": f"{rel}/{name}.png", "shine": 0.15}
                    meshes[name] = sg.Mesh(name, name)
                    made[rgb] = meshes[name]
                by_tier[t].append((made[rgb], {i for i in range(segments)
                                               if (i // band) % len(colors) == k}))
    banners = []
    for bi, b in enumerate(banner_specs):
        text = b.get("text")
        if not isinstance(text, str) or not 1 <= len(text) <= 40:
            raise ValueError("banner.text: 1 to 40 characters")
        st.text_mask(text)  # unsupported characters raise ValueError
        rows = b.get("rows")
        if (not isinstance(rows, list) or len(rows) != 2 or
                not all(isinstance(r, int) and not isinstance(r, bool) for r in rows) or
                not 1 <= rows[0] <= rows[1] <= 80):
            raise ValueError("banner.rows: [first, last] rows of the tier, counted from the front")
        banners.append({"text": text, "tier": int(_num(b, "tier")), "rows": rows,
                        "sectors": b.get("sectors"),
                        "color": sg._hex_color(b.get("color", "#ffffff")),
                        "background": sg._hex_color(b.get("background", "#000000")),
                        "occupancy": _num(b, "occupancy", 0.25), "index": bi})
        name = f"banner_{bi}"
        materials[name] = {"diffuse": f"{rel}/{name}.png", "shine": 0.15}
        meshes[name] = sg.Mesh(name, name)
    for b in banners:  # images are written once the block size is known
        b["crowd"], b["folder"], b["seed"] = crowd, folder, rng.random()

    def seat_mesh(taken, tier):
        return [(mesh, only - taken) for mesh, only in by_tier[tier]]
    return seat_mesh, banners


def stadium_seed(folder):
    return sum(map(ord, os.path.basename(folder)))


def _reading_order(plan, sector, segments):
    """Slices of a banner, left to right as seen from the pitch (decreasing angle)."""
    if not isinstance(sector, list) or len(sector) != 2:
        raise ValueError("banner.sectors: one [from, to] angle range")
    chosen = _sectors(plan, [sector], segments)
    if not chosen:
        raise ValueError("banner.sectors: no slice of the stands in that range")
    lo = sector[0]

    def rel_angle(i):
        x0, y0, _ = plan(i, 0, 0)
        x1, y1, _ = plan(i + 1, 0, 0)
        return (math.degrees(math.atan2(y0 + y1, x0 + x1)) - lo) % 360
    return sorted(chosen, key=rel_angle, reverse=True)


def _banner_row(plan, mesh, blk, row, d, z, t):
    """One row of a lettered block: each slice maps its share of the banner image."""
    first, last = blk["rows"][0] - 1, blk["rows"][1] - 1
    n_rows, n = last - first + 1, len(blk["order"])
    if "image" not in blk:
        arc = sum(math.dist(plan(i, d, 0)[:2], plan(i + 1, d, 0)[:2]) for i in blk["order"])
        tiles = max(1, round(arc / 4.0))
        blk["image"] = True
        st.write_png_rgba(os.path.join(blk["folder"], f"banner_{blk['index']}.png"),
                          st.banner(blk["crowd"], blk["text"], blk["background"], blk["color"],
                                    tiles, n_rows, blk["occupancy"], blk["seed"]))
    k_from_top = last - row  # image row 0 is the top (back) row of the block
    if BANNER_TOP_V == 1.0:
        v_hi = 1.0 - k_from_top / n_rows
        v_lo = v_hi - 1.0 / n_rows
    else:
        v_lo = k_from_top / n_rows
        v_hi = v_lo + 1.0 / n_rows
    v_mid = (v_lo + v_hi) / 2
    for k, i in enumerate(blk["order"]):
        u_left, u_right = k / n, (k + 1) / n  # slice i+1 is on the left (higher angle)
        a0, b0 = plan(i, d, z), plan(i + 1, d, z)
        a1, b1 = plan(i, d + t["depth"], z), plan(i + 1, d + t["depth"], z)
        c1, e1 = plan(i, d + t["depth"], z + t["rise"]), plan(i + 1, d + t["depth"], z + t["rise"])
        # tread: front edge is the lower half of the row band, like the crowd tiles
        _facing(mesh, a0, b0, b1, a1, "up",
                uv=((u_right, v_lo), (u_left, v_lo), (u_left, v_mid), (u_right, v_mid)))
        _facing(mesh, a1, b1, e1, c1, "in",
                uv=((u_right, v_mid), (u_left, v_mid), (u_left, v_hi), (u_right, v_hi)))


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
    seat_mesh, banners = _seat_materials(spec, folder, rel, data_root, segments, materials, meshes,
                                         len(tiers))

    depth_total = sum(t["rows"] * t["depth"] + t["walkway"] for t in tiers)
    plan = Plan(a, b, n_in, n_out, depth_total, segments)

    d, z, capacity = 0.0, 0.0, 0
    blocks = []
    for b in banners:
        if b["tier"] > len(tiers) or b["rows"][1] > tiers[b["tier"] - 1]["rows"]:
            raise ValueError("banner: tier or rows outside the stands")
        order = _reading_order(plan, b["sectors"], segments)
        blocks.append(dict(b, order=order, cells={(b["tier"] - 1, r, i) for r in range(
            b["rows"][0] - 1, b["rows"][1]) for i in order}))
    for tier_index, t in enumerate(tiers):
        if t["walkway"]:
            _sweep(plan, meshes["concrete"], d, z, d + t["walkway"], z, "up")
            d += t["walkway"]
        if t["boxes_height"]:  # glass fronts of the boxes, under the next tier
            _sweep(plan, meshes["boxes"], d, z, d, z + t["boxes_height"], "in")
            z += t["boxes_height"]
        _sweep(plan, meshes["wall"], d, z, d, z + t["front_wall"], "in")
        z += t["front_wall"]
        for row in range(int(t["rows"])):
            capacity += int(plan.perimeter(d + t["depth"] / 2) * 0.92 / seat_width)
            taken = set()
            for bi, blk in enumerate(blocks):
                if (tier_index, row, blk["order"][0]) in blk["cells"]:
                    _banner_row(plan, meshes[f"banner_{bi}"], blk, row, d, z, t)
                    taken |= set(blk["order"])
            for mesh, only in seat_mesh(taken, tier_index):
                _sweep(plan, mesh, d, z, d + t["depth"], z, "up", (0, 0.5), only=only)
                _sweep(plan, mesh, d + t["depth"], z, d + t["depth"], z + t["rise"],
                       "in", (0.5, 1), only=only)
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
