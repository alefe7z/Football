"""Read, check, change and write the player body (fullbody.ase) with its bone weights.

The game's body is one .ase file (data/media/objects/players/models/fullbody.ase)
with several parts (shirt and shorts, arms, head, socks, shoes...). Each part is
a GEOMOBJECT with world-space vertices in the skeleton's reference pose, texture
coordinates (the kit texture layout), per-corner normals and per-corner vertex
colours that carry the skinning: each colour channel, times 255, is
jointID * 10 + w, w being the weight in ninths (src/gamedefines.cpp and
HumanoidBase::PrepareFullbodyModel). Up to three joints per vertex; the first
channel must have a weight. The game looks the weights up by vertex position.

Only the Python standard library.
"""

import math
import re

JOINTS = ["body", "middle", "neck", "left_shoulder", "left_elbow", "right_shoulder",
          "right_elbow", "left_thigh", "left_knee", "left_ankle", "right_thigh",
          "right_knee", "right_ankle"]  # order of HumanoidBase::joints (GF_DUMP_SKELETON)


class Part:
    """One GEOMOBJECT. Faces index vertices (positions), tverts (uvs) and corner
    weights separately, like the file does."""

    def __init__(self, name):
        self.name = name
        self.head = ""          # text before *MESH {  (NODE_NAME, NODE_TM)
        self.tail = ""          # text after the mesh   (PROP_*, MATERIAL_REF)
        self.material = 0
        self.verts = []         # (x, y, z)
        self.faces = []         # (a, b, c) into verts
        self.uvs = []           # (u, v, w)
        self.uv_faces = []      # (a, b, c) into uvs
        self.weights = []       # per face: three corner weight dicts {joint: weight}


def decode_color(rgb):
    """One vertex colour (0..1 floats, as in the file) -> {joint: weight}."""
    out = {}
    for c in rgb:
        value = round(c * 255)
        joint, ninths = divmod(value, 10)
        if ninths:
            out[joint] = out.get(joint, 0) + ninths / 9.0
    return out  # not normalized: the game normalizes, and this keeps the file's ninths


def encode_weights(weights):
    """{joint: weight} -> colour (three floats). Keeps the three largest weights,
    in ninths; the first channel always has a weight."""
    items = sorted(((w, j) for j, w in weights.items() if w > 0), reverse=True)[:3]
    if not items:
        raise ValueError("a vertex without any bone weight")
    if all(abs(w * 9 - round(w * 9)) < 1e-6 and w <= 1 + 1e-9 for w, _ in items):
        ninths = [round(w * 9) for w, _ in items]  # already in ninths (read from a file)
    else:
        total = sum(w for w, _ in items)
        ninths = [max(0, round(w / total * 9)) for w, _ in items]
    if ninths[0] == 0:
        ninths[0] = 1
    channels = []
    for (w, joint), n in zip(items, ninths):
        if not 0 <= joint < len(JOINTS):
            raise ValueError(f"joint {joint} is not in the skeleton")
        channels.append((joint * 10 + n) if n else 0)
    channels += [0] * (3 - len(channels))
    return tuple(v / 255.0 for v in channels)


def _floats(text, key, count):
    pattern = r"\*" + key + r"\s+\d+" + r"\s+(\S+)" * count
    return [tuple(float(v) for v in m) for m in re.findall(pattern, text)]


def _ints(text, key, count, colon=False):
    if colon:
        pattern = r"\*" + key + r"\s+\d+:\s+A:\s+(\d+)\s+B:\s+(\d+)\s+C:\s+(\d+)"
    else:
        pattern = r"\*" + key + r"\s+\d+" + r"\s+(\d+)" * count
    return [tuple(int(v) for v in m) for m in re.findall(pattern, text)]


