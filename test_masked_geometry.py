"""Tests for native linked transforms. All inputs are synthetic and disposable."""
import hashlib
import json
import math
import os
import shutil
import tempfile
import unittest
import zipfile

from PIL import Image

from engine import Session, pixels
import masked_geometry as mg
from masks import mask_native_region
from stdio import Rejected

CLI = os.environ.get("PHOTOCRAFT_CLI") or shutil.which("photocraft-cli")
MOVE = dict(matrix=[1, 0, 0, 1, 5, 4], maskPolicy="moveLinked", interpolation="nearest")
SIZE = (64, 48)


class GuardTests(unittest.TestCase):
    def test_strict_opt_in_and_matrix(self):
        for change in [
            {"matrix": [1, 0, 0, 1, 0, 0]}, {"matrix": [1, 0, .5, 1, 0, 0]},
            {"matrix": [1, 0, 1, 1, 0, 0]}, {"matrix": [0, 1, 0, 0, 5, 1]},
            {"matrix": [5, 0, 0, 1, 0, 0]}, {"matrix": [1, 0, 0, 1, True, 1]},
            {"matrix": [1, 0, 0, 1, 16385, 2]}, {"matrix": [1, 0, 0, 1, 3]},
            {"target": "mask"}, {"layer": 4}, {"quad": []}, {"maskPolicy": "unlink"},
            {"interpolation": "bilinear"}, {"expected_sha256": "fake"}
        ]:
            with self.subTest(change=change), self.assertRaises(Rejected):
                mg._matrix(MOVE | change)
        with self.assertRaises(Rejected):
            mg._matrix({k: v for k, v in MOVE.items() if k != "maskPolicy"})

    def test_sparse_envelopes_cannot_evade_budget(self):
        for tiles in [[], [(0, 0), (1000000, 0)], [(-1, 0), (63, 1)], [(0, 0), (28, 28)]]:
            with self.assertRaises(Rejected):
                mg._tile_envelope(dict(tiles=[dict(tx=x, ty=y) for x, y in tiles]))


