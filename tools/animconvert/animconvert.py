#!/usr/bin/env python3
"""Convert motion capture (BVH) into the game's .anim format, and back.

Examples:
  # a goal celebration from a mocap clip, frames 120 to 480 of the source
  animconvert.py bvh2anim jump.bvh happy_normal_jump.anim \\
      --type special --var specialvar1=1 --var specialvar2=1 --start 120 --end 480

  # export a game animation to BVH (to view or edit it in Blender)
  animconvert.py anim2bvh data/media/animations/celebration/happy_normal/000.anim out.bvh

  # check what the converter finds in a file before converting it
  animconvert.py info clip.bvh

FBX / glTF (Mixamo and others): convert them to BVH first with
blender_to_bvh.py (see README.md). Only the Python standard library is used.
"""

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bvh as bvhlib  # noqa: E402
import gameanim  # noqa: E402
import retarget  # noqa: E402


def measure_error(clip, roles, poses, heading, up="Y", samples=60):
    """Per sampled frame: largest angle between a source and a game bone."""
    stride = max(1, len(poses) // samples)
    errors = []
    for values, pose in zip(clip.frames[::stride], poses[::stride]):
        src, _ = retarget.source_positions(clip, values, up)
        src = [retarget.mat_vec(heading, v) for v in src]
        errors.append(_bone_error_degrees(src, roles, pose))
    return errors


def _bone_error_degrees(src_pos, roles, pose):
    """Largest angle between a source bone and the game bone it drove."""
    pos, _ = retarget.game_positions(pose)
    pairs = [
        ("l_thigh", "l_shin", "left_thigh", "left_knee"),
        ("l_shin", "l_foot", "left_knee", "left_ankle"),
        ("r_thigh", "r_shin", "right_thigh", "right_knee"),
        ("r_shin", "r_foot", "right_knee", "right_ankle"),
        ("l_upperarm", "l_forearm", "left_shoulder", "left_elbow"),
        ("r_upperarm", "r_forearm", "right_shoulder", "right_elbow"),
        ("spine", "neck", "middle", "neck"),
    ]
    worst = 0.0
    for a, b, ga, gb in pairs:
        s = retarget.normalize(retarget.sub(src_pos[roles[b]], src_pos[roles[a]]))
        g = retarget.normalize(retarget.sub(pos[gb], pos[ga]))
        worst = max(worst, math.degrees(math.acos(max(-1.0, min(1.0, retarget.dot(s, g))))))
    return worst


def cmd_bvh2anim(args):
    if os.path.exists(args.output) and not args.force:
        sys.exit(f"{args.output} exists (use --force to overwrite)")
    clip = bvhlib.load(args.input)
    overrides = dict(m.split("=", 1) for m in args.map) if args.map else None
    roles = retarget.map_roles(clip, overrides)
    start = max(0, args.start)
    end = min(len(clip.frames), args.end if args.end is not None else len(clip.frames))
    if end - start < 2:
        sys.exit("the selected frame range is empty")
    clip.frames = clip.frames[start:end]
    poses, unit, heading = retarget.retarget(clip, roles, up_axis=args.up,
                                             face_forward=not args.keep_heading,
                                             keep_root_motion=not args.no_root_motion)

    # resample to game frames (100 per second), one key every --step frames
    keys = []
    duration = (len(poses) - 1) * clip.frame_time
    last_frame = max(1, int(round(duration * gameanim.GAME_FPS)))
    frames = list(range(0, last_frame, max(1, args.step))) + [last_frame]
    for frame in frames:
        # blend the two source frames around this game frame, so speeds and
        # timing survive a change of frame rate (60 fps -> 100 fps)
        position = min(len(poses) - 1.0, frame / gameanim.GAME_FPS / clip.frame_time)
        index = min(len(poses) - 2, int(position))
        keys.append((frame, retarget.blend(poses[index], poses[index + 1], position - index)))

    variables = {"type": args.type}
    for v in args.var or []:
        k, _, val = v.partition("=")
        variables[k] = val
    gameanim.write_anim(args.output, keys, variables)

    up = retarget.detect_up_axis(clip, roles) if args.up == "auto" else args.up
    worst = max(measure_error(clip, roles, poses, heading, up)) if poses else 0.0
    print(f"wrote {args.output}: {len(keys)} keys, {keys[-1][0] * 10} ms, scale {unit:.4f}")
    print(f"largest bone direction difference vs. source: {worst:.1f} degrees")


def cmd_anim2bvh(args):
    if os.path.exists(args.output) and not args.force:
        sys.exit(f"{args.output} exists (use --force to overwrite)")
    keys, _ = gameanim.read_anim(args.input)
    b = gameanim.anim_to_bvh(keys, args.output, step=args.step)
    print(f"wrote {args.output}: {len(b.frames)} frames at {1 / b.frame_time:.0f} fps")


def cmd_info(args):
    clip = bvhlib.load(args.input)
    print(f"{len(clip.joints)} joints, {len(clip.frames)} frames, "
          f"{1 / clip.frame_time:.1f} fps, {len(clip.frames) * clip.frame_time:.2f} s")
    try:
        roles = retarget.map_roles(clip)
        for role, idx in sorted(roles.items()):
            print(f"  {role:11s} <- {clip.joints[idx].name}")
    except ValueError as e:
        print(f"  {e}")
        print("  joints:", ", ".join(j.name for j in clip.joints))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("bvh2anim", help="convert a BVH clip to a game .anim")
    a.add_argument("input")
    a.add_argument("output")
    a.add_argument("--type", default="special",
                   help="animation type, e.g. special (celebrations), deflect, movement")
    a.add_argument("--var", action="append", help="animation variable, e.g. specialvar1=1")
    a.add_argument("--start", type=int, default=0, help="first source frame")
    a.add_argument("--end", type=int, default=None, help="source frame to stop before")
    a.add_argument("--step", type=int, default=4, help="game frames between keys (10 ms each)")
    a.add_argument("--up", choices=["auto", "Y", "Z"], default="auto",
                   help="up axis of the source (auto: detected from the spine)")
    a.add_argument("--no-root-motion", action="store_true",
                   help="keep the player in place (height changes are kept)")
    a.add_argument("--keep-heading", action="store_true",
                   help="keep the source's facing (default: turn it to face forward)")
    a.add_argument("--map", action="append", help="joint for a role, e.g. hips=pelvis_jnt")
    a.add_argument("--force", action="store_true")
    a.set_defaults(func=cmd_bvh2anim)

    b = sub.add_parser("anim2bvh", help="export a game .anim to BVH")
    b.add_argument("input")
    b.add_argument("output")
    b.add_argument("--step", type=int, default=1)
    b.add_argument("--force", action="store_true")
    b.set_defaults(func=cmd_anim2bvh)

    c = sub.add_parser("info", help="show joints and the role mapping of a BVH file")
    c.add_argument("input")
    c.set_defaults(func=cmd_info)

    args = p.parse_args(argv)
    try:
        args.func(args)
    except (bvhlib.BvhError, ValueError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
