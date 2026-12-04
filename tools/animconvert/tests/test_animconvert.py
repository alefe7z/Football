"""Tests for the BVH -> .anim converter (stdlib unittest).

Run: python3 -m unittest discover -s tools/animconvert/tests
"""

import math
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOOL))
ANIMS = os.path.join(ROOT, "data", "media", "animations")
sys.path.insert(0, TOOL)

import bvh  # noqa: E402
import gameanim  # noqa: E402
import retarget  # noqa: E402

MINIMAL = """HIERARCHY
ROOT Hips
{
  OFFSET 0 0 0
  CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
  JOINT Spine
  {
    OFFSET 0 10 0
    CHANNELS 3 Zrotation Xrotation Yrotation
    End Site
    {
      OFFSET 0 10 0
    }
  }
}
MOTION
Frames: 2
Frame Time: 0.033333
0 90 0 0 0 0 0 0 0
0 90 0 10 0 0 0 0 0
"""


def _roundtrip(anim_path, tmp, **kwargs):
    keys, _ = gameanim.read_anim(anim_path)
    out = os.path.join(tmp, "x.bvh")
    gameanim.anim_to_bvh(keys, out)
    clip = bvh.load(out)
    poses, _, _ = retarget.retarget(clip, retarget.map_roles(clip), face_forward=False, **kwargs)
    worst = 0.0
    for frame in range(0, len(poses), 2):
        root, rots = gameanim.sample_anim(keys, frame)
        a, _ = retarget.game_positions(retarget.Pose(root, rots))
        b, _ = retarget.game_positions(poses[frame])
        for j in retarget.GAME_JOINTS:
            d = retarget.sub(retarget.sub(a[j], a["body"]), retarget.sub(b[j], b["body"]))
            worst = max(worst, retarget.length(d))
    return worst, clip


class ParserAcceptsValidFiles(unittest.TestCase):
    def test_minimal_file(self):
        clip = bvh.parse(MINIMAL)
        self.assertEqual([j.name for j in clip.joints], ["Hips", "Spine"])
        self.assertEqual(len(clip.frames), 2)
        self.assertEqual(clip.joints[1].end_site, (0.0, 10.0, 0.0))

    def test_write_then_read_is_identical(self):
        clip = bvh.parse(MINIMAL)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.bvh")
            bvh.write(clip, path)
            again = bvh.load(path)
        self.assertEqual(again.frames, clip.frames)
        self.assertEqual([j.offset for j in again.joints], [j.offset for j in clip.joints])