@unittest.skipUnless(CLI, "Set PHOTOCRAFT_CLI for native linked-mask tests")
class NativeLinked(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.e = Session(CLI, tmp.name, "serve")
        self.addCleanup(self.e.close)
        self.src = self.e.src / "grid.png"
        im = Image.new("RGB", SIZE)
        for y in range(SIZE[1]):
            for x in range(SIZE[0]):
                im.putpixel((x, y), (3+x*3, 5+y*5, 15+x+y))
        im.save(self.src)
        self.original = self.src.read_bytes()
        self.e.call("doc.open", path=self.src.name)
        self.exec = self.e.execute

    def tearDown(self):
        self.assertEqual(self.src.read_bytes(), self.original)

    def pixel(self, hide=False):
        self.exec("select.rect", x=22, y=18, width=13, height=9, antiAlias=False)
        self.exec("layer.layerMask." + ("hideSelection" if hide else "revealSelection"))

    def vector(self, curve=False):
        first = {"anchor": [24, 17], "out": [27, 21]} if curve else [24, 17]
        self.exec("layer.vectorMask.add", path={"subpaths": [
            {"knots": [first, [36, 17], [36, 25], [24, 25]]}]})

    def observe(self):
        rev = self.e.call("doc.inspect")["revision"]
        self.path = self.e.dst / f"linked-v{rev}.pcraft"
        self.assertFalse(self.e.call("doc.save", path=self.path.name)["warnings"])
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.state = self.e.call("doc.inspect")
        self.layer, = self.state["layers"]
        return pixels(self.e.render())

    def native(self, p=MOVE):
        return mg.parameters(mg.AFFINE, p, self.state, self.layer, self.path, self.digest)

    def raw(self):
        block = mask_native_region(self.path, self.state, f"mask-{self.layer['id']}", 0, 0, *SIZE)
        return pixels(block).getchannel("R")

    def vector_path(self):
        with zipfile.ZipFile(self.path) as z:
            return json.loads(z.read("manifest.json"))["document"]["layers"][0]["vector_mask"]["path"]

    def apply(self, matrix):
        before = self.state["revision"]
        args = self.native(MOVE | {"matrix": matrix})
        self.assertEqual(args, dict(matrix=matrix, target="pixels", layer=self.layer["id"],
                                    interpolation="nearest"))
        self.exec(mg.AFFINE, **args)
        im = self.observe()
        self.assertGreater(self.state["revision"], before)
        return im

    def check_grid(self, before, after, m, *, bg=0):
        # Inverse map each destination pixel centre. The linear part is
        # integral, axis-aligned and nonsingular; no nearest-sample ties.
        a, b, c, d, e, f = m
        det = a*d-b*c
        for y in range(SIZE[1]):
            for x in range(SIZE[0]):
                u, v = x+.5-e, y+.5-f
                i, j = math.floor((d*u-c*v)/det), math.floor((a*v-b*u)/det)
                expected = bg if before.mode == "L" else (0, 0, 0, 0)
                if 0 <= i < SIZE[0] and 0 <= j < SIZE[1]:
                    expected = before.getpixel((i, j))
                actual = after.getpixel((x, y))
                if before.mode == "RGBA" and expected[3] == 0:
                    self.assertEqual(actual[3], 0)
                else:
                    self.assertEqual(actual, expected, (x, y, m))

    def test_both_masks_move_with_grid_and_survive_reopen(self):
        self.pixel()
        self.vector()
        before = self.observe()
        raw = self.raw()
        for m in [MOVE["matrix"], [-1, 0, 0, 1, 64, 0], [0, 1, -1, 0, 56, -8],
                  [2, 0, 0, 2, -32, -24], [0, -2, 2, 0, -16, 88]]:
            with self.subTest(matrix=m):
                after = self.apply(m)
                self.check_grid(before, after, m)
                self.check_grid(raw, self.raw(), m)
                self.assertTrue(self.layer["hasVectorMask"] and self.layer["hasMask"])
                self.exec("edit.undo")
                self.assertEqual(self.observe(), before)
        final = self.apply(MOVE["matrix"])
        shutil.copyfile(self.path, self.e.src / "linked.pcraft")
        self.assertFalse(self.e.call("doc.open", path="linked.pcraft")["warnings"])
        self.assertEqual(self.observe(), final)
        self.check_grid(raw, self.raw(), MOVE["matrix"])

    def test_reveal_default_preserved_and_old_mask_cleared(self):
        self.pixel(hide=True)
        before = self.observe()
        raw = self.raw()
        self.check_grid(before, self.apply(MOVE["matrix"]), MOVE["matrix"])
        self.check_grid(raw, self.raw(), MOVE["matrix"], bg=255)

    def test_vector_only_native_curve_handle_translation(self):
        self.vector(curve=True)
        before = self.observe()
        after = self.apply(MOVE["matrix"])
        self.check_grid(before, after, MOVE["matrix"])
        knot = self.vector_path()["subpaths"][0]["knots"][0]
        self.assertEqual(knot["anchor"], {"x": 29, "y": 21})
        self.assertEqual(knot["out_ctrl"], {"x": 32, "y": 25})
        self.assertEqual(self.layer["name"], "Layer 0")
        self.assertFalse(self.layer["hasMask"])

    def test_native_mask_properties_not_scaled_or_replaced(self):
        self.pixel()
        self.vector()
        self.exec("layer.layerMask.edit", density=65, feather=2)
        self.exec("layer.vectorMask.edit", density=80, feather=3, invert=True)
        self.observe()
        raw = self.raw()
        m = [2, 0, 0, 2, -32, -24]
        self.apply(m)
        self.check_grid(raw, self.raw(), m)
        with zipfile.ZipFile(self.path) as z:
            row = json.loads(z.read("manifest.json"))["document"]["layers"][0]
        for name, density, feather in [("mask", .65, 2), ("vector_mask", .8, 3)]:
            self.assertTrue(row[name]["enabled"] and row[name]["linked"])
            self.assertEqual(row[name]["density"], density)
            self.assertEqual(row[name]["feather"], feather)
        self.assertTrue(row["vector_mask"]["path"]["inverted"])

    def test_digest_and_bounds_fail_closed_without_native_write(self):
        self.pixel()
        self.vector()
        self.observe()
        with self.assertRaises(Rejected):
            self.native(MOVE | {"matrix": [1, 0, 0, 1, 29, 1]})  # vector only exceeds canvas
        with self.assertRaises(Rejected):
            self.native(MOVE | {"matrix": [1, 0, 0, 1, -23, 0]})  # pixel mask only exceeds canvas
        with self.assertRaises(Rejected):
            mg.parameters(mg.AFFINE, MOVE, self.state | {"revision": 9_999},
                          self.layer, self.path, self.digest)
        with self.path.open("ab") as f:
            f.write(b"tampered")
        with self.assertRaisesRegex(Rejected, "digest"):
            self.native()
        self.assertEqual(self.e.call("doc.inspect"), self.state)

    def test_refuse_absent_unlinked_disabled_selection_and_locked(self):
        self.observe()
        with self.assertRaises(Rejected):
            self.native()
        self.pixel()
        self.vector()
        for cmd, params in [
            ("layer.layerMask.linked", {"linked": False}),
            ("layer.vectorMask.edit", {"linked": False}),
            ("layer.vectorMask.edit", {"enabled": False}),
            ("layer.layerMask.enabled", {"enabled": False}),
            ("select.rect", {"x": 2, "y": 3, "width": 8, "height": 9}),
            ("layer.lockLayers", {"all": True}),
        ]:
            with self.subTest(command=cmd, params=params):
                self.exec(cmd, **params)
                self.observe()
                with self.assertRaises(Rejected):
                    self.native()
                self.assertEqual(self.e.call("doc.inspect"), self.state)
                self.exec("edit.undo")


if __name__ == "__main__":
    unittest.main()
