#!/usr/bin/env python3
"""Build the game's player body (fullbody.ase) from the MakeHuman base mesh.

MakeHuman's base mesh, targets, skeleton and weights are CC0
(https://github.com/makehumancommunity/makehuman, LICENSE.ASSETS.md). This
tool:

1. shapes an athlete with MakeHuman's macro targets (male, young, muscular, lean,
   a mix of ethnicities);
2. maps MakeHuman's 163 bones to the game's 13 joints and fits the body to the
   game's reference pose (the pose fullbody.ase is modelled in), bone by bone;
3. takes the kit layout (texture coordinates) and the parts (shirt and shorts,
   arms, head, knees, socks, boots, soles) from the current body, by projecting
   every new face on the nearest old face;
4. lifts the kit a little off the skin (shirt, shorts, socks, boots);
5. writes fullbody.ase with the weights the game reads (tools/bodytools/asebody.py).

Usage:
  makehuman_body.py --makehuman <makehuman/data> --skeleton skeleton.txt \
      [--old fullbody_original.ase] --out fullbody.ase

skeleton.txt is the game's own output with GF_DUMP_SKELETON=1 (one
"[skeleton] index name x y z" line per joint). Needs numpy.
"""

import argparse
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asebody  # noqa: E402

# MakeHuman bone -> game joint (asebody.JOINTS order). Bones not listed belong
# to the head (face, eyes, jaw, tongue) or follow these rules by side.
BODY, MIDDLE, NECK = 0, 1, 2
SIDE = {"L": {"shoulder": 3, "elbow": 4, "thigh": 7, "knee": 8, "ankle": 9},
        "R": {"shoulder": 5, "elbow": 6, "thigh": 10, "knee": 11, "ankle": 12}}

# the athlete (MakeHuman macro values, 0..1)
DEFAULT_SHAPE = {"muscle": 0.8, "weight": 0.42,
                 "race": {"caucasian": 0.45, "african": 0.35, "asian": 0.20}}

# how far each part of the kit stands off the skin (metres)
OFFSETS = {"body": 0.012, "sock_left": 0.004, "sock_right": 0.004, "shoe_left": 0.009,
           "shoe_right": 0.009, "sole_left": 0.009, "sole_right": 0.009}


def game_joint(bone):
    name, _, side = bone.partition(".")
    if side in SIDE:
        s = SIDE[side]
        if name.startswith(("shoulder", "upperarm")):
            return s["shoulder"]
        if name.startswith(("lowerarm", "wrist", "metacarpal", "finger")):
            return s["elbow"]
        if name.startswith("upperleg"):
            return s["thigh"]
        if name.startswith("lowerleg"):
            return s["knee"]
        if name.startswith(("foot", "toe")):
            return s["ankle"]
        if name.startswith(("clavicle", "breast")):
            return MIDDLE
        if name.startswith("pelvis"):
            return BODY
        return NECK  # face muscles, eyes...
    if name in ("root", "spine05", "spine04"):
        return BODY
    if name in ("spine03", "spine02", "spine01"):
        return MIDDLE
    return NECK  # neck01-03, head, jaw, tongue, face


# ---------------------------------------------------------------------------
# MakeHuman files


def read_obj(path):
    verts, uvs, faces = [], [], []
    group = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                uvs.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("g "):
                group = line.split(None, 1)[1].strip()
            elif line.startswith("f "):
                corners = [c.split("/") for c in line.split()[1:]]
                faces.append((group, [int(c[0]) - 1 for c in corners],
                              [int(c[1]) - 1 if len(c) > 1 and c[1] else -1 for c in corners]))
    return np.array(verts), np.array(uvs), faces


def read_target(path):
    idx, delta = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            p = line.split()
            idx.append(int(p[0]))
            delta.append([float(p[1]), float(p[2]), float(p[3])])
    return np.array(idx, dtype=int), np.array(delta, dtype=float).reshape(-1, 3)


def _blend(value):
    """MakeHuman macro interpolation: value 0..1 -> weights of min/average/max."""
    if value < 0.5:
        return {"min": (0.5 - value) * 2, "average": 1 - (0.5 - value) * 2, "max": 0.0}
    return {"min": 0.0, "average": 1 - (value - 0.5) * 2, "max": (value - 0.5) * 2}


def shape(verts, data, shape_spec):
    """Apply the macro targets for a young male with the given muscle, weight and race."""
    out = verts.copy()
    macro = os.path.join(data, "targets", "macrodetails")
    muscle, weight = _blend(shape_spec["muscle"]), _blend(shape_spec["weight"])
    for m, wm in muscle.items():
        for w, ww in weight.items():
            k = wm * ww
            if k <= 0:
                continue
            name = f"universal-male-young-{m}muscle-{w}weight.target"
            idx, delta = read_target(os.path.join(macro, name))
            out[idx] += k * delta
    for race, k in shape_spec["race"].items():
        if k > 0:
            idx, delta = read_target(os.path.join(macro, f"{race}-male-young.target"))
            out[idx] += k * delta
    return out


