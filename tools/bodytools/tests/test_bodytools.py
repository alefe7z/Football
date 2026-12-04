"""Tests for the player body tools (stdlib unittest; the MakeHuman parts need numpy).

Run: python3 -B -m unittest discover -s tools/bodytools/tests
"""

import math
import os
import sys
import tempfile
import unittest

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(TOOL))
BODY = os.path.join(ROOT, "data/media/objects/players/models/fullbody.ase")
sys.path.insert(0, TOOL)

import asebody  # noqa: E402

try:
    import numpy  # noqa: F401
    import makehuman_body as mb
except ImportError:  # the shipped-body checks below still run
    mb = None


class Weights(unittest.TestCase):
    def test_round_trip_keeps_the_file_ninths(self):
        for w in ({3: 1.0}, {11: 5 / 9, 12: 1.0}, {0: 4 / 9, 1: 3 / 9, 7: 2 / 9}):
            self.assertEqual(asebody.decode_color(asebody.encode_weights(w)), w)

    def test_computed_weights_are_quantized(self):
        rgb = asebody.encode_weights({2: 0.7, 1: 0.2, 0: 0.06, 5: 0.04})  # four: keeps three
        decoded = asebody.decode_color(rgb)
        self.assertEqual(set(decoded), {2, 1, 0})
        self.assertGreater(decoded[2], decoded[1])
        for c in rgb:  # what the game reads: round(c * 255) = joint * 10 + ninths
            self.assertLessEqual(round(c * 255), 255)

    def test_bad_weights_are_refused(self):
        with self.assertRaises(ValueError):
            asebody.encode_weights({})
        with self.assertRaises(ValueError):
            asebody.encode_weights({13: 1.0})  # there are 13 joints, 0..12


class ShippedBody(unittest.TestCase):
    """The body the game loads (data/media/objects/players/models/fullbody.ase)."""

    @classmethod
    def setUpClass(cls):
        cls.header, cls.parts = asebody.read(BODY)

    def test_the_game_can_skin_every_vertex(self):
        self.assertEqual(asebody.check(self.parts), [])
        for p in self.parts:
            for fw in p.weights:
                for w in fw:
                    self.assertTrue(w)
                    self.assertTrue(all(0 <= j < len(asebody.JOINTS) for j in w))

    def test_parts_and_detail(self):
        names = {p.name for p in self.parts}
        for needed in ("body", "head", "arm_left", "arm_right", "knee_left", "knee_right",
                       "sock_left", "sock_right", "shoe_left", "shoe_right", "eye_left", "eye_right"):
            self.assertIn(needed, names)
        self.assertGreater(sum(len(p.faces) for p in self.parts), 20000)

    def test_textures_exist(self):
        import re
        used = {p.material for p in self.parts}
        for block in self.header.split("*MATERIAL ")[1:]:
            m = re.match(r"(\d+) \{", block)
            if not m or int(m.group(1)) not in used:
                continue  # unused reference images of the original file
            for bitmap in re.findall(r'\*BITMAP "([^"]+)"', block):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "data", bitmap)), bitmap)
        self.assertIn("kit_template.png", self.header)  # replaced by each team's kit
        self.assertIn("skin.jpg", self.header)           # replaced by each player's skin

    def test_faces_point_outwards(self):
        # signed volume about the part's centre: positive when the faces are
        # counter-clockwise seen from outside (the game culls the back faces)
        for part in self.parts:
            pts = [part.verts[i] for f in part.faces for i in f]
            c = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            vol = 0.0
            for f in part.faces:
                a, b, d = ([part.verts[i][k] - c[k] for k in range(3)] for i in f)
                vol += (a[0] * (b[1] * d[2] - b[2] * d[1]) - a[1] * (b[0] * d[2] - b[2] * d[0]) +
                        a[2] * (b[0] * d[1] - b[1] * d[0])) / 6
            self.assertGreater(vol, 0, part.name)

    def test_write_read_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "b.ase")
            asebody.write(path, self.header, self.parts[:3])
            _, back = asebody.read(path)
        for a, b in zip(self.parts[:3], back):
            self.assertEqual(len(a.faces), len(b.faces))
            self.assertEqual(a.weights, b.weights)


class Subdivision(unittest.TestCase):
    def test_four_faces_each_and_borders_stay(self):
        part = asebody.Part("t")
        part.verts = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0.2)]
        part.faces = [(0, 1, 2), (1, 3, 2)]
        part.uvs = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]
        part.uv_faces = [(0, 1, 2), (1, 3, 2)]
        part.weights = [({0: 1.0},) * 3, ({0: 1.0}, {1: 1.0}, {0: 1.0})]
        new = asebody.subdivide_part(part)
        self.assertEqual(len(new.faces), 8)
        for corner in part.verts:  # border vertices do not move: no gaps with neighbours
            self.assertIn(corner, new.verts)
        self.assertTrue(any(set(w) == {0, 1} for fw in new.weights for w in fw))


@unittest.skipIf(mb is None, "numpy is not installed")
class MakeHumanMapping(unittest.TestCase):
    def test_bones_go_to_the_right_joints(self):
        J = asebody.JOINTS
        self.assertEqual(J[mb.game_joint("upperarm02.L")], "left_shoulder")
        self.assertEqual(J[mb.game_joint("finger3-2.R")], "right_elbow")
        self.assertEqual(J[mb.game_joint("lowerleg01.L")], "left_knee")
        self.assertEqual(J[mb.game_joint("toe1-1.R")], "right_ankle")
        self.assertEqual(J[mb.game_joint("spine05")], "body")
        self.assertEqual(J[mb.game_joint("spine01")], "middle")
        self.assertEqual(J[mb.game_joint("jaw")], "neck")
        self.assertEqual(J[mb.game_joint("orbicularis03.L")], "neck")

    def test_macro_blend(self):
        for value in (0, 0.2, 0.5, 0.8, 1):
            w = mb._blend(value)
            self.assertAlmostEqual(sum(w.values()), 1.0)
            self.assertTrue(all(x >= 0 for x in w.values()))

    def test_segments(self):
        import numpy as np
        R = mb.rotation_between(np.array([0, 0, 1.0]), np.array([1.0, 0, 0]))
        self.assertTrue(np.allclose(R @ [0, 0, 1], [1, 0, 0]))
        self.assertAlmostEqual(np.linalg.det(R), 1.0)
        seg = mb.Segment(np.zeros(3), np.array([0, 0, 1.0]), np.array([1.0, 1, 1]),
                         np.array([1.0, 1, 3]), True)
        self.assertTrue(np.allclose(seg.apply(np.array([0, 0, 1.0])), [1, 1, 3]))  # stretched

    def test_mh_to_game_axes(self):
        import numpy as np
        # MakeHuman: Y up, facing +Z, decimetres -> game: Z up, facing -Y, metres
        self.assertTrue(np.allclose(mb.to_game([1, 17, 2]), [0.1, -0.2, 1.7]))

    @unittest.skipUnless(os.environ.get("MAKEHUMAN_DATA"), "set MAKEHUMAN_DATA to build a body")
    def test_build(self):
        skeleton = os.environ.get("GAME_SKELETON", os.path.join(TOOL, "skeleton.txt"))
        with tempfile.TemporaryDirectory() as tmp:
            parts, problems = mb.build(os.environ["MAKEHUMAN_DATA"], skeleton,
                                       os.path.join(TOOL, "fullbody_original.ase"),
                                       os.path.join(tmp, "b.ase"), log=lambda *a: None,
                                       eye_texture_out=os.path.join(tmp, "eye.png"))
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
