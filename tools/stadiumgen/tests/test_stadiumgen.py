"""Tests for the stadium generator (stdlib unittest).

Run: python3 -m unittest discover -s tools/stadiumgen/tests
"""

import os
import re
import sys
import tempfile
import unittest

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(TOOL))
sys.path.insert(0, TOOL)

import stadiumgen as g  # noqa: E402


def generate(tmp, stadium_id="t", **overrides):
    settings = dict(g.PRESETS["large"])
    settings.update(overrides)
    return g.generate(tmp, stadium_id, "Teste", color="#1e50c8",
                      data_root=os.path.join(ROOT, "data"), **settings)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def faces_toward(mesh, test):
    """Fraction of a mesh's single-sided faces for which test(point, normal) holds."""
    ok = total = 0
    for a, b, c, n in mesh.faces:
        p = [(mesh.vertices[a][i] + mesh.vertices[b][i] + mesh.vertices[c][i]) / 3 for i in range(3)]
        total += 1
        ok += bool(test(p, n))
    return ok / total if total else 1.0


class AseFileMatchesTheLoader(unittest.TestCase):
    """src/loaders/aseloader.cpp aborts on count mismatches: check them all."""

    def test_counts_and_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = generate(tmp)
            text = read(os.path.join(info["folder"], "stadium.ase"))
        objects = text.split("*GEOMOBJECT {")[1:]
        self.assertGreater(len(objects), 30)
        materials = int(re.search(r"\*MATERIAL_COUNT (\d+)", text).group(1))
        for obj in objects:
            nv = int(re.search(r"\*MESH_NUMVERTEX (\d+)", obj).group(1))
            nf = int(re.search(r"\*MESH_NUMFACES (\d+)", obj).group(1))
            nt = int(re.search(r"\*MESH_NUMTVERTEX (\d+)", obj).group(1))
            ntf = int(re.search(r"\*MESH_NUMTVFACES (\d+)", obj).group(1))
            self.assertEqual(len(re.findall(r"\*MESH_VERTEX\s", obj)), nv)
            self.assertEqual(len(re.findall(r"\*MESH_FACE\s", obj)), nf)
            self.assertEqual(len(re.findall(r"\*MESH_TVERT\s", obj)), nt)
            self.assertEqual(len(re.findall(r"\*MESH_TFACE\s", obj)), ntf)
            self.assertEqual(ntf, nf)
            normals = obj[obj.index("*MESH_NORMALS"):]
            self.assertEqual(len(re.findall(r"\*MESH_FACENORMAL", normals)), nf)
            self.assertEqual(len(re.findall(r"\*MESH_VERTEXNORMAL", normals)), 3 * nf)
            # the loader reads TM_ROW0..2 as entries 4..6 of NODE_TM
            tm = obj[obj.index("*NODE_TM {"):obj.index("*MESH {")]
            keys = re.findall(r"\*([A-Z_0-9]+)", tm)[1:]
            self.assertEqual(keys[4:7], ["TM_ROW0", "TM_ROW1", "TM_ROW2"])
            ref = int(re.search(r"\*MATERIAL_REF (\d+)", obj).group(1))
            self.assertLess(ref, materials)
            for idx in re.findall(r"A:\s+(\d+) B:\s+(\d+) C:\s+(\d+)", obj):
                self.assertTrue(all(int(i) < nv for i in idx))

    def test_textures_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = generate(tmp, "tex")
            text = read(os.path.join(info["folder"], "stadium.ase"))
            for bitmap in set(re.findall(r'\*BITMAP "([^"]+)"', text)):
                if bitmap.startswith("media/objects/stadiums/tex/"):
                    path = os.path.join(tmp, "tex", os.path.basename(bitmap))
                else:
                    path = os.path.join(ROOT, "data", bitmap)
                self.assertTrue(os.path.isfile(path), bitmap)
                if path.endswith(".png"):
                    with open(path, "rb") as f:
                        self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")


class FacesPointTheRightWay(unittest.TestCase):
    def setUp(self):
        self.meshes = {k: g.Mesh(k, k) for k in ("crowd", "concrete", "roof", "lights", "ground")}
        self.color = g.Mesh("club_color", "club_color")
        for side in "NSEW":
            inner = g.PITCH_HALF_H + 8 if side in "NS" else g.PITCH_HALF_W + 7
            g.build_stand(self.meshes, side, inner, 40.0, 12, 2, self.color)

    def test_adboards_face_the_pitch(self):
        boards = g.build_ground_and_boards(self.meshes, 90, 70)
        for b in boards:
            self.assertEqual(faces_toward(b, lambda p, n: n[0] * -p[0] + n[1] * -p[1] > 0), 1.0,
                             b.name)

    def test_seats_face_up_or_toward_the_pitch(self):
        def ok(p, n):
            return n[2] > 0.9 or (n[0] * -p[0] + n[1] * -p[1]) > 0
        self.assertEqual(faces_toward(self.meshes["crowd"], ok), 1.0)

    def test_club_coloured_walls_face_the_pitch(self):
        self.assertEqual(
            faces_toward(self.color, lambda p, n: n[0] * -p[0] + n[1] * -p[1] > 0), 1.0)

    def test_ground_faces_up(self):
        g.build_ground_and_boards(self.meshes, 90, 70)
        self.assertEqual(faces_toward(self.meshes["ground"], lambda p, n: n[2] > 0.99), 1.0)


class Stadiums(unittest.TestCase):
    def test_presets_grow(self):
        with tempfile.TemporaryDirectory() as tmp:
            sizes = [generate(tmp, p, **g.PRESETS[p])["capacity"]
                     for p in ("small", "medium", "large", "huge")]
        self.assertEqual(sizes, sorted(sizes))
        self.assertGreater(sizes[-1], 50000)

    def test_folder_is_a_catalogue_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = generate(tmp, "arena-1")
            files = set(os.listdir(info["folder"]))
            self.assertTrue({"stadium.object", "stadium.ase", "pitch.ase", "name.txt"} <= files)
            self.assertEqual(read(os.path.join(info["folder"], "name.txt")).strip(), "Teste")

    def test_unsafe_input_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("../x", "a b", "", "ç"):
                with self.assertRaises(ValueError):
                    generate(tmp, bad)
            with self.assertRaises(ValueError):
                generate(tmp, "r", rows=500)
            with self.assertRaises(ValueError):
                generate(tmp, "s", sides="NX")
            generate(tmp, "dup")
            with self.assertRaises(ValueError):
                generate(tmp, "dup")  # never overwrites without --force
            with self.assertRaises(ValueError):
                g._hex_color("blue")

    def test_names_are_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = g.generate(tmp, "n", "<Estádio>\x1b[31m do Povo" + "x" * 80, color="#000000",
                              data_root=os.path.join(ROOT, "data"), **g.PRESETS["small"])
            obj = read(os.path.join(info["folder"], "stadium.object"))
        self.assertNotIn("<Est", obj)
        self.assertLessEqual(len(info["name"]), 48)
        self.assertNotIn("\x1b", info["name"])

    def test_random_is_repeatable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = []
            for i in range(2):
                g.main(["--id", f"r{i}", "--name", "R", "--random", "--seed", "7", "--out", tmp])
                out.append(read(os.path.join(tmp, f"r{i}", "stadium.ase")))
        self.assertEqual(out[0].replace("r0/", "r1/").replace('"stadium.ase"', ""),
                         out[1].replace('"stadium.ase"', ""))


if __name__ == "__main__":
    unittest.main()