def read_skeleton_mh(data):
    with open(os.path.join(data, "rigs", "default.mhskel"), encoding="utf-8") as f:
        skel = json.load(f)
    with open(os.path.join(data, "rigs", "default_weights.mhw"), encoding="utf-8") as f:
        weights = json.load(f)["weights"]
    return skel, weights


def joint_positions(verts, skel):
    return {name: verts[idx].mean(axis=0) for name, idx in skel["joints"].items()}


def to_game(p):
    """MakeHuman (decimetres, Y up, facing +Z) -> game (metres, Z up, facing -Y)."""
    p = np.asarray(p, dtype=float)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], axis=-1) * 0.1


# ---------------------------------------------------------------------------
# fitting


def read_game_skeleton(path):
    joints = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.search(r"\[skeleton\]\s+(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", line)
            if m:
                joints[int(m.group(1))] = np.array([float(m.group(k)) for k in (3, 4, 5)])
    missing = [j for j in range(len(asebody.JOINTS)) if j not in joints]
    if missing:
        raise ValueError(f"skeleton file lacks joints {missing}")
    return joints


def rotation_between(a, b):
    """Smallest rotation taking direction a to direction b (3x3)."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c > 1 - 1e-9:
        return np.eye(3)
    if c < -1 + 1e-9:
        axis = np.cross(a, [1, 0, 0])
        if np.linalg.norm(axis) < 1e-6:
            axis = np.cross(a, [0, 1, 0])
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


class Segment:
    """v -> head_target + R * S * (v - head_source), S stretching along the bone."""

    def __init__(self, src_a, src_b, tgt_a, tgt_b, stretch):
        d_src, d_tgt = src_b - src_a, tgt_b - tgt_a
        self.src_a, self.tgt_a = src_a, tgt_a
        self.R = rotation_between(d_src, d_tgt)
        u = d_src / np.linalg.norm(d_src)
        s = np.linalg.norm(d_tgt) / np.linalg.norm(d_src) if stretch else 1.0
        self.S = np.eye(3) + (s - 1) * np.outer(u, u)

    def apply(self, v):
        return self.tgt_a + (v - self.src_a) @ (self.R @ self.S).T


def old_part_points(parts, joint):
    """Old body vertices weighted fully to one joint."""
    pts = []
    for p in parts:
        for f, face in enumerate(p.faces):
            for corner, i in enumerate(face):
                w = p.weights[f][corner]
                if len(w) == 1 and joint in w:
                    pts.append(p.verts[i])
    return np.array(pts)


def fit(verts_mh, skel, mh_weights_game, game, old_parts):
    """Pose and size the MakeHuman body on the game's reference skeleton."""
    J = {k: to_game(v) for k, v in joint_positions(verts_mh, skel).items()}

    def bone_head(b):
        return J[skel["bones"][b]["head"]]

    def bone_tail(b):
        return J[skel["bones"][b]["tail"]]

    v = to_game(verts_mh)
    # global size: the limbs (the game's torso is longer than a real one's and
    # is stretched on its own below)
    mh_hips = (bone_head("upperleg01.L") + bone_head("upperleg01.R")) / 2
    g_hips = (game[7] + game[10]) / 2
    pairs = []
    for side, sd in SIDE.items():
        pairs += [((bone_head(f"upperleg01.{side}"), bone_head(f"lowerleg01.{side}")),
                   (game[sd["thigh"]], game[sd["knee"]])),
                  ((bone_head(f"lowerleg01.{side}"), bone_head(f"foot.{side}")),
                   (game[sd["knee"]], game[sd["ankle"]])),
                  ((bone_head(f"upperarm01.{side}"), bone_head(f"lowerarm01.{side}")),
                   (game[sd["shoulder"]], game[sd["elbow"]]))]
    scale = (sum(np.linalg.norm(b - a) for _, (a, b) in pairs) /
             sum(np.linalg.norm(b - a) for (a, b), _ in pairs))
    J = {k: (p - mh_hips) * scale + g_hips for k, p in J.items()}
    v = (v - mh_hips) * scale + g_hips

    segs = {}
    hips = (bone_head("upperleg01.L") + bone_head("upperleg01.R")) / 2
    mh_shoulders = (bone_head("upperarm01.L") + bone_head("upperarm01.R")) / 2
    g_shoulders = (game[3] + game[5]) / 2
    segs[BODY] = Segment(hips, bone_head("spine03"), g_hips, game[MIDDLE], False)
    segs[MIDDLE] = Segment(bone_head("spine03"), mh_shoulders, game[MIDDLE], g_shoulders, True)
    old_head = old_part_points(old_parts, NECK).mean(axis=0)
    head_verts = v[mh_weights_game[:, NECK] > 0.99]
    segs[NECK] = Segment(mh_shoulders, head_verts.mean(axis=0), game[NECK], old_head, True)
    for side, s in SIDE.items():
        sh, el, th, kn, an = (s[k] for k in ("shoulder", "elbow", "thigh", "knee", "ankle"))
        segs[sh] = Segment(bone_head(f"upperarm01.{side}"), bone_head(f"lowerarm01.{side}"),
                           game[sh], game[el], True)
        hand = old_part_points(old_parts, el)
        tip = hand[np.argmax(np.linalg.norm(hand - game[el], axis=1))]
        mh_tip = np.mean([bone_tail(f"finger{k}-3.{side}") for k in (2, 3, 4)], axis=0)
        segs[el] = Segment(bone_head(f"lowerarm01.{side}"), mh_tip, game[el], tip, False)
        segs[th] = Segment(bone_head(f"upperleg01.{side}"), bone_head(f"lowerleg01.{side}"),
                           game[th], game[kn], True)
        segs[kn] = Segment(bone_head(f"lowerleg01.{side}"), bone_head(f"foot.{side}"),
                           game[kn], game[an], True)
        shoe = old_part_points(old_parts, an)
        toe = shoe[np.argmax(np.linalg.norm(shoe - game[an], axis=1))]
        mh_toe = bone_tail(f"toe3-1.{side}") if f"toe3-1.{side}" in skel["bones"] else bone_tail(f"foot.{side}")
        segs[an] = Segment(bone_head(f"foot.{side}"), mh_toe, game[an], toe, True)
    out = np.zeros_like(v)
    for j, seg in segs.items():
        out += mh_weights_game[:, j:j + 1] * seg.apply(v)
    # the hairstyles were made for the old head: give the new one the same height
    old_pts = old_part_points(old_parts, NECK)
    head = mh_weights_game[:, NECK] > 0.99
    k = 1.0  # MakeHuman's own head size (the old head was narrow and had no ears)
    centre = out[head].mean(axis=0)
    w = mh_weights_game[:, NECK:NECK + 1]
    out = out + w * (centre + k * (out - centre) - out)
    shift = old_head - out[head].mean(axis=0)
    out = out + w * shift
    return out, v, (lambda p: (to_game(p) - mh_hips) * scale + g_hips)


