#!/usr/bin/env python3
"""Generate a synthetic BVH clip to exercise the converter end to end.

This is NOT motion capture: the movement is keyframed by hand here. It uses a
skeleton deliberately unlike the game's, the way real downloads arrive:
CMU-style joint names, a T-pose rest (arms out sideways), extra joints
(clavicles, hands, head, two spine segments, toes), centimetres and Y up.

The movement is a goal celebration for the scorer: he arrives sprinting
(7 m/s, so the game offers it to a player who is running), brakes into two
jumps with both arms up, then pumps his fist. Output: jump_arms_up.bvh (or the
path given as the first argument).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bvh  # noqa: E402

FPS = 60
SKELETON = [  # name, parent, offset (cm, Y up, facing +Z, +X is the left)
    ("Hips", None, (0, 0, 0)),
    ("LowerBack", "Hips", (0, 10, 0)),
    ("Spine", "LowerBack", (0, 12, 0)),
    ("Spine1", "Spine", (0, 14, 0)),
    ("Neck", "Spine1", (0, 16, -1)),
    ("Head", "Neck", (0, 10, 1)),
    ("LeftShoulder", "Spine1", (5, 12, 0)),
    ("LeftArm", "LeftShoulder", (13, 0, 0)),
    ("LeftForeArm", "LeftArm", (29, 0, 0)),
    ("LeftHand", "LeftForeArm", (26, 0, 0)),
    ("RightShoulder", "Spine1", (-5, 12, 0)),
    ("RightArm", "RightShoulder", (-13, 0, 0)),
    ("RightForeArm", "RightArm", (-29, 0, 0)),
    ("RightHand", "RightForeArm", (-26, 0, 0)),
    ("LeftUpLeg", "Hips", (9, -6, 0)),
    ("LeftLeg", "LeftUpLeg", (0, -45, 0)),
    ("LeftFoot", "LeftLeg", (0, -43, 0)),
    ("LeftToeBase", "LeftFoot", (0, -6, 13)),
    ("RightUpLeg", "Hips", (-9, -6, 0)),
    ("RightLeg", "RightUpLeg", (0, -45, 0)),
    ("RightFoot", "RightLeg", (0, -43, 0)),
    ("RightToeBase", "RightFoot", (0, -6, 13)),
]
END_SITES = {"Head": (0, 12, 0), "LeftHand": (9, 0, 0), "RightHand": (-9, 0, 0),
             "LeftToeBase": (0, 0, 6), "RightToeBase": (0, 0, 6)}

# keyframes: time (s) -> {joint: (z, x, y) degrees}, plus "lift" (hip height, cm)
DOWN_L, DOWN_R = -78.0, 78.0      # arms hanging from a T-pose
UP_L, UP_R = 82.0, -82.0          # arms straight up


def pose(lift, crouch, arms_l, arms_r, elbow=0.0, head=0.0, lean=0.0, pump=False):
    thigh, knee = -crouch * 0.6, crouch
    p = {
        "lift": lift,
        "Spine": (0, lean, 0), "Head": (0, -head, 0),
        "LeftArm": (arms_l, 0, 0), "RightArm": (arms_r, 0, 0),
        "LeftForeArm": (0, 0, -elbow), "RightForeArm": (0, 0, elbow),
        "LeftUpLeg": (0, thigh, 0), "RightUpLeg": (0, thigh, 0),
        "LeftLeg": (0, knee, 0), "RightLeg": (0, knee, 0),
        "LeftFoot": (0, -crouch * 0.4, 0), "RightFoot": (0, -crouch * 0.4, 0),
    }
    if pump:  # right fist pumped up and bent, left arm down
        p["RightArm"] = (-40.0, -60.0, 0)
        p["RightForeArm"] = (0, 0, 110.0)
    return p


KEYS = [
    (0.00, pose(0, 0, DOWN_L, DOWN_R)),
    (0.30, pose(-14, 70, DOWN_L + 25, DOWN_R - 25, lean=18)),
    (0.48, pose(18, 5, UP_L, UP_R, elbow=10, head=20)),
    (0.70, pose(30, 30, UP_L, UP_R, elbow=15, head=25)),
    (0.95, pose(-10, 55, UP_L - 10, UP_R + 10, elbow=20, head=10, lean=8)),
    (1.20, pose(-14, 70, DOWN_L + 30, DOWN_R - 30, lean=18)),
    (1.40, pose(18, 5, UP_L, UP_R, elbow=10, head=20)),
    (1.62, pose(28, 30, UP_L, UP_R, elbow=15, head=25)),
    (1.88, pose(-8, 50, UP_L - 20, UP_R + 20, elbow=25, head=5, lean=8)),
    (2.20, pose(0, 10, DOWN_L, DOWN_R, pump=True, head=10)),
    (2.45, pose(0, 15, DOWN_L, DOWN_R, pump=True, head=12, lean=6)),
    (2.80, pose(0, 0, DOWN_L, DOWN_R)),
]


RUN_SPEED = 720.0   # cm/s at the start: a sprint once scaled to the game player
BRAKE_TIME = 0.45   # seconds to stop


def travel(t):
    """Forward distance (cm): constant deceleration from RUN_SPEED to rest."""
    t = min(t, BRAKE_TIME)
    return RUN_SPEED * t - RUN_SPEED * t * t / (2 * BRAKE_TIME)


def smooth(t):
    return t * t * (3 - 2 * t)


def sample(t):
    for (t0, a), (t1, b) in zip(KEYS, KEYS[1:]):
        if t0 <= t <= t1:
            u = smooth((t - t0) / (t1 - t0))
            break
    else:
        a = b = KEYS[-1][1]
        u = 0.0
    out = {}
    for k in set(a) | set(b):
        va = a.get(k, 0.0 if k == "lift" else (0, 0, 0))
        vb = b.get(k, 0.0 if k == "lift" else (0, 0, 0))
        if k == "lift":
            out[k] = va + (vb - va) * u
        else:
            out[k] = tuple(x + (y - x) * u for x, y in zip(va, vb))
    return out


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "jump_arms_up.bvh"
    clip = bvh.Bvh()
    index = {}
    for name, parent, offset in SKELETON:
        j = bvh.Joint(name, -1 if parent is None else index[parent])
        j.offset = tuple(float(c) for c in offset)
        j.channels = (["Xposition", "Yposition", "Zposition"] if parent is None else []) + [
            "Zrotation", "Xrotation", "Yrotation"]
        j.end_site = END_SITES.get(name)
        clip.joints.append(j)
        index[name] = len(clip.joints) - 1
        if parent is not None:
            clip.joints[index[parent]].children.append(index[name])
    clip.frame_time = 1.0 / FPS
    duration = KEYS[-1][0]
    standing_hip = 45 + 43 + 6 + 6  # legs, foot height
    for n in range(int(duration * FPS) + 1):
        p = sample(n / FPS)
        values = []
        for name, parent, _ in SKELETON:
            if parent is None:
                values += [0.0, standing_hip + p["lift"], travel(n / FPS)]
            values += list(p.get(name, (0.0, 0.0, 0.0)))
        clip.frames.append(values)
    bvh.write(clip, target)
    print(f"wrote {target}: {len(clip.frames)} frames, {duration:.2f} s")


if __name__ == "__main__":
    main()
