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


class RealStadiums(unittest.TestCase):
    """Oval stadiums from a JSON spec (bowl.py), e.g. reais/mineirao.json."""

    SPEC = os.path.join(TOOL, "reais", "mineirao.json")

    def setUp(self):
        import bowl
        self.bowl = bowl
        self.spec = bowl.load_spec(self.SPEC)

    def make(self, tmp, spec=None, stadium_id="m"):
        return self.bowl.generate(tmp, stadium_id, spec or self.spec, os.path.join(ROOT, "data"))

    def test_mineirao_matches_the_real_stadium(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self.make(tmp)
            self.assertEqual(info["name"], "Mineirão")
            self.assertTrue(58000 <= info["capacity"] <= 66000, info["capacity"])  # ~62 mil
            self.assertTrue(620 <= info["perimeter"] <= 760, info["perimeter"])    # 88 x 7,5 m + pórticos
            self.assertGreater(info["outer"][0], info["outer"][1])                 # elipse
            text = read(os.path.join(info["folder"], "stadium.ase"))
        for obj in text.split("*GEOMOBJECT {")[1:]:
            nv = int(re.search(r"\*MESH_NUMVERTEX (\d+)", obj).group(1))
            nf = int(re.search(r"\*MESH_NUMFACES (\d+)", obj).group(1))
            self.assertEqual(len(re.findall(r"\*MESH_VERTEX\s", obj)), nv)
            self.assertEqual(len(re.findall(r"\*MESH_FACENORMAL", obj)), nf)

    def test_stands_face_the_pitch_and_the_sky(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self.make(tmp)
            text = read(os.path.join(info["folder"], "stadium.ase"))
        for name in ("crowd", "wall", "boxes"):
            obj = [o for o in text.split("*GEOMOBJECT {")[1:] if f'*NODE_NAME "{name}"' in o][0]
            verts = [tuple(map(float, v)) for v in
                     re.findall(r"\*MESH_VERTEX\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)", obj)]
            faces = re.findall(r"A:\s+(\d+) B:\s+(\d+) C:\s+(\d+)", obj)
            normals = re.findall(r"\*MESH_FACENORMAL \d+\s+(\S+)\s+(\S+)\s+(\S+)", obj)
            for (a, b, c), n in zip(faces, normals):
                p = [sum(verts[int(i)][k] for i in (a, b, c)) / 3 for k in range(3)]
                n = list(map(float, n))
                self.assertTrue(n[2] > 0.9 or n[0] * -p[0] + n[1] * -p[1] > 0, (name, p, n))

    def test_bad_specs_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for change in ({"plan": {"a": 60, "b": 40, "n_inner": 2}},  # cuts the pitch
                           {"plan": {"a": "76", "b": 54}},                # not a number
                           {"plan": {"a": 1e9, "b": 54}},                 # out of range
                           {"tiers": []},
                           {"tiers": [{"rows": 1000}]},
                           {"portals": {"count": 10 ** 6}}):
                spec = dict(self.spec, **change)
                with self.assertRaises(ValueError, msg=change):
                    self.make(tmp, spec, "bad")
            with open(os.path.join(tmp, "x.json"), "w") as f:
                f.write("[1, 2]")
            with self.assertRaises(ValueError):
                self.bowl.load_spec(os.path.join(tmp, "x.json"))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            g.main(["--id", "mineirao", "--spec", self.SPEC, "--out", tmp])
            self.assertEqual(read(os.path.join(tmp, "mineirao", "name.txt")).strip(), "Mineirão")


class CampNou2012(unittest.TestCase):
    SPEC = os.path.join(TOOL, "reais", "camp_nou_2012.json")

    def setUp(self):
        import bowl
        self.bowl = bowl
        self.spec = bowl.load_spec(self.SPEC)

    def test_matches_the_real_stadium(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self.bowl.generate(tmp, "cn", self.spec, os.path.join(ROOT, "data"))
            text = read(os.path.join(info["folder"], "stadium.ase"))
        self.assertTrue(95000 <= info["capacity"] <= 103000, info["capacity"])  # 99.354
        self.assertTrue(44 <= info["height"] <= 52, info["height"])              # ~48 m
        roof = [o for o in text.split("*GEOMOBJECT {")[1:] if '*NODE_NAME "roof"' in o][0]
        ys = [float(y) for y in re.findall(r"\*MESH_VERTEX\s+\d+\s+\S+\s+(\S+)", roof)]
        self.assertLess(max(ys), 0)  # only over the main stand (-y, the game camera's side)

    def test_bad_sectors_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for sectors in ([[0, 400]], [[10]], "N", [["a", "b"]]):
                spec = dict(self.spec, roof=dict(self.spec["roof"], sectors=sectors))
                with self.assertRaises(ValueError, msg=sectors):
                    self.bowl.generate(tmp, "bad", spec, os.path.join(ROOT, "data"))


class SeatsAndLettering(unittest.TestCase):
    """seats.py: seat colours and lettering spelled with seats."""

    def setUp(self):
        import bowl
        import seats
        self.bowl, self.seats = bowl, seats
        self.crowd = seats.read_png(os.path.join(ROOT, "data", g.CROWD))

    def test_png_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [[(x, y, 7, 255) for x in range(5)] for y in range(3)]
            self.seats.write_png_rgba(os.path.join(tmp, "a.png"), rows)
            self.assertEqual(self.seats.read_png(os.path.join(tmp, "a.png")), rows)
        self.assertEqual((len(self.crowd), len(self.crowd[0])), (64, 256))

    def test_seat_tiles_are_opaque_and_coloured(self):
        import random
        tile = self.seats.seat_tile(self.crowd, (0, 77, 152), 0.0, random.Random(1))
        self.assertTrue(all(px[3] == 255 for row in tile for px in row))  # no sky showing through
        blue = sum(1 for row in tile for px in row if px[2] > px[0] + 40)
        self.assertGreater(blue, 0.8 * 64 * 256)  # empty stadium: seats everywhere
        full = self.seats.seat_tile(self.crowd, (0, 77, 152), 1.0, random.Random(1))
        self.assertLess(sum(1 for row in full for px in row if px[2] > px[0] + 40), blue)

    def test_font_covers_portuguese_catalan_and_spanish(self):
        for text in ("MÉS QUE UN CLUB", "AÇÃO ÁGUA PÊNALTI ÓTIMO", "ESPAÑA 2012", "FC BARCELONA"):
            mask = self.seats.text_mask(text)
            self.assertEqual(len(mask), self.seats.GLYPH_H)
        for bad in ("<script>", "€", "Ø"):
            with self.assertRaises(ValueError):
                self.seats.text_mask(bad)
        e_acute = self.seats.glyph("É")
        self.assertTrue(any(e_acute[0]) and not any(self.seats.glyph("E")[0]))  # the accent

    def test_lettering_reads_left_to_right_from_the_pitch(self):
        # the stand facing the game camera is +y (90 degrees); looking at it from the
        # pitch, left is -x, so the text starts at the smallest x (checked in the game)
        spec = self.bowl.load_spec(os.path.join(TOOL, "reais", "camp_nou_2012.json"))
        plan = self.bowl.Plan(72, 54, 3.5, 2.4, 60, 96)
        order = self.bowl._reading_order(plan, [62, 118], 96)
        xs = [plan(i, 0, 0)[0] + plan(i + 1, 0, 0)[0] for i in order]
        self.assertEqual(xs, sorted(xs))
        self.assertEqual(spec["banners"][0]["text"], "MÉS QUE UN CLUB")

    def test_bad_seat_specs_are_refused(self):
        spec = self.bowl.load_spec(os.path.join(TOOL, "reais", "camp_nou_2012.json"))
        banner = spec["banners"][0]
        with tempfile.TemporaryDirectory() as tmp:
            for change in ({"seats": {"tiers": [["#a50044"]]}},                  # 1 list, 3 tiers
                           {"seats": {"colors": ["blue"]}},
                           {"seats": {"colors": []}},
                           {"banners": [dict(banner, text="x" * 41)]},
                           {"banners": [dict(banner, text="ÿ")]},
                           {"banners": [dict(banner, tier=4)]},
                           {"banners": [dict(banner, rows=[1, 99])]},
                           {"banners": [dict(banner, rows=[5, 2])]},
                           {"banners": [dict(banner, sectors=[300, 301])]},     # no slice there
                           {"banners": [banner] * 5}):
                with self.assertRaises(ValueError, msg=str(change)[:80]):
                    self.bowl.generate(tmp, "bad", dict(spec, **change), os.path.join(ROOT, "data"))

    def test_camp_nou_has_its_lettering(self):
        spec = self.bowl.load_spec(os.path.join(TOOL, "reais", "camp_nou_2012.json"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self.bowl.generate(tmp, "cn", spec, os.path.join(ROOT, "data"))
            files = set(os.listdir(info["folder"]))
            text = read(os.path.join(info["folder"], "stadium.ase"))
            image = self.seats.read_png(os.path.join(info["folder"], "banner_0.png"))
        self.assertTrue({"banner_0.png", "banner_1.png", "seats_0.png", "seats_1.png"} <= files)
        self.assertIn('*NODE_NAME "banner_0"', text)
        self.assertNotIn('*NODE_NAME "crowd"', text)  # every seat has the stadium's colours
        yellow = sum(1 for row in image for px in row if px[0] > 180 and px[1] > 140 and px[2] < 80)
        self.assertGreater(yellow, 0.05 * len(image) * len(image[0]))


if __name__ == "__main__":
    unittest.main()
