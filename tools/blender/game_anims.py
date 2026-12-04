#!/usr/bin/env python3
"""Game animations (.anim, 13 joints) -> joint positions per frame (JSON).

  game_anims.py <manifest animations.json> <data/media/animations> <out folder>

For every animation in the manifest: the 3D position of each game joint plus
the ends of the head, hands and feet, 30 times a second, in metres, Z up,
facing -Y (the game's axes, which are also Blender's). Locomotion cycles are
one step in the game (it plays the same step mirrored for the other leg):
"mirror_cycle" appends the mirrored step so the cycle loops. retarget_anims.py
(in Blender) turns these into actions on the Mixamo skeleton.
"""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "animconvert"))
import gameanim as ga  # noqa: E402
from retarget import GAME_JOINTS, game_positions, mat_vec  # noqa: E402

FPS = 30.0
ENDS = {"head": ("neck", (0.0, 0.0, 0.25)), "left_hand": ("left_elbow", (0.0, 0.0, -0.28)),
        "right_hand": ("right_elbow", (0.0, 0.0, -0.28)),
        "left_toe": ("left_ankle", (0.0, -0.18, -0.05)),
        "right_toe": ("right_ankle", (0.0, -0.18, -0.05))}
MIRROR = {}
for _n in GAME_JOINTS + list(ENDS):
    MIRROR[_n] = (_n.replace("left", "@").replace("right", "left").replace("@", "right"))


class _Pose:
    def __init__(self, root, rotations):
        self.root, self.rotations = root, rotations


def positions(keys, frame):
    root, rots = ga.sample_anim(keys, frame)
    pos, world = game_positions(_Pose(root, rots))
    out = {n: list(pos[n]) for n in GAME_JOINTS}
    for name, (joint, offset) in ENDS.items():
        d = mat_vec(world[joint], offset)
        out[name] = [pos[joint][i] + d[i] for i in range(3)]
    out["root"] = list(root)
    return out


def mirrored(frame_pos, shift):
    out = {}
    for name, p in frame_pos.items():
        q = frame_pos[MIRROR.get(name, name)]
        out[name] = [-q[0], q[1] + shift[1], q[2]]
    return out


def convert(path, mirror_cycle=False):
    keys, variables = ga.read_anim(path)
    last = max(t[-1][0] for t in keys.values())  # game frames, 100 per second
    count = max(2, int(round(last / ga.GAME_FPS * FPS)) + 1)
    frames = [positions(keys, min(last, i * ga.GAME_FPS / FPS)) for i in range(count)]
    if mirror_cycle:
        start, end = frames[0]["root"], frames[-1]["root"]
        shift = [end[k] - start[k] for k in range(3)]
        frames = frames[:-1] + [mirrored(f, shift) for f in frames]
    duration = (len(frames) - 1) / FPS
    travel = math.hypot(frames[-1]["root"][0] - frames[0]["root"][0],
                        frames[-1]["root"][1] - frames[0]["root"][1])
    return {"fps": FPS, "frames": frames, "duration": duration,
            "speed": travel / duration if duration > 0 else 0.0, "variables": variables}


def main(argv):
    manifest, anim_root, out = argv
    with open(manifest, encoding="utf-8") as f:
        spec = json.load(f)
    os.makedirs(out, exist_ok=True)
    for name, item in spec.items():
        if name.startswith("_"):
            continue
        data = convert(os.path.join(anim_root, item["source"]), item.get("mirror_cycle", False))
        data["loop"] = bool(item.get("loop", False))
        with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        print(f"{name:14} {len(data['frames']):4d} frames {data['duration']:.2f} s "
              f"{data['speed']:.2f} m/s")


if __name__ == "__main__":
    main(sys.argv[1:])
