"""Retarget a BVH motion onto the game's 13-joint player skeleton.

Method: for every frame, compute the source skeleton's joint positions, then
build each game bone's orientation from the direction of the matching source
bone plus a reference axis (the bend axis of knees and elbows, the hip and
shoulder lines for the pelvis and trunk). Matching directions instead of
copying rotations makes the result independent of the source rest pose, bone
lengths, axis convention and joint naming.

Game skeleton (data/media/objects/players/player.object): Z up, the player
faces -Y, +X is the player's left. Each joint's .anim value is its rotation
relative to its parent; with all rotations identity the arms and legs hang
straight down and the trunk is upright.
"""

import math

from bvh import Bvh

# --------------------------------------------------------------------------
# small vector / matrix / quaternion helpers (row-major 3x3 lists)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def normalize(a, fallback=(0.0, 0.0, 1.0)):
    n = length(a)
    return scale(a, 1.0 / n) if n > 1e-9 else fallback


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat_vec(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def transpose(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


def identity():
    return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def axis_rotation(axis, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    if axis == "X":
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    if axis == "Y":
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def frame_from_axes(x, z):
    """Rotation whose columns are (x, y, z), x kept as close as possible."""
    z = normalize(z)
    x = normalize(sub(x, scale(z, dot(x, z))), fallback=_any_perpendicular(z))
    y = cross(z, x)
    return [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]]


def _any_perpendicular(v):
    other = (1.0, 0.0, 0.0) if abs(v[0]) < 0.9 else (0.0, 1.0, 0.0)
    return normalize(cross(v, other))


def mat_to_quat(m):
    """(x, y, z, w) quaternion of a rotation matrix."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w, x = 0.25 * s, (m[2][1] - m[1][2]) / s
        y, z = (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        w, x = (m[2][1] - m[1][2]) / s, 0.25 * s
        y, z = (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        w, x = (m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s
        y, z = 0.25 * s, (m[1][2] + m[2][1]) / s
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        w, x = (m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s
        y, z = (m[1][2] + m[2][1]) / s, 0.25 * s
    n = math.sqrt(x * x + y * y + z * z + w * w)
    return (x / n, y / n, z / n, w / n)


def quat_to_mat(q):
    x, y, z, w = q
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]


# --------------------------------------------------------------------------
# the game skeleton

GAME_JOINTS = [
    "body", "middle", "neck", "left_shoulder", "left_elbow", "right_shoulder",
    "right_elbow", "left_thigh", "left_knee", "left_ankle", "right_thigh",
    "right_knee", "right_ankle",
]
GAME_PARENT = {
    "body": None, "middle": "body", "neck": "middle",
    "left_shoulder": "middle", "left_elbow": "left_shoulder",
    "right_shoulder": "middle", "right_elbow": "right_shoulder",
    "left_thigh": "body", "left_knee": "left_thigh", "left_ankle": "left_knee",
    "right_thigh": "body", "right_knee": "right_thigh", "right_ankle": "right_knee",
}
GAME_OFFSET = {  # from player.object
    "body": (0, 0, 0.96), "middle": (0, 0, 0.15), "neck": (0, -0.03, 0.5),
    "left_shoulder": (0.16, -0.01, 0.48), "left_elbow": (-0.01, 0.0, -0.33),
    "right_shoulder": (-0.16, -0.01, 0.48), "right_elbow": (0.01, 0.0, -0.33),
    "left_thigh": (0.087, 0, -0.01), "left_knee": (0, 0, -0.42),
    "left_ankle": (0, -0.04, -0.44), "right_thigh": (-0.087, 0, -0.01),
    "right_knee": (0, 0, -0.42), "right_ankle": (0, -0.04, -0.44),
}
GAME_LEG_LENGTH = 0.42 + 0.44
# The foot's rest direction (ankle to toe): forward and slightly down.
GAME_FOOT_DIR = (0.0, -0.18, -0.05)


def shortest_arc(a, b):
    """Rotation matrix taking unit vector a onto unit vector b."""
    a, b = normalize(a), normalize(b)
    v = cross(a, b)
    c = dot(a, b)
    if c < -0.999999:
        axis = _any_perpendicular(a)
        return quat_to_mat((axis[0], axis[1], axis[2], 0.0))
    w = 1.0 + c
    n = math.sqrt(dot(v, v) + w * w)
    return quat_to_mat((v[0] / n, v[1] / n, v[2] / n, w / n))


# Game bones are not all perfectly straight at rest (the shin leans 5 degrees,
# the trunk 3). A bone frame is built with its nominal axis along the source
# bone; this correction turns the real rest direction onto that axis so the
# drawn bone, not the nominal axis, follows the source.
_NOMINAL_DOWN = (0.0, 0.0, -1.0)
_NOMINAL_UP = (0.0, 0.0, 1.0)
REST_CORRECTION = {
    "middle": shortest_arc(GAME_OFFSET["neck"], _NOMINAL_UP),
    "left_shoulder": shortest_arc(GAME_OFFSET["left_elbow"], _NOMINAL_DOWN),
    "right_shoulder": shortest_arc(GAME_OFFSET["right_elbow"], _NOMINAL_DOWN),
    "left_knee": shortest_arc(GAME_OFFSET["left_ankle"], _NOMINAL_DOWN),
    "right_knee": shortest_arc(GAME_OFFSET["right_ankle"], _NOMINAL_DOWN),
    "left_ankle": shortest_arc(GAME_FOOT_DIR, (0.0, -1.0, 0.0)),
    "right_ankle": shortest_arc(GAME_FOOT_DIR, (0.0, -1.0, 0.0)),
}

# --------------------------------------------------------------------------
# source joint naming

# Roles the retarget needs, and the names common rigs use for them
# (CMU mocap, Mixamo, Blender/Rigify-like exports, the game's own export).
ROLE_NAMES = {
    "hips": ["Hips", "hip", "pelvis", "Pelvis", "body"],
    "spine": ["LowerBack", "Spine", "spine", "abdomen", "middle"],
    "chest": ["Spine2", "Spine1", "Chest", "chest", "UpperChest", "middle", "Spine"],
    "neck": ["Neck", "neck", "Neck1"],
    "head": ["Head", "head", "Neck1"],
    "l_upperarm": ["LeftArm", "LeftUpArm", "lShldr", "upperarm.L", "left_shoulder"],
    "l_forearm": ["LeftForeArm", "LeftLowArm", "lForeArm", "forearm.L", "left_elbow"],
    "l_hand": ["LeftHand", "lHand", "hand.L", "left_hand"],
    "r_upperarm": ["RightArm", "RightUpArm", "rShldr", "upperarm.R", "right_shoulder"],
    "r_forearm": ["RightForeArm", "RightLowArm", "rForeArm", "forearm.R", "right_elbow"],
    "r_hand": ["RightHand", "rHand", "hand.R", "right_hand"],
    "l_thigh": ["LeftUpLeg", "LeftHip", "lThigh", "thigh.L", "left_thigh"],
    "l_shin": ["LeftLeg", "LeftKnee", "lShin", "shin.L", "left_knee"],
    "l_foot": ["LeftFoot", "LeftAnkle", "lFoot", "foot.L", "left_ankle"],
    "l_toe": ["LeftToeBase", "LeftToe", "toe.L", "left_toe"],
    "r_thigh": ["RightUpLeg", "RightHip", "rThigh", "thigh.R", "right_thigh"],
    "r_shin": ["RightLeg", "RightKnee", "rShin", "shin.R", "right_knee"],
    "r_foot": ["RightFoot", "RightAnkle", "rFoot", "foot.R", "right_ankle"],
    "r_toe": ["RightToeBase", "RightToe", "toe.R", "right_toe"],
}
OPTIONAL_ROLES = {"l_toe", "r_toe", "l_hand", "r_hand", "head"}


def _strip(name):
    return name.split(":")[-1]  # 'mixamorig:LeftArm' -> 'LeftArm'


def map_roles(bvh, overrides=None):
    """Map each role to a joint index. Raises ValueError listing what is missing."""
    by_name = {_strip(j.name): i for i, j in enumerate(bvh.joints)}
    roles = {}
    for role, candidates in ROLE_NAMES.items():
        if overrides and role in overrides:
            idx = bvh.index(overrides[role])
            if idx < 0:
                raise ValueError(f"mapping: joint '{overrides[role]}' for {role} not found")
            roles[role] = idx
            continue
        for c in candidates:
            if c in by_name:
                roles[role] = by_name[c]
                break
    missing = [r for r in ROLE_NAMES if r not in roles and r not in OPTIONAL_ROLES]
    if missing:
        raise ValueError("source skeleton is missing joints for: " + ", ".join(missing))
    return roles


# --------------------------------------------------------------------------
# forward kinematics of the source skeleton

# BVH files are usually Y-up with the character facing +Z. In the game's
# frame (+X left, -Y forward, Z up) that is (x, y, z) -> (x, -z, y).
Y_UP_TO_GAME = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]


def source_positions(bvh, frame_values, up_axis="Y"):
    """Global joint positions of one frame (in source units, game axes)."""
    to_game = Y_UP_TO_GAME if up_axis == "Y" else identity()
    rots = [None] * len(bvh.joints)
    pos = [None] * len(bvh.joints)
    end = [None] * len(bvh.joints)
    k = 0
    for i, j in enumerate(bvh.joints):
        local_rot = identity()
        translation = None
        for ch in j.channels:
            v = frame_values[k]
            k += 1
            if ch.endswith("rotation"):
                local_rot = mat_mul(local_rot, axis_rotation(ch[0], v))
            elif j.parent == -1:  # only the root's translation is used
                t = list(translation or (0.0, 0.0, 0.0))
                t["XYZ".index(ch[0])] = v
                translation = tuple(t)
        if j.parent == -1:
            base = add(j.offset, translation or (0.0, 0.0, 0.0))
            pos[i] = base
            rots[i] = local_rot
        else:
            p = j.parent
            pos[i] = add(pos[p], mat_vec(rots[p], j.offset))
            rots[i] = mat_mul(rots[p], local_rot)
        if j.end_site is not None:
            end[i] = add(pos[i], mat_vec(rots[i], j.end_site))
    return [mat_vec(to_game, p) for p in pos], [
        mat_vec(to_game, e) if e is not None else None for e in end
    ]


def detect_up_axis(bvh, roles):
    """'Y' or 'Z': the axis the spine points along in the first frame."""
    raw, _ = source_positions(bvh, bvh.frames[0], up_axis="Z")  # no axis change
    spine = sub(raw[roles["neck"]], raw[roles["hips"]])
    return "Y" if abs(spine[1]) > abs(spine[2]) else "Z"


def rest_positions(bvh, up_axis="Y"):
    zero = [0.0] * bvh.channel_count()
    return source_positions(bvh, zero, up_axis)


# --------------------------------------------------------------------------
# the retarget


class Pose:
    __slots__ = ("root", "rotations")

    def __init__(self, root, rotations):
        self.root = root  # (x, y, z) offset of the body from its rest position
        self.rotations = rotations  # joint -> (x, y, z, w), local to the parent


def _limb_end(bvh, idx, pos, end):
    """Position at the far end of joint idx (its first child or End Site)."""
    j = bvh.joints[idx]
    if j.children:
        return pos[j.children[0]]
    return end[idx]


def retarget(bvh, roles, up_axis="Y", face_forward=True, keep_root_motion=True):
    """Return a list of Pose, one per source frame."""
    if up_axis == "auto":
        up_axis = detect_up_axis(bvh, roles)
    rest, rest_end = rest_positions(bvh, up_axis)
    src_leg = length(sub(rest[roles["l_shin"]], rest[roles["l_thigh"]])) + length(
        sub(rest[roles["l_foot"]], rest[roles["l_shin"]])
    )
    if src_leg < 1e-6:
        raise ValueError("source legs have no length")
    unit = GAME_LEG_LENGTH / src_leg

    first_pos, _ = source_positions(bvh, bvh.frames[0], up_axis)
    heading = identity()
    if face_forward:
        left = sub(first_pos[roles["l_thigh"]], first_pos[roles["r_thigh"]])
        left = normalize((left[0], left[1], 0.0), fallback=(1.0, 0.0, 0.0))
        # rotate about Z so the hip line points along +X (facing -Y)
        angle = math.atan2(left[1], left[0])
        c, s = math.cos(-angle), math.sin(-angle)
        heading = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    hip0 = mat_vec(heading, first_pos[roles["hips"]])

    # floor: the lowest ankle over the clip; the game's ankle sits 0.09 m up
    floor = min(
        min(pos[roles["l_foot"]][2], pos[roles["r_foot"]][2])
        for pos in (source_positions(bvh, v, up_axis)[0] for v in bvh.frames)
    )
    game_ankle_height = GAME_OFFSET["body"][2] + GAME_OFFSET["left_thigh"][2] - GAME_LEG_LENGTH

    poses = []
    prev_x = {"l_leg": None, "r_leg": None, "l_arm": None, "r_arm": None}
    prev_q = {}
    for values in bvh.frames:
        raw, raw_end = source_positions(bvh, values, up_axis)
        p = [mat_vec(heading, v) for v in raw]
        e = [mat_vec(heading, v) if v is not None else None for v in raw_end]
        P = lambda role: p[roles[role]]  # noqa: E731

        # pelvis: up along the spine, x along the hip line (player's left)
        hip_left = sub(P("l_thigh"), P("r_thigh"))
        g = {}
        g["body"] = frame_from_axes(hip_left, sub(P("chest"), P("hips")))
        body_x = (g["body"][0][0], g["body"][1][0], g["body"][2][0])

        # trunk and neck
        shoulder_left = sub(P("l_upperarm"), P("r_upperarm"))
        g["middle"] = frame_from_axes(shoulder_left, sub(P("neck"), P("spine")))
        mid_x = (g["middle"][0][0], g["middle"][1][0], g["middle"][2][0])
        head_point = P("head") if "head" in roles and roles["head"] != roles["neck"] else None
        if head_point is None or length(sub(head_point, P("neck"))) < 1e-6:
            head_point = _limb_end(bvh, roles["neck"], p, e) or add(P("neck"), (0, 0, 0.1))
        g["neck"] = frame_from_axes(mid_x, sub(head_point, P("neck")))

        # legs: bones point along -Z at rest and the knee bends about +X
        for side, pre in (("l", "left"), ("r", "right")):
            thigh, shin, foot = P(f"{side}_thigh"), P(f"{side}_shin"), P(f"{side}_foot")
            up, low = normalize(sub(shin, thigh)), normalize(sub(foot, shin))
            bend = cross(up, low)
            key = f"{side}_leg"
            if length(bend) > 0.05:
                x = normalize(bend)
            else:  # nearly straight: keep the last bend axis, else the hip line
                x = prev_x[key] or body_x
            if prev_x[key] and dot(x, prev_x[key]) < -0.5 and length(bend) < 0.3:
                x = prev_x[key]  # avoid flipping through a straight leg
            prev_x[key] = x
            g[f"{pre}_thigh"] = frame_from_axes(x, scale(up, -1))
            g[f"{pre}_knee"] = frame_from_axes(x, scale(low, -1))
            toe_idx = roles.get(f"{side}_toe")
            toe = p[toe_idx] if toe_idx is not None else _limb_end(bvh, roles[f"{side}_foot"], p, e)
            if toe is None:
                toe = add(foot, scale(mat_vec(g[f"{pre}_knee"], (0, -1, 0)), 0.15))
            fwd = normalize(sub(toe, foot), fallback=(0.0, -1.0, 0.0))
            # the foot points along -Y at rest: y axis = -forward
            y_axis = scale(fwd, -1)
            x_axis = normalize(sub(x, scale(y_axis, dot(x, y_axis))), fallback=x)
            z_axis = cross(x_axis, y_axis)
            g[f"{pre}_ankle"] = [
                [x_axis[0], y_axis[0], z_axis[0]],
                [x_axis[1], y_axis[1], z_axis[1]],
                [x_axis[2], y_axis[2], z_axis[2]],
            ]

        # arms: bones point along -Z at rest and the elbow bends about -X
        for side, pre in (("l", "left"), ("r", "right")):
            sh, el = P(f"{side}_upperarm"), P(f"{side}_forearm")
            hand_idx = roles.get(f"{side}_hand")
            hand = p[hand_idx] if hand_idx is not None else _limb_end(bvh, roles[f"{side}_forearm"], p, e)
            up, low = normalize(sub(el, sh)), normalize(sub(hand, el))
            bend = cross(up, low)
            key = f"{side}_arm"
            if length(bend) > 0.05:
                x = scale(normalize(bend), -1)
            else:
                x = prev_x[key] or mid_x
            if prev_x[key] and dot(x, prev_x[key]) < -0.5 and length(bend) < 0.3:
                x = prev_x[key]
            prev_x[key] = x
            g[f"{pre}_shoulder"] = frame_from_axes(x, scale(up, -1))
            g[f"{pre}_elbow"] = frame_from_axes(x, scale(low, -1))

        for name, correction in REST_CORRECTION.items():
            g[name] = mat_mul(g[name], correction)

        rotations = {}
        for name in GAME_JOINTS:
            parent = GAME_PARENT[name]
            local = g[name] if parent is None else mat_mul(transpose(g[parent]), g[name])
            q = mat_to_quat(local)
            if name in prev_q and sum(a * b for a, b in zip(q, prev_q[name])) < 0:
                q = tuple(-c for c in q)  # keep quaternions in one hemisphere
            prev_q[name] = q
            rotations[name] = q

        hip = P("hips")
        travel = scale(sub(hip, hip0), unit)
        # Height from the feet, not the hips: put the game's lower ankle as
        # high above the floor as the source's lower ankle (scaled), so the
        # feet touch the ground whatever the source pelvis proportions.
        flat = Pose((0.0, 0.0, 0.0), rotations)
        game_pos, _ = game_positions(flat)
        game_low = min(game_pos["left_ankle"][2], game_pos["right_ankle"][2])
        src_low = min(P("l_foot")[2], P("r_foot")[2])
        wanted_low = (src_low - floor) * unit + game_ankle_height
        root = (
            travel[0] if keep_root_motion else 0.0,
            travel[1] if keep_root_motion else 0.0,
            wanted_low - game_low,
        )
        poses.append(Pose(root, rotations))
    return poses, unit, heading


def blend(a, b, t):
    """Pose between a (t = 0) and b (t = 1)."""
    rotations = {}
    for name, qa in a.rotations.items():
        qb = b.rotations[name]
        if sum(x * y for x, y in zip(qa, qb)) < 0:
            qb = tuple(-c for c in qb)
        q = tuple(x + (y - x) * t for x, y in zip(qa, qb))
        n = math.sqrt(sum(c * c for c in q))
        rotations[name] = tuple(c / n for c in q)
    root = tuple(x + (y - x) * t for x, y in zip(a.root, b.root))
    return Pose(root, rotations)


# --------------------------------------------------------------------------
# game-side forward kinematics (to measure the result)


def game_positions(pose):
    rots, pos = {}, {}
    for name in GAME_JOINTS:
        local = quat_to_mat(pose.rotations[name])
        parent = GAME_PARENT[name]
        if parent is None:
            rots[name] = local
            pos[name] = add(GAME_OFFSET[name], pose.root)
        else:
            rots[name] = mat_mul(rots[parent], local)
            pos[name] = add(pos[parent], mat_vec(rots[parent], GAME_OFFSET[name]))
    return pos, rots
