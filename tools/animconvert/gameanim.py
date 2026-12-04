"""Read and write the game's .anim format, and export it to BVH.

.anim layout (src/utils/animation.cpp, Animation::Load):
  player,<frame>,x,y,z,<frame>,x,y,z,...         body offset per keyframe
  <joint>,<frame>,qx,qy,qz,qw,<frame>,...         local rotation per keyframe
  extension,football,...                          optional ball-touch data
  <key>\\n\\tvalue\\n</key>                        animation variables (XML)
Frames run at 100 per second (10 ms); the game interpolates between keys.
"""

import math
import re

import bvh as bvhlib
from retarget import (GAME_JOINTS, GAME_OFFSET, GAME_PARENT, Y_UP_TO_GAME,
                      mat_mul, quat_to_mat, transpose)

GAME_FPS = 100
_VAR_KEY = re.compile(r"^[a-z0-9_]{1,40}$")
_VAR_VALUE = re.compile(r"^[A-Za-z0-9_.,\- ]{0,80}$")


def write_anim(path, keys, variables):
    """keys: list of (game_frame, Pose). variables: dict of name -> value."""
    for k, v in variables.items():
        if not _VAR_KEY.match(k) or not _VAR_VALUE.match(str(v)):
            raise ValueError(f"invalid animation variable {k!r}")
    lines = []
    row = ["player"]
    for frame, pose in keys:
        row += [str(frame)] + [f"{c:.6f}" for c in pose.root]
    lines.append(",".join(row))
    for name in GAME_JOINTS:
        row = [name]
        for frame, pose in keys:
            row += [str(frame)] + [f"{c:.6f}" for c in pose.rotations[name]]
        lines.append(",".join(row))
    for k, v in variables.items():
        lines += [f"<{k}>", f"\t{v}", f"</{k}>"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def read_anim(path):
    """Returns (keys per joint, variables). keys: joint -> [(frame, values)]."""
    keys, variables = {}, {}
    with open(path, encoding="utf-8") as f:
        text = f.read()
    lines = text.splitlines()
    i = 0
    for i, line in enumerate(lines):
        if line.startswith("<") or line.startswith("extension"):
            break
        parts = line.strip().split(",")
        if len(parts) < 2:
            continue
        name, values = parts[0], [float(x) for x in parts[1:]]
        width = 4 if name == "player" else 5
        keys[name] = [
            (int(round(values[n])), tuple(values[n + 1:n + width]))
            for n in range(0, len(values) - width + 1, width)
        ]
    for m in re.finditer(r"<([a-z0-9_]+)>\s*(.*?)\s*</\1>", "\n".join(lines[i:]), re.S):
        variables[m.group(1)] = m.group(2)
    return keys, variables


def _interpolate(track, frame, is_rotation):
    if frame <= track[0][0]:
        return track[0][1]
    for (f0, v0), (f1, v1) in zip(track, track[1:]):
        if f0 <= frame <= f1:
            t = 0.0 if f1 == f0 else (frame - f0) / (f1 - f0)
            if is_rotation:
                if sum(a * b for a, b in zip(v0, v1)) < 0:
                    v1 = tuple(-c for c in v1)
                q = tuple(a + (b - a) * t for a, b in zip(v0, v1))
                n = math.sqrt(sum(c * c for c in q))
                return tuple(c / n for c in q)
            return tuple(a + (b - a) * t for a, b in zip(v0, v1))
    return track[-1][1]


def sample_anim(keys, frame):
    """The pose of an .anim at a game frame, as (root, rotations)."""
    root = _interpolate(keys["player"], frame, False)
    rotations = {j: _interpolate(keys[j], frame, True) for j in GAME_JOINTS}
    return root, rotations


# BVH export ---------------------------------------------------------------

# CMU-style names so the exported file imports into any BVH tool, and maps
# back with the converter's default naming.
BVH_NAMES = {
    "body": "Hips", "middle": "Spine", "neck": "Neck",
    "left_shoulder": "LeftArm", "left_elbow": "LeftForeArm",
    "right_shoulder": "RightArm", "right_elbow": "RightForeArm",
    "left_thigh": "LeftUpLeg", "left_knee": "LeftLeg", "left_ankle": "LeftFoot",
    "right_thigh": "RightUpLeg", "right_knee": "RightLeg", "right_ankle": "RightFoot",
}
END_SITES = {  # approximate ends of the head, forearms and feet (metres, game axes)
    "neck": (0.0, 0.0, 0.25), "left_elbow": (0.0, 0.0, -0.28),
    "right_elbow": (0.0, 0.0, -0.28), "left_ankle": (0.0, -0.18, -0.05),
    "right_ankle": (0.0, -0.18, -0.05),
}
CM = 100.0
GAME_TO_Y_UP = transpose(Y_UP_TO_GAME)


def _to_bvh_axes(v):
    return tuple(sum(GAME_TO_Y_UP[i][k] * v[k] for k in range(3)) * CM for i in range(3))


def _euler_zxy(m):
    """Degrees (z, x, y) with m = Rz * Rx * Ry."""
    x = math.asin(max(-1.0, min(1.0, m[2][1])))
    y = math.atan2(-m[2][0], m[2][2])
    z = math.atan2(-m[0][1], m[1][1])
    return math.degrees(z), math.degrees(x), math.degrees(y)


def anim_to_bvh(keys, path, step=1):
    b = bvhlib.Bvh()
    index = {}
    for name in GAME_JOINTS:
        parent = GAME_PARENT[name]
        j = bvhlib.Joint(BVH_NAMES[name], -1 if parent is None else index[parent])
        j.offset = _to_bvh_axes(GAME_OFFSET[name] if parent else (0.0, 0.0, GAME_OFFSET[name][2]))
        j.channels = (["Xposition", "Yposition", "Zposition"] if parent is None else []) + [
            "Zrotation", "Xrotation", "Yrotation"]
        if name in END_SITES:
            j.end_site = _to_bvh_axes(END_SITES[name])
        b.joints.append(j)
        index[name] = len(b.joints) - 1
        if parent is not None:
            b.joints[index[parent]].children.append(index[name])
    last = max(track[-1][0] for track in keys.values())
    b.frame_time = step / GAME_FPS
    for frame in range(0, last + 1, step):
        root, rots = sample_anim(keys, frame)
        values = list(_to_bvh_axes(root))
        for name in GAME_JOINTS:
            m = quat_to_mat(rots[name])
            m_bvh = mat_mul(mat_mul(GAME_TO_Y_UP, m), Y_UP_TO_GAME)
            values += list(_euler_zxy(m_bvh))
        b.frames.append(values)
    bvhlib.write(b, path)
    return b