def read(path):
    """-> (header text with the materials, [Part])."""
    with open(path, encoding="latin-1") as f:
        text = f.read()
    chunks = text.split("*GEOMOBJECT {")
    header, parts = chunks[0], []
    for chunk in chunks[1:]:
        name = re.search(r'\*NODE_NAME "([^"]*)"', chunk).group(1)
        part = Part(name)
        start = chunk.index("\t*MESH {")
        end = chunk.index("*PROP_MOTIONBLUR") if "*PROP_MOTIONBLUR" in chunk else chunk.index("*MATERIAL_REF")
        part.head = "*GEOMOBJECT {" + chunk[:start]
        part.tail = chunk[end:]
        mesh = chunk[start:end]
        part.material = int(re.search(r"\*MATERIAL_REF (\d+)", chunk).group(1))
        part.verts = _floats(mesh, "MESH_VERTEX", 3)
        part.faces = _ints(mesh, "MESH_FACE", 3, colon=True)
        part.uvs = _floats(mesh, "MESH_TVERT", 3)
        part.uv_faces = _ints(mesh, "MESH_TFACE", 3)
        colors = _floats(mesh, "MESH_VERTCOL", 3)
        color_faces = _ints(mesh, "MESH_CFACE", 3)
        if not (len(part.faces) == len(part.uv_faces) == len(color_faces)):
            raise ValueError(f"{name}: faces, uv faces and colour faces differ in number")
        part.weights = [tuple(decode_color(colors[i]) for i in cf) for cf in color_faces]
        parts.append(part)
    return header, parts