def game_weights(n_verts, mh_weights):
    """Per vertex weights over the 13 game joints, normalized."""
    W = np.zeros((n_verts, len(asebody.JOINTS)))
    for bone, pairs in mh_weights.items():
        j = game_joint(bone)
        for vi, w in pairs:
            if vi < n_verts:
                W[vi, j] += w
    total = W.sum(axis=1, keepdims=True)
    total[total == 0] = 1
    return W / total


# ---------------------------------------------------------------------------
# kit layout and parts from the old body


def old_faces(parts):
    rows = []
    for pi, p in enumerate(parts):
        for f, face in enumerate(p.faces):
            P = np.array([p.verts[i] for i in face])
            UV = np.array([p.uvs[i] for i in p.uv_faces[f]])
            rows.append((pi, P, UV))
    return rows


def project_uv(points, tri, uv):
    """Barycentric coordinates of points on the plane of tri -> uv."""
    a, b, c = tri
    v0, v1 = b - a, c - a
    d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
    den = d00 * d11 - d01 * d01 or 1e-12
    out = []
    for p in points:
        v2 = p - a
        d20, d21 = v2 @ v0, v2 @ v1
        y = (d11 * d20 - d01 * d21) / den
        z = (d00 * d21 - d01 * d20) / den
        # stay inside the old face: outside it lie other parts of the texture
        bary = np.clip([1 - y - z, y, z], 0.0, 1.0)
        bary = bary / bary.sum() if bary.sum() > 0 else np.array([1 / 3] * 3)
        out.append(tuple(bary @ uv))
    return out


# where the kit ends along each bone (0 = joint, 1 = next joint)
SLEEVE_END, SHORTS_END, KNEE_END, SOCK_END = 0.40, 0.52, 0.20, 0.86