class ParserRejectsHostileFiles(unittest.TestCase):
    """Downloaded files are untrusted: anything malformed must raise BvhError."""

    def assertRejected(self, text):
        with self.assertRaises(bvh.BvhError):
            bvh.parse(text)

    def test_non_finite_numbers(self):
        for bad in ("nan", "inf", "-inf", "1e999", "0x10", "1_0", "1e7"):
            self.assertRejected(MINIMAL.replace("0 90 0 0 0 0 0 0 0", f"{bad} 90 0 0 0 0 0 0 0"))

    def test_wrong_value_count(self):
        self.assertRejected(MINIMAL.replace("0 90 0 0 0 0 0 0 0", "0 90 0 0 0 0 0 0"))

    def test_fewer_frames_than_declared(self):
        self.assertRejected(MINIMAL.replace("Frames: 2", "Frames: 3"))

    def test_absurd_frame_count_and_time(self):
        self.assertRejected(MINIMAL.replace("Frames: 2", "Frames: 9999999"))
        self.assertRejected(MINIMAL.replace("Frame Time: 0.033333", "Frame Time: 0"))
        self.assertRejected(MINIMAL.replace("Frame Time: 0.033333", "Frame Time: 1e-9"))

    def test_bad_channels(self):
        self.assertRejected(MINIMAL.replace("CHANNELS 3 Zrotation", "CHANNELS 3 Wrotation"))
        self.assertRejected(MINIMAL.replace("CHANNELS 3 Zrotation Xrotation Yrotation",
                                            "CHANNELS 3 Zrotation Zrotation Yrotation"))
        self.assertRejected(MINIMAL.replace("CHANNELS 3", "CHANNELS 9"))

    def test_bad_names(self):
        self.assertRejected(MINIMAL.replace("JOINT Spine", "JOINT ../../etc"))
        self.assertRejected(MINIMAL.replace("JOINT Spine", "JOINT Hips"))  # duplicate
        self.assertRejected(MINIMAL.replace("JOINT Spine", "JOINT " + "a" * 65))

    def test_structure_errors(self):
        self.assertRejected(MINIMAL.replace("MOTION", "MOTIONX"))
        self.assertRejected(MINIMAL.replace("HIERARCHY", "HIERARCHI"))
        self.assertRejected(MINIMAL.replace("  }\n}\nMOTION", "  }\nMOTION"))  # unclosed
        self.assertRejected(MINIMAL.replace("}\nMOTION", "}\n}\nMOTION"))  # extra brace
        self.assertRejected(MINIMAL.replace("}\nMOTION", "}\nROOT B\n{\nOFFSET 0 0 0\n"
                                            "CHANNELS 0\n}\nMOTION"))  # a second ROOT

    def test_deep_nesting_is_rejected_without_recursion(self):
        depth = 500
        head = "HIERARCHY\nROOT R\n{\nOFFSET 0 0 0\nCHANNELS 3 Xrotation Yrotation Zrotation\n"
        body = "".join(f"JOINT J{i}\n{{\nOFFSET 0 1 0\nCHANNELS 0\n" for i in range(depth))
        text = head + body + "}\n" * (depth + 1) + "MOTION\nFrames: 1\nFrame Time: 0.01\n0 0 0\n"
        self.assertRejected(text)

    def test_too_many_values(self):
        text = MINIMAL.replace("Frames: 2", f"Frames: {bvh.MAX_FRAMES}")
        self.assertRejected(text)  # declared frames missing
        big = "0 " * 9 + "\n"
        old = bvh.MAX_VALUES
        try:
            bvh.MAX_VALUES = 50
            self.assertRejected(MINIMAL.replace("Frames: 2", "Frames: 6") + big * 4)
        finally:
            bvh.MAX_VALUES = old

    def test_file_size_and_encoding_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.bvh")
            with open(path, "wb") as f:
                f.write(b"\xff\xfe\x00 not utf-8")
            with self.assertRaises(bvh.BvhError):
                bvh.load(path)
            old = bvh.MAX_FILE_BYTES
            try:
                bvh.MAX_FILE_BYTES = 100
                with open(path, "w") as f:
                    f.write(MINIMAL)
                with self.assertRaises(bvh.BvhError):
                    bvh.load(path)
            finally:
                bvh.MAX_FILE_BYTES = old

    def test_random_mutations_never_escape_as_other_errors(self):
        rng = random.Random(1234)
        alphabet = "0123456789.-+eE {}\nABCXYZ:_"
        for _ in range(3000):
            chars = list(MINIMAL)
            for _ in range(rng.randint(1, 6)):
                op = rng.random()
                i = rng.randrange(len(chars))
                if op < 0.4:
                    chars[i] = rng.choice(alphabet)
                elif op < 0.7:
                    del chars[i]
                else:
                    chars.insert(i, rng.choice(alphabet))
            try:
                bvh.parse("".join(chars))
            except bvh.BvhError:
                pass  # any other exception type fails the test


class RetargetMatchesTheGame(unittest.TestCase):
    def test_game_animations_survive_a_bvh_roundtrip(self):
        samples = [
            "celebration/happy_extreme/000_decel_decel.anim",
            "deflect/idle/090_ground_deflect_far.anim",
            "movement/sprint/" + sorted(os.listdir(os.path.join(ANIMS, "movement/sprint")))[0],
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for rel in samples:
                worst, _ = _roundtrip(os.path.join(ANIMS, rel), tmp)
                self.assertLess(worst, 0.005, rel)  # under half a centimetre

    def test_mixamo_names_and_z_up_files_map(self):
        clip = bvh.parse(MINIMAL)
        keys, _ = gameanim.read_anim(os.path.join(ANIMS, "celebration/happy_normal/000.anim"))
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "m.bvh")
            exported = gameanim.anim_to_bvh(keys, out)
        for j in exported.joints:
            j.name = "mixamorig:" + j.name
        roles = retarget.map_roles(exported)
        self.assertEqual(exported.joints[roles["l_forearm"]].name, "mixamorig:LeftForeArm")
        with self.assertRaises(ValueError):
            retarget.map_roles(clip)  # two joints are not a body: say what is missing

    def test_output_is_a_valid_game_animation(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(ANIMS, "celebration/happy_normal/000.anim")
            keys, _ = gameanim.read_anim(src)
            gameanim.anim_to_bvh(keys, os.path.join(tmp, "c.bvh"))
            clip = bvh.load(os.path.join(tmp, "c.bvh"))
            poses, _, _ = retarget.retarget(clip, retarget.map_roles(clip))
            out = os.path.join(tmp, "c.anim")
            gameanim.write_anim(out, [(i * 4, p) for i, p in enumerate(poses[::4])],
                                {"type": "special", "specialvar1": "1", "specialvar2": "1"})
            again, variables = gameanim.read_anim(out)
        self.assertEqual(set(again), set(retarget.GAME_JOINTS) | {"player"})
        self.assertEqual(variables["type"], "special")
        for track in again.values():
            for _, values in track:
                self.assertTrue(all(math.isfinite(v) for v in values))
        with self.assertRaises(ValueError):
            gameanim.write_anim(out, [], {"type": "<script>"})


if __name__ == "__main__":
    unittest.main()