def face_normal(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = math.sqrt(sum(x * x for x in n))
    return tuple(x / length for x in n) if length else (0.0, 0.0, 1.0)


def corner_normals(parts, max_angle=60.0, smooth_across_parts=True):
    """Smooth normals per face corner: the faces around a position whose normal is
    within max_angle of this face's are averaged (sharp edges stay sharp).
    Across parts, so the seams between sleeves and arms do not show."""
    limit = math.cos(math.radians(max_angle))
    around = {}
    normals = []
    for p, part in enumerate(parts):
        fn = [face_normal(*(part.verts[i] for i in f)) for f in part.faces]
        normals.append(fn)
        for f, face in enumerate(part.faces):
            a, b, c = (part.verts[i] for i in face)
            area = 0.5 * math.sqrt(sum(x * x for x in _cross(_sub(b, a), _sub(c, a))))
            for i in face:
                key = (p if not smooth_across_parts else 0, _key(part.verts[i]))
                around.setdefault(key, []).append((fn[f], area))
    out = []
    for p, part in enumerate(parts):
        per_face = []
        for f, face in enumerate(part.faces):
            mine = normals[p][f]
            corners = []
            for i in face:
                key = (p if not smooth_across_parts else 0, _key(part.verts[i]))
                acc = [0.0, 0.0, 0.0]
                for n, area in around[key]:
                    if sum(n[k] * mine[k] for k in range(3)) >= limit:
                        for k in range(3):
                            acc[k] += n[k] * area
                length = math.sqrt(sum(x * x for x in acc)) or 1.0
                corners.append(tuple(x / length for x in acc))
            per_face.append(corners)
        out.append(per_face)
    return normals, out


def _sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def _cross(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def _key(p):
    return tuple(round(c, 5) for c in p)


def check(parts):
    """Problems the game would hit (empty list: fine)."""
    problems = []
    seen = {}
    for part in parts:
        if not part.faces:
            problems.append(f"{part.name}: no faces")
        for f, face in enumerate(part.faces):
            if max(face) >= len(part.verts) or max(part.uv_faces[f]) >= len(part.uvs):
                problems.append(f"{part.name}: face {f} points past the vertex list")
                break
            for corner, i in enumerate(face):
                w = part.weights[f][corner]
                if not w:
                    problems.append(f"{part.name}: face {f} has a corner without weights")
                    break
                # the game keys weights by position (first one wins): they must agree
                key = tuple(float("%.4f" % c) for c in part.verts[i])
                enc = encode_weights(w)
                if seen.setdefault(key, enc) != enc and _dist(seen[key], enc) > 2.5 / 255:
                    problems.append(f"{part.name}: vertex {key} has two different weightings")
                    seen[key] = enc
    return problems


def _dist(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


def write(path, header, parts, max_angle=60.0):
    _, corners = corner_normals(parts, max_angle)
    out = [header.rstrip("\n")]
    for p, part in enumerate(parts):
        fn = [face_normal(*(part.verts[i] for i in f)) for f in part.faces]
        colors, color_faces = [], []
        for f, face in enumerate(part.faces):
            idx = []
            for corner in range(3):
                colors.append(encode_weights(part.weights[f][corner]))
                idx.append(len(colors) - 1)
            color_faces.append(idx)
        lines = [part.head.rstrip("\n"), "\t*MESH {", "\t\t*TIMEVALUE 0",
                 f"\t\t*MESH_NUMVERTEX {len(part.verts)}",
                 f"\t\t*MESH_NUMFACES {len(part.faces)}", "\t\t*MESH_VERTEX_LIST {"]
        lines += ["\t\t\t*MESH_VERTEX {:5d}\t{:.5f}\t{:.5f}\t{:.5f}".format(i, *v)
                  for i, v in enumerate(part.verts)]
        lines += ["\t\t}", "\t\t*MESH_FACE_LIST {"]
        lines += ["\t\t\t*MESH_FACE {:5d}:    A: {:5d} B: {:5d} C: {:5d} AB:    1 BC:    1 CA:    1"
                  "\t *MESH_SMOOTHING 1 \t*MESH_MTLID 0".format(i, *f)
                  for i, f in enumerate(part.faces)]
        lines += ["\t\t}", f"\t\t*MESH_NUMTVERTEX {len(part.uvs)}", "\t\t*MESH_TVERTLIST {"]
        lines += ["\t\t\t*MESH_TVERT {}\t{:.5f}\t{:.5f}\t{:.1f}".format(i, *uv)
                  for i, uv in enumerate(part.uvs)]
        lines += ["\t\t}", f"\t\t*MESH_NUMTVFACES {len(part.uv_faces)}", "\t\t*MESH_TFACELIST {"]
        lines += ["\t\t\t*MESH_TFACE {}\t{}\t{}\t{}".format(i, *f)
                  for i, f in enumerate(part.uv_faces)]
        lines += ["\t\t}", f"\t\t*MESH_NUMCVERTEX {len(colors)}", "\t\t*MESH_CVERTLIST {"]
        lines += ["\t\t\t*MESH_VERTCOL {}\t{:.4f}\t{:.4f}\t{:.4f}".format(i, *c)
                  for i, c in enumerate(colors)]
        lines += ["\t\t}", f"\t\t*MESH_NUMCVFACES {len(color_faces)}", "\t\t*MESH_CFACELIST {"]
        lines += ["\t\t\t*MESH_CFACE {}\t{}\t{}\t{}".format(i, *f)
                  for i, f in enumerate(color_faces)]
        lines += ["\t\t}", "\t\t*MESH_NORMALS {"]
        for f, face in enumerate(part.faces):
            lines.append("\t\t\t*MESH_FACENORMAL {}\t{:.4f}\t{:.4f}\t{:.4f}".format(f, *fn[f]))
            for corner, i in enumerate(face):
                lines.append("\t\t\t\t*MESH_VERTEXNORMAL {}\t{:.4f}\t{:.4f}\t{:.4f}".format(
                    i, *corners[p][f][corner]))
        lines += ["\t\t}", "\t}", "\t" + part.tail.strip("\n")]
        out.append("\n".join(lines))
    with open(path, "w", encoding="latin-1", newline="\n") as f:
        f.write("\n".join(out) + "\n")


# ---------------------------------------------------------------------------
# subdivision


def _lerp_weights(ws):
    out = {}
    for w in ws:
        total = sum(w.values()) or 1.0
        for j, v in w.items():
            out[j] = out.get(j, 0.0) + v / total / len(ws)
    return out


def subdivide_part(part, crease_angle=60.0):
    """One level of Loop subdivision. Part borders and sharp edges are creases:
    their vertices stay put and new vertices sit on the old edge, so a part always
    meets its neighbour (subdivided or not) without a gap."""
    # weld corners by position: the file repeats positions on uv seams
    weld, positions = {}, []
    vid = []
    for v in part.verts:
        k = _key(v)
        if k not in weld:
            weld[k] = len(positions)
            positions.append(v)
        vid.append(weld[k])
    faces = [tuple(vid[i] for i in f) for f in part.faces]
    fnorm = [face_normal(*(positions[i] for i in f)) for f in faces]

    edge_faces = {}
    for fi, f in enumerate(faces):
        for e in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            edge_faces.setdefault(tuple(sorted(e)), []).append(fi)
    limit = math.cos(math.radians(crease_angle))

    def crease(e):
        fs = edge_faces[e]
        if len(fs) != 2:
            return True
        a, b = fnorm[fs[0]], fnorm[fs[1]]
        return sum(a[k] * b[k] for k in range(3)) < limit

    # new edge points
    edge_point = {}
    for e, fs in edge_faces.items():
        a, b = positions[e[0]], positions[e[1]]
        if crease(e):
            p = tuple((a[k] + b[k]) / 2 for k in range(3))
        else:
            opp = [next(i for i in faces[fi] if i not in e) for fi in fs]
            c, d = positions[opp[0]], positions[opp[1]]
            p = tuple(3 / 8 * (a[k] + b[k]) + 1 / 8 * (c[k] + d[k]) for k in range(3))
        edge_point[e] = p

    # moved old vertices
    neighbours, creased = {}, {}
    for e in edge_faces:
        neighbours.setdefault(e[0], set()).add(e[1])
        neighbours.setdefault(e[1], set()).add(e[0])
        if crease(e):
            creased.setdefault(e[0], set()).add(e[1])
            creased.setdefault(e[1], set()).add(e[0])
    moved = []
    for i, v in enumerate(positions):
        if i in creased:  # on a border or sharp edge: do not move (no gaps, no shrinking)
            moved.append(v)
            continue
        n = len(neighbours.get(i, ()))
        if n < 3:
            moved.append(v)
            continue
        beta = 3 / 16 if n == 3 else 3 / (8 * n)
        acc = [sum(positions[j][k] for j in neighbours[i]) for k in range(3)]
        moved.append(tuple((1 - n * beta) * v[k] + beta * acc[k] for k in range(3)))

    new = Part(part.name)
    new.head, new.tail, new.material = part.head, part.tail, part.material
    vert_index = {}

    def vertex(p):
        k = _key(p)
        if k not in vert_index:
            vert_index[k] = len(new.verts)
            new.verts.append(p)
        return vert_index[k]

    for fi, f in enumerate(part.faces):
        wf = faces[fi]
        corners_p = [moved[i] for i in wf]
        mids_p = [edge_point[tuple(sorted((wf[c], wf[(c + 1) % 3])))] for c in range(3)]
        uv_c = [part.uvs[i] for i in part.uv_faces[fi]]
        uv_m = [tuple((uv_c[c][k] + uv_c[(c + 1) % 3][k]) / 2 for k in range(3)) for c in range(3)]
        w_c = list(part.weights[fi])
        w_m = [_lerp_weights([w_c[c], w_c[(c + 1) % 3]]) for c in range(3)]
        P = [vertex(p) for p in corners_p] + [vertex(p) for p in mids_p]
        U = []
        for uv in uv_c + uv_m:
            new.uvs.append(uv)
            U.append(len(new.uvs) - 1)
        W = w_c + w_m
        # corners 0,1,2; edge midpoints 3 (0-1), 4 (1-2), 5 (2-0)
        for a, b, c in ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)):
            new.faces.append((P[a], P[b], P[c]))
            new.uv_faces.append((U[a], U[b], U[c]))
            new.weights.append((W[a], W[b], W[c]))
    # shared uvs: collapse identical ones
    uv_index, uvs = {}, []
    remap = []
    for uv in new.uvs:
        k = tuple(round(x, 6) for x in uv)
        if k not in uv_index:
            uv_index[k] = len(uvs)
            uvs.append(uv)
        remap.append(uv_index[k])
    new.uvs = uvs
    new.uv_faces = [tuple(remap[i] for i in f) for f in new.uv_faces]
    return new


def subdivide(parts, levels=1, skip=()):
    for _ in range(levels):
        parts = [p if p.name in skip else subdivide_part(p) for p in parts]
    return parts