def classify(v, tris, W, game, ends, v_mh=None, mh_collar=None):
    """Part kind of every triangle: shirt, shorts, arm, head, knee, sock, shoe, sole.
    Hems are straight cuts along the bones, like real sleeves and socks."""
    centre = v[tris].mean(axis=1)
    joint = W[tris].sum(axis=1).argmax(axis=1)
    normal = np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]])
    normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-12
    up = game[NECK] - game[MIDDLE]
    up /= np.linalg.norm(up)
    kinds = []
    for t_index, c, j, n in zip(((t,) for t in tris), centre, joint, normal):
        kind = "head" if j == NECK else "shirt"
        t = 0.0
        if j in (MIDDLE, NECK) and mh_collar is not None:
            # round collar, lower at the front, measured on the unposed MakeHuman body
            kind = "shirt" if collar_height(v_mh[t_index[0]].mean(axis=0), mh_collar) < 0 else "head"
        for side in SIDE.values():
            if j not in side.values():
                continue
            a, b = game[j], ends[j]
            t = float((c - a) @ (b - a) / ((b - a) @ (b - a)))
            if j == side["shoulder"]:
                kind = "shirt" if t < SLEEVE_END else "arm"
            elif j == side["elbow"]:
                kind = "arm"
            elif j == side["thigh"]:
                kind = "shorts" if t < SHORTS_END else "knee"
            elif j == side["knee"]:
                kind = "knee" if t < KNEE_END else ("sock" if t < SOCK_END else "shoe")
            else:
                kind = "shoe"
            if kind == "shoe" and n[2] < -0.55 and c[2] < game[side["ankle"]][2] * 0.6:
                kind = "sole"
        kinds.append((kind, int(j), t))
    return kinds


def collar_height(p, mh_collar):
    """Height of a point above the collar line (negative: under the shirt). Round
    collar, lower at the front; measured on the unposed MakeHuman body."""
    neck, chest = mh_collar
    axis = (neck - chest) / np.linalg.norm(neck - chest)
    d = p - neck
    front = max(0.0, -d[1])
    side = abs(d[0])
    return d @ axis - (-0.02 - 0.5 * front + 0.35 * max(0.0, side - 0.05))


def old_part_for(old_parts, header_materials, kind, joint):
    """The old part a new triangle belongs to (same material, moved by the joint)."""
    material = {"shirt": "kit", "shorts": "kit", "sock": "kit", "arm": "arm", "head": "skin",
                "knee": "knee", "shoe": "shoe", "sole": "shoe_sole"}[kind]
    best = None
    for pi, p in enumerate(old_parts):
        if header_materials.get(p.material) != material:
            continue
        joints = {j for fw in p.weights for w in fw for j in w}
        if kind in ("shirt", "shorts") and p.name != "body":
            continue
        if kind == "sock" and p.name == "body":
            continue
        if joint in joints or kind in ("shirt", "shorts", "head"):
            return pi
        best = pi if best is None else best
    return best


def closest_points(points, tris, all_candidates=False):
    """Closest point on a set of triangles (n x 3 x 3) for each point (or, with
    all_candidates, the closest point on every triangle for the single point)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    out = np.empty_like(points)
    for k, p in enumerate(points):
        ab, ac, ap = b - a, c - a, p - a
        d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
        bp, cp = p - b, p - c
        d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
        d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
        va = d3 * d6 - d5 * d4
        vb = d5 * d2 - d1 * d6
        vc = d1 * d4 - d3 * d2
        denom = va + vb + vc
        denom[denom == 0] = 1e-12
        v = np.clip(vb / denom, 0, 1)
        w = np.clip(vc / denom, 0, 1)
        s = v + w
        over = s > 1
        v[over] /= s[over]
        w[over] /= s[over]
        q = a + ab * v[:, None] + ac * w[:, None]
        if all_candidates:
            return q
        out[k] = q[np.argmin(((q - p) ** 2).sum(1))]
    return out


HEMS = {frozenset({"shirt", "arm"}): ("shoulder", SLEEVE_END),
        frozenset({"shorts", "knee"}): ("thigh", SHORTS_END),
        frozenset({"knee", "sock"}): ("knee", KNEE_END),
        frozenset({"sock", "shoe"}): ("knee", SOCK_END)}


def straighten_hems(v, kind_of_vertex, game, ends):
    """Vertices on a sleeve, shorts or sock edge are moved along the bone onto the
    cut, so the edge is a straight ring instead of following the triangles."""
    v = v.copy()
    for i, kinds in enumerate(kind_of_vertex):
        if len(kinds) != 2 or frozenset(kinds) not in HEMS:
            continue
        bone, cut = HEMS[frozenset(kinds)]
        side = SIDE["L"] if v[i][0] > 0 else SIDE["R"]
        a, b = game[side[bone]], ends[side[bone]]
        axis = b - a
        t = float((v[i] - a) @ axis / (axis @ axis))
        if abs(t - cut) < 0.12:  # only near the cut (never pull across the limb)
            v[i] = v[i] + (cut - t) * axis
    return v


def uv_islands(parts, rows):
    """Island number of every old face: faces of a part joined by shared texture
    coordinates (a panel of the kit texture, a sleeve, a sock...)."""
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    keys = []
    for pi, p in enumerate(parts):
        for f, uf in enumerate(p.uv_faces):
            corners = [(pi, asebody._key(p.uvs[i])) for i in uf]
            for c in corners[1:]:
                parent[find(c)] = find(corners[0])
            keys.append(corners[0])
    return [find(k) for k in keys]


def closest_bary(p, tris):
    """Index of the nearest triangle and the barycentric coordinates of the nearest point."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    q = closest_points(p[None, :], tris, all_candidates=True)
    k = int(np.argmin(((q - p) ** 2).sum(1)))
    v0, v1, v2 = b[k] - a[k], c[k] - a[k], q[k] - a[k]
    d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
    d20, d21 = v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01 or 1e-12
    y = (d11 * d20 - d01 * d21) / den
    z = (d00 * d21 - d01 * d20) / den
    bary = np.clip([1 - y - z, y, z], 0, 1)
    return k, bary / bary.sum()


def neighbours(n, tris):
    nb = [set() for _ in range(n)]
    for a, b, c in tris:
        nb[a] |= {b, c}
        nb[b] |= {a, c}
        nb[c] |= {a, b}
    return [np.array(sorted(x), dtype=int) for x in nb]


def smooth(v, nb, movable, iterations, taubin=True):
    """Laplacian (Taubin: no shrinking) smoothing of the movable vertices only."""
    idx = np.nonzero(movable)[0]
    for _ in range(iterations):
        for k in ((0.5, -0.53) if taubin else (0.6,)):
            avg = np.array([v[nb[i]].mean(axis=0) for i in idx])
            v[idx] += k * (avg - v[idx])
    return v


def curl_fingers(verts, skel, mh_w, J):
    """Relaxed hands: bend the fingers towards the palm (MakeHuman space)."""
    out = verts.copy()
    weights = {b: (np.array([i for i, _ in pairs], dtype=int), np.array([w for _, w in pairs]))
               for b, pairs in mh_w.items()}
    for side in ("L", "R"):
        def head(b):
            return J[skel["bones"][b]["head"]]

        def tail(b):
            return J[skel["bones"][b]["tail"]]

        along = tail(f"finger3-3.{side}") - head(f"finger3-1.{side}")
        across = head(f"finger5-1.{side}") - head(f"finger2-1.{side}")
        palm = np.cross(along, across)
        palm /= np.linalg.norm(palm)
        centre = np.mean([head(f"finger{k}-1.{side}") for k in (2, 3, 4, 5)], axis=0)
        if palm @ (head(f"finger1-2.{side}") - centre) < 0:
            palm = -palm  # the thumb sits on the palm side
        for k in range(1, 6):
            angles = (8, 14, 12) if k == 1 else (28, 42, 32)
            T = np.eye(4)
            for seg, angle in zip((1, 2, 3), angles):
                bone = f"finger{k}-{seg}.{side}"
                if bone not in weights:
                    continue
                h = head(bone)
                d = tail(bone) - h
                axis = np.cross(d, palm)
                axis /= np.linalg.norm(axis)
                R = _axis_angle(axis, math.radians(angle))
                local = np.eye(4)
                local[:3, :3] = R
                local[:3, 3] = h - R @ h
                T = T @ local
                idx, w = weights[bone]
                p = np.c_[verts[idx], np.ones(len(idx))] @ T.T
                out[idx] += w[:, None] * (p[:, :3] - verts[idx])
    return out


def _axis_angle(axis, angle):
    x, y, z = axis
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


EYE_TEXTURE = "media/objects/players/textures/eye.png"


def write_eye_texture(path, size=64):
    """White of the eye, brown iris, black pupil (iris in the middle of the image)."""
    import struct
    import zlib
    rows = []
    for y in range(size):
        row = b"\x00"
        for x in range(size):
            r = math.hypot(x + 0.5 - size / 2, y + 0.5 - size / 2) / (size / 2)
            if r < 0.16:
                c = (12, 10, 10)
            elif r < 0.36:
                k = 0.75 + 0.25 * math.sin(math.atan2(y - size / 2, x - size / 2) * 9)
                c = (int(92 * k), int(58 * k), int(32 * k))
            elif r < 0.40:
                c = (40, 28, 20)
            else:
                c = (232, 226, 218)
            row += bytes(c)
        rows.append(row)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(
            ">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def add_material(header, name, bitmap):
    """Append a textured material to the .ase material list; returns (header, index)."""
    count = int(re.search(r"\*MATERIAL_COUNT (\d+)", header).group(1))
    block = (f'\t*MATERIAL {count} {{\n\t\t*MATERIAL_NAME "{name}"\n\t\t*MATERIAL_CLASS "Standard"\n'
             '\t\t*MATERIAL_AMBIENT 0.5880\t0.5880\t0.5880\n\t\t*MATERIAL_DIFFUSE 0.5880\t0.5880\t0.5880\n'
             '\t\t*MATERIAL_SPECULAR 0.9000\t0.9000\t0.9000\n\t\t*MATERIAL_SHINE 0.6000\n'
             '\t\t*MATERIAL_SHINESTRENGTH 0.8000\n\t\t*MATERIAL_TRANSPARENCY 0.0000\n'
             '\t\t*MATERIAL_WIRESIZE 1.0000\n\t\t*MATERIAL_SHADING Blinn\n\t\t*MATERIAL_XP_FALLOFF 0.0000\n'
             '\t\t*MATERIAL_SELFILLUM 0.0000\n\t\t*MATERIAL_FALLOFF In\n\t\t*MATERIAL_XP_TYPE Filter\n'
             f'\t\t*MAP_DIFFUSE {{\n\t\t\t*MAP_NAME "{name}"\n\t\t\t*MAP_CLASS "Bitmap"\n'
             '\t\t\t*MAP_SUBNO 1\n\t\t\t*MAP_AMOUNT 1.0000\n'
             f'\t\t\t*BITMAP "{bitmap}"\n\t\t\t*MAP_TYPE Screen\n\t\t\t*UVW_U_OFFSET 0.0000\n'
             '\t\t\t*UVW_V_OFFSET 0.0000\n\t\t\t*UVW_U_TILING 1.0000\n\t\t\t*UVW_V_TILING 1.0000\n'
             '\t\t\t*UVW_ANGLE 0.0000\n\t\t\t*UVW_BLUR 1.0000\n\t\t\t*UVW_BLUR_OFFSET 0.0000\n'
             '\t\t\t*UVW_NOUSE_AMT 1.0000\n\t\t\t*UVW_NOISE_SIZE 1.0000\n\t\t\t*UVW_NOISE_LEVEL 1\n'
             '\t\t\t*UVW_NOISE_PHASE 0.0000\n\t\t\t*BITMAP_FILTER Pyramidal\n\t\t}\n\t}\n')
    header = header.replace(f"*MATERIAL_COUNT {count}", f"*MATERIAL_COUNT {count + 1}", 1)
    end = header.rindex("}")  # closes *MATERIAL_LIST
    return header[:end] + block + header[end:], count


def build(data, skeleton_path, old_path, out_path, shape_spec=DEFAULT_SHAPE, log=print,
          eye_texture_out=None, natural_out=None):
    header, old_parts = asebody.read(old_path)
    materials = dict((int(i), n) for i, n in
                     re.findall(r'\*MATERIAL (\d+) \{\s*\*MATERIAL_NAME "([^"]+)"', header))
    game = read_game_skeleton(skeleton_path)
    verts, _, faces = read_obj(os.path.join(data, "3dobjs", "base.obj"))
    verts = shape(verts, data, shape_spec)
    skel, mh_w = read_skeleton_mh(data)
    verts = curl_fingers(verts, skel, mh_w, joint_positions(verts, skel))
    W = game_weights(len(verts), mh_w)
    eye_groups = ("helper-l-eye", "helper-r-eye")
    eye_idx = sorted({i for g, idx, _ in faces if g in eye_groups for i in idx})
    W[eye_idx] = 0
    W[eye_idx, NECK] = 1
    v, v_mh, mh_to_game = fit(verts, skel, W, game, old_parts)

    # triangles of the body (and eyes), compact vertex numbers
    keep = [f for f in faces if f[0] == "body" or f[0] in eye_groups]
    used = sorted({i for _, idx, _ in keep for i in idx})
    remap = {old: new for new, old in enumerate(used)}
    eye_set = {remap[i] for i in eye_idx}
    v, W, v_mh = v[used], W[used], v_mh[used]
    tris, is_eye = [], []
    for g, idx, _ in keep:
        idx = [remap[i] for i in idx]
        for t in ([idx[0], idx[1], idx[2]], [idx[0], idx[2], idx[3]])[:len(idx) - 2]:
            tris.append(t)
            is_eye.append(g in eye_groups)
    tris, is_eye = np.array(tris), np.array(is_eye)

    # where each bone ends, in the game pose (for the hems)
    ends = {}
    for side in SIDE.values():
        hand = old_part_points(old_parts, side["elbow"])
        shoe = old_part_points(old_parts, side["ankle"])
        ends[side["shoulder"]] = game[side["elbow"]]
        ends[side["elbow"]] = hand[np.argmax(np.linalg.norm(hand - game[side["elbow"]], axis=1))]
        ends[side["thigh"]] = game[side["knee"]]
        ends[side["knee"]] = game[side["ankle"]]
        ends[side["ankle"]] = shoe[np.argmax(np.linalg.norm(shoe - game[side["ankle"]], axis=1))]
    body_tris = tris[~is_eye]
    J_mh = joint_positions(verts, skel)
    mh_collar = tuple(mh_to_game(J_mh[skel["bones"][b]["head"]]) for b in ("neck01", "spine01"))
    kinds = classify(v, body_tris, W, game, ends, v_mh, mh_collar)

    # shape the kit: smooth the shirt and shorts (cloth, not muscles), boots instead of toes
    nb = neighbours(len(v), body_tris)
    kind_of_vertex = [set() for _ in range(len(v))]
    for (kind, _, _), t in zip(kinds, body_tris):
        for i in t:
            kind_of_vertex[i].add(kind)
    interior = lambda ks: np.array([kv <= ks and len(kv) > 0 for kv in kind_of_vertex])

    boots = np.nonzero(interior({"shoe", "sole"}))[0]
    boot_tris = np.array([[p.verts[i] for i in f] for p in old_parts
                          if materials.get(p.material) in ("shoe", "shoe_sole") for f in p.faces])

    def dress(v, on_old_boots):
        v = smooth(v, nb, interior({"shirt", "shorts"}), 12)
        if on_old_boots:  # the feet take the shape of the old boots (no toes)...
            v[boots] = closest_points(v[boots], boot_tris)
        else:
            v = smooth(v, nb, interior({"shoe", "sole"}), 120, taubin=False)
        v = smooth(v, nb, interior({"shoe", "sole"}), 10)  # ...rounded off
        v = smooth(v, nb, interior({"sock"}), 4)
        # off the skin, ramped at the hems
        off_kind = {"shirt": 0.014, "shorts": 0.02, "sock": 0.004, "shoe": 0.004, "sole": 0.004}
        normals = np.zeros_like(v)
        fn = np.cross(v[body_tris[:, 1]] - v[body_tris[:, 0]], v[body_tris[:, 2]] - v[body_tris[:, 0]])
        for k in range(3):
            np.add.at(normals, body_tris[:, k], fn)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
        # shirts and shorts hang looser towards their hems
        off = np.zeros(len(v))
        for (kind, _, t), tri in zip(kinds, body_tris):
            o = off_kind.get(kind, 0.0)
            if kind == "shorts":
                o += 0.016 * min(1.0, max(0.0, t / SHORTS_END))
            elif kind == "shirt" and t > 0:
                o += 0.012 * min(1.0, t / SLEEVE_END)
            off[tri] = np.maximum(off[tri], o)
        for _ in range(3):  # soften the step at the hems
            off = np.array([0.5 * off[i] + 0.5 * off[nb[i]].mean() if len(nb[i]) else off[i]
                            for i in range(len(v))])
        return v + normals * off[:, None]

    natural = dress(v_mh.copy(), False) if natural_out else None  # standing, for pictures
    v = dress(v, True)
    v = straighten_hems(v, kind_of_vertex, game, ends)
    # the collar edge: onto the collar line, along the neck
    up = (game[NECK] - game[MIDDLE]) / np.linalg.norm(game[NECK] - game[MIDDLE])
    for i, kv in enumerate(kind_of_vertex):
        if kv == {"shirt", "head"}:
            h = collar_height(v_mh[i], mh_collar)
            if abs(h) < 0.03:
                v[i] = v[i] - h * up

    rows = old_faces(old_parts)
    part_rows = {}
    for r_i, r in enumerate(rows):
        part_rows.setdefault(r[0], []).append(r_i)
    part_centres = {pi: np.array([rows[r][1].mean(axis=0) for r in rs]) for pi, rs in part_rows.items()}

    islands = uv_islands(old_parts, rows)
    island_tris, island_uvs = {}, {}
    for r_i, isl in enumerate(islands):
        island_tris.setdefault(isl, []).append(rows[r_i][1])
        island_uvs.setdefault(isl, []).append(rows[r_i][2])
    island_tris = {k: np.array(x) for k, x in island_tris.items()}
    island_uvs = {k: np.array(x) for k, x in island_uvs.items()}
    uv_cache = {}

    def _unit(n):
        return n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12)
    part_normals = {pi: _unit(np.array([np.cross(rows[r][1][1] - rows[r][1][0], rows[r][1][2] - rows[r][1][0])
                                        for r in rs])) for pi, rs in part_rows.items()}

    header, eye_material = add_material(header, "eye", EYE_TEXTURE)
    skin_material = next((i for i, n in materials.items() if n == "skin"), None)
    if eye_texture_out:
        write_eye_texture(eye_texture_out)
    new_parts = {}

    def part_named(name, template):
        if name not in new_parts:
            part = asebody.Part(name)
            part.head = template.head.replace(f'"{template.name}"', f'"{name}"')
            part.tail = template.tail
            part.material = template.material
            new_parts[name] = (part, {})
        return new_parts[name]

    def add_face(part, local, t, uv):
        face, uv_face, wf = [], [], []
        for corner, gi in enumerate(t):
            if gi not in local:
                local[gi] = len(part.verts)
                part.verts.append(tuple(float(x) for x in v[gi]))
            face.append(local[gi])
            part.uvs.append(uv[corner])
            uv_face.append(len(part.uvs) - 1)
            wf.append({j: float(W[gi, j]) for j in np.nonzero(W[gi] > 0.02)[0]})
        part.faces.append(tuple(face))
        part.uv_faces.append(tuple(uv_face))
        part.weights.append(tuple(wf))

    for t, (kind, joint, _) in zip(body_tris, kinds):
        pi = old_part_for(old_parts, materials, kind, joint)
        old = old_parts[pi]
        part, local = part_named(old.name, old)
        if kind in ("arm", "knee") and skin_material is not None:
            part.material = skin_material
            part.tail = re.sub(r"\*MATERIAL_REF \d+", f"*MATERIAL_REF {skin_material}", part.tail)
        c = v[t].mean(axis=0)
        n = _unit(np.cross(v[t[1]] - v[t[0]], v[t[2]] - v[t[0]]))
        # near, and facing the same way: the seams between front and back panels
        # then follow the body's outline instead of zigzagging
        score = np.linalg.norm(part_centres[pi] - c, axis=1) + 0.3 * (1 - part_normals[pi] @ n)
        r = part_rows[pi][int(np.argmin(score))]
        island = islands[r]
        uv = []
        for gi in t:  # each corner: nearest point of the old surface, same uv island
            key = (gi, island)
            if key not in uv_cache:
                k, bary = closest_bary(v[gi], island_tris[island])
                uv_cache[key] = tuple(bary @ island_uvs[island][k])
            uv.append(uv_cache[key])
        add_face(part, local, t, uv)
    # eyes: their own material, iris in the middle of the texture, looking forward (-y)
    head_template = next(p for p in old_parts if p.name == "head")
    for side, name in ((1, "eye_left"), (-1, "eye_right")):
        sel = [t for t, e in zip(tris, is_eye) if e and np.sign(v[t].mean(axis=0)[0]) == side]
        if not sel:
            continue
        part, local = part_named(name, head_template)
        part.material = eye_material
        part.tail = re.sub(r"\*MATERIAL_REF \d+", f"*MATERIAL_REF {eye_material}", part.tail)
        centre = v[np.unique(np.array(sel))].mean(axis=0)
        radius = np.linalg.norm(v[np.unique(np.array(sel))] - centre, axis=1).max()
        for t in sel:
            uv = [((v[i][0] - centre[0]) / radius * 0.5 + 0.5,
                   (v[i][2] - centre[2]) / radius * 0.5 + 0.5, 0.0) for i in t]
            add_face(part, local, t, uv)

    out_parts = [p for p, _ in new_parts.values()]
    for p in out_parts:
        log(f"  {p.name:12} {len(p.faces):6d} triangles")
    problems = asebody.check(out_parts)
    asebody.write(out_path, header, out_parts)
    if natural_out:  # same mesh standing up (MakeHuman's pose): only for pictures
        for part, local in new_parts.values():
            order = sorted(local, key=local.get)
            part.verts = [tuple(float(x) for x in natural[gi]) for gi in order]
        asebody.write(natural_out, header, out_parts)
    log(f"wrote {out_path}: {sum(len(p.faces) for p in out_parts)} triangles, "
        f"{len(problems)} warnings")
    return out_parts, problems


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--makehuman", required=True, help="MakeHuman's makehuman/data folder")
    p.add_argument("--skeleton", required=True, help="game output with GF_DUMP_SKELETON=1")
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    p.add_argument("--old", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                 "fullbody_original.ase"),
                   help="body the kit layout and parts come from (the game's original)")
    p.add_argument("--out", required=True)
    p.add_argument("--muscle", type=float, default=DEFAULT_SHAPE["muscle"])
    p.add_argument("--weight", type=float, default=DEFAULT_SHAPE["weight"])
    p.add_argument("--eye-texture", help="where to write eye.png (default: next to the game's textures)")
    p.add_argument("--standing", help="also write the body standing up, for pictures (not for the game)")
    a = p.parse_args(argv)
    spec = dict(DEFAULT_SHAPE, muscle=min(1, max(0, a.muscle)), weight=min(1, max(0, a.weight)))
    eye = a.eye_texture or os.path.join(root, "data", EYE_TEXTURE)
    build(a.makehuman, a.skeleton, a.old, a.out, spec, eye_texture_out=eye, natural_out=a.standing)


if __name__ == "__main__":
    main()
