"""Guardrails and synthetic native acceptance for bounded vector masks."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile

from PIL import Image

from effective_masks import effective_mask_region
from engine import Session, pixels
from stdio import Rejected
import vector_tools as v

CLI = os.environ.get("PHOTOCRAFT_CLI") or shutil.which("photocraft-cli")
BOX = [[4, 4], [48, 4], [48, 36], [4, 36]]
OTHER = [[24, 10], [60, 10], [60, 42], [24, 42]]
CURVE = [{"anchor": [4, 4], "out": [4, 20], "smooth": True},
         {"anchor": [48, 4], "in": [48, 20]}, *BOX[2:]]


def polygon(knots):
    return {"path": {"subpaths": [{"knots": knots}]}}


class VectorGuards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "observed-v3.pcraft"
        self.active = dict(id=4, name="Example", kind="Pixel", hasVectorMask=False,
                           hasMask=False, vectorMaskEnabled=None)
        self.state = dict(width=64, height=48, revision=3, path=self.path.name,
                          activeLayer=4, selectedLayers=[4], layers=[self.active], hasSelection=False)
        self.row = dict(id=4, name="Example", locks=dict(all=False, pixels=False),
                        mask=None, content={"kind": "raster"})
        self.save()

    def save(self):
        doc = dict(size=dict(width=64, height=48), selection=None, layers=[self.row])
        with zipfile.ZipFile(self.path, "w") as z:
            z.writestr("manifest.json", json.dumps(dict(format_version=1, document=doc)))

    def check(self, p, cmd=v.ADD):
        return v.parameters(cmd, p, self.state, self.active, self.path)

    def test_accept_simple_concave_and_reject_invalid(self):
        concave = polygon([[0, 0], [64, 0], [64, 48], [31, 13], [0, 48]])
        self.assertEqual(self.check(concave), concave | {"layer": 4})
        for p in [
            {}, {"name": "work"}, {"path": None}, {"path": {"subpaths": []}},
            {"path": {"subpaths": [{"knots": BOX}, {"knots": BOX}]}},
            {"path": {"subpaths": [{"knots": BOX, "closed": False}]}},
            {"path": {"subpaths": [{"knots": BOX}], "inverted": 1}},
            polygon(BOX) | {"layer": 4}, polygon(BOX) | {"hide": True},
            polygon(BOX[:2]), polygon(BOX*33), polygon(BOX+BOX[:1]),
            polygon([[0, 0], [1, 1], [2, 2]]),
            polygon([[0, 0], [50, 40], [0, 40], [50, 0]]),
            polygon([[0, 0], [50, 0], [50, 40], [25, 0], [0, 40]]),
            *[polygon([bad]+BOX[1:]) for bad in (
                [-1, 0], [65, 4], [1, 49], [1.0, 1], [True, 3], [4, 4, 0], {"anchor": [4, 4]})]
        ]:
            with self.subTest(params=p), self.assertRaises(Rejected):
                self.check(p)

    def test_strict_complex_path_bounds_and_types(self):
        valid = {"path": {"fillRule": "evenodd", "inverted": True, "subpaths": [
            {"closed": True, "knots": CURVE}, {"knots": OTHER, "op": "subtract"}]}}
        self.assertEqual(self.check(valid), valid | {"layer": 4})
        saw = [[n*4, 2 + n % 2] for n in range(15)] + [[56, 30], [0, 30]]
        self.check(polygon(saw))
        for path in [
            {"subpaths": [{"knots": BOX, "op": "subtract"}]},
            {"subpaths": [{"knots": BOX, "op": "combine"}]*17},
            {"subpaths": [{"knots": saw, "op": "combine"}]*16},
            *[{"subpaths": [{"knots": BOX}], key: value} for key, value in [
                ("fillRule", "even-odd"), ("fill_rule", "nonzero"), ("invert", True),
                ("inverted", 0), ("fillRule", None)]],
            *[{"subpaths": [{"knots": BOX}, {"knots": OTHER, **bad}]} for bad in [
                {}, {"op": "join"}, {"op": "union"}, {"op": False},
                {"op": "combine", "closed": 1}, {"op": "exclude", "name": "bad"}]],
            *[polygon([CURVE[0] | bad, *BOX[1:]])["path"] for bad in [
                {"in": [1, -1]}, {"out": [65, 0]}, {"in": [2.5, 10]},
                {"in": [True, 4]}, {"in": [2, 3, 4]}, {"out": None},
                {"smooth": 1}, {"in_ctrl": [4, 4]}, {"anchor": [4, 36]}]],
        ]:
            with self.subTest(path=path), self.assertRaises(Rejected):
                self.check({"path": path})

    def test_snapshot_and_lock_guards(self):
        for changes in (dict(revision=4), dict(path="foreign.pcraft"), dict(quickMask=True),
                        dict(selectedLayers=[4, 5]), dict(activeLayer=2), dict(width=61)):
            with self.subTest(changes=changes), self.assertRaises(Rejected):
                v.parameters(v.ADD, polygon(BOX), self.state | changes, self.active, self.path)
        with self.assertRaises(Rejected):
            self.check({"density": 50}, v.EDIT)
        for changed in (dict(kind="Shape"), dict(hasVectorMask=True)):
            with self.assertRaises(Rejected):
                v.parameters(v.ADD, polygon(BOX), self.state, self.active | changed, self.path)
        for key in ("all", "pixels"):
            self.row["locks"] = dict(all=False, pixels=False) | {key: True}
            self.save()
            with self.assertRaises(Rejected):
                self.check(polygon(BOX))
        self.path.write_bytes(b"not a saved project")
        with self.assertRaises(Rejected):
            self.check(polygon(BOX))

    def test_reject_invalid_metadata_and_unsupported_geometry(self):
        self.active.update(hasVectorMask=True, vectorMaskEnabled=True)
        self.row["vector_mask"] = dict(path={"inverted": True}, enabled=True, linked=True,
                                       density=1, feather=0)
        self.save()
        for p in ({}, {"density": True}, {"density": 101}, {"feather": -1}, {"feather": 1001},
                  {"density": float("nan")}, {"linked": 0}, {"enabled": 1}, {"invert": True},
                  {"linked": False, "name": "mask"}, {"layer": 4}):
            with self.subTest(params=p), self.assertRaisesRegex(Rejected, "Invalid vector"):
                self.check(p, v.EDIT)
        with self.assertRaises(Rejected):
            self.check(polygon(BOX), v.EDIT)


@unittest.skipUnless(CLI, "set PHOTOCRAFT_CLI for native vector mask tests")
class NativeVector(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.e = Session(CLI, tmp.name, "serve")
        self.addCleanup(self.e.close)
        self.src = self.e.src / "sample.png"
        Image.new("RGB", (64, 48), (40, 80, 70)).save(self.src)
        self.sha = hashlib.sha256(self.src.read_bytes()).digest()
        self.e.call("doc.open", path=self.src.name)
        self.original = self.observe()

    def tearDown(self):
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).digest(), self.sha)

    def observe(self):
        rev = self.e.call("doc.inspect")["revision"]
        self.path = self.e.dst / f"observed-v{rev}.pcraft"
        self.assertFalse(self.e.call("doc.save", path=self.path.name)["warnings"])
        self.state = self.e.call("doc.inspect")
        self.layer, = self.state["layers"]
        return pixels(self.e.render())

    def apply(self, cmd, p):
        args = v.parameters(cmd, p, self.state, self.layer, self.path)
        before = self.state["revision"]
        self.e.execute(cmd, **args)
        im = self.observe()
        self.assertGreater(self.state["revision"], before)
        return im

    def test_create_replace_undo_and_reopen(self):
        im = self.apply(v.ADD, polygon(BOX))
        self.assertEqual(im.getpixel((5, 5))[3], 255)
        self.assertEqual(im.getpixel((49, 5))[3], 0)
        before = self.state
        for cmd, p in ((v.ADD, polygon(BOX)), (v.EDIT, polygon(BOX[1:]+BOX[:1])),
                       (v.EDIT, polygon(BOX[::-1])), (v.EDIT, {"enabled": True})):
            with self.assertRaises(Rejected):
                self.apply(cmd, p)
        self.assertEqual(self.e.call("doc.inspect"), before)
        moved = self.apply(v.EDIT, polygon([[16, 1], [62, 1], [62, 40], [16, 40]]))
        self.assertEqual(moved.getpixel((5, 5))[3], 0)
        self.assertEqual(moved.getpixel((49, 5))[3], 255)
        shutil.copyfile(self.path, self.e.src / "saved.pcraft")
        for expected in (im, self.original):
            self.e.execute("edit.undo")
            self.assertEqual(pixels(self.e.render()), expected)
        self.assertFalse(self.e.call("doc.open", path="saved.pcraft")["warnings"])
        self.assertEqual(pixels(self.e.render()), moved)
        self.assertTrue(self.e.call("doc.inspect")["layers"][0]["hasVectorMask"])

    def test_mixed_mask_and_effective_native_oracle(self):
        self.e.execute("select.rect", x=20, y=0, width=42, height=48)
        self.e.execute("layer.layerMask.revealSelection")
        pixel_only = self.observe()
        combined = self.apply(v.ADD, polygon(BOX))
        self.assertEqual(combined.getpixel((9, 12))[3], 0)
        self.assertEqual(combined.getpixel((32, 12))[3], 255)
        self.assertEqual(combined.getpixel((55, 12))[3], 0)
        props = dict(density=73.5, feather=2.5, linked=False)
        edited = self.apply(v.EDIT, props)
        with self.assertRaises(Rejected):
            self.apply(v.EDIT, props)
        self.assertTrue(0 < edited.getpixel((55, 12))[3] < 255)
        self.assertTrue(edited.getpixel((55, 12))[3] < edited.getpixel((48, 12))[3] < 255)
        _, mask = effective_mask_region(CLI, self.path, self.state, self.layer["id"], 0, 0, 64, 48)
        self.assertEqual(pixels(mask).getchannel("R"), edited.getchannel("A"))
        self.assertEqual(self.apply(v.EDIT, {"enabled": False}), pixel_only)
        self.assertEqual(self.apply(v.EDIT, {"enabled": True}), edited)

    def test_boolean_regions_then_explicit_inversion(self):
        expected = {"combine": [0, 255, 255, 255], "subtract": [0, 255, 0, 0],
                    "intersect": [0, 0, 255, 0], "exclude": [0, 255, 0, 255]}
        for op, values in expected.items():
            path = {"fillRule": "evenodd", "inverted": False, "subpaths": [
                {"knots": BOX}, {"op": op, "knots": OTHER}]}
            cmd = v.ADD if op == "combine" else v.EDIT
            rendered = self.apply(cmd, {"path": path})
            self.assertEqual([rendered.getpixel((x, 20))[3] for x in (2, 10, 32, 54)], values)
        before = self.state
        for rejected in ({"inverted": False}, {"invert": True}, {"inverted": 1},
                         {"path": path, "inverted": True}, {"path": path}):
            with self.assertRaises(Rejected):
                self.apply(v.EDIT, rejected)
        self.assertEqual(self.e.call("doc.inspect"), before)
        inverted = self.apply(v.EDIT, {"inverted": True})
        self.assertEqual(inverted.getchannel("A"), rendered.getchannel("A").point(lambda a: 255-a))
        # Already inverted: a second property edit must not toggle back.
        self.assertEqual(self.apply(v.EDIT, {"inverted": True, "linked": False}), inverted)
        self.assertEqual(self.apply(v.EDIT, {"inverted": False}), rendered)

    def test_bezier_compound_reopen_undo_and_effective_readback(self):
        path = {"inverted": True, "subpaths": [
            {"knots": CURVE}, {"op": "subtract", "knots": OTHER}]}
        im = self.apply(v.ADD, {"path": path})
        # Above the curve: inverted path reveals; below: hides until the
        # subtracted rectangle begins. Straightening the handles changes this.
        self.assertEqual(im.getpixel((20, 7))[3], 255)
        self.assertEqual(im.getpixel((20, 20))[3], 0)
        self.assertEqual(im.getpixel((30, 20))[3], 255)
        with zipfile.ZipFile(self.path) as z:
            saved = json.loads(z.read("manifest.json"))["document"]["layers"][0]["vector_mask"]["path"]
        self.assertTrue(saved["inverted"])
        self.assertEqual(saved["subpaths"][1]["op"], "Subtract")
        first, second = saved["subpaths"][0]["knots"][:2]
        self.assertTrue(first["smooth"])
        self.assertEqual(first["out_ctrl"], {"x": 4, "y": 20})
        self.assertEqual(second["in_ctrl"], {"x": 48, "y": 20})
        reverse = [BOX[3], BOX[2], {"anchor": BOX[1], "out": [48, 20]},
                   {"anchor": BOX[0], "in": [4, 20], "smooth": True}]
        with self.assertRaisesRegex(Rejected, "already matches"):
            self.apply(v.EDIT, {"path": {"inverted": True, "subpaths": [
                {"knots": reverse}, {"op": "subtract", "knots": OTHER}]}})
        _, frame = effective_mask_region(CLI, self.path, self.state, self.layer["id"], 0, 0, 64, 48)
        self.assertEqual(pixels(frame).getchannel("R"), im.getchannel("A"))
        shutil.copyfile(self.path, self.e.src / "curve.pcraft")
        straight = self.apply(v.EDIT, {"path": {"inverted": True, "subpaths": [
            {"knots": BOX}, {"op": "subtract", "knots": OTHER}]}})
        self.assertEqual(straight.getpixel((20, 7))[3], 0)
        self.e.execute("edit.undo")
        self.assertEqual(self.observe(), im)
        self.assertFalse(self.e.call("doc.open", path="curve.pcraft")["warnings"])
        self.assertEqual(self.observe(), im)
        with self.assertRaises(Rejected):
            self.apply(v.EDIT, {"inverted": True})

    def test_locked_and_implicit_curve_replacements_blocked(self):
        self.apply(v.ADD, polygon(BOX))
        self.e.execute("layer.lockLayers", all=True)
        self.observe()
        with self.assertRaisesRegex(Rejected, "unlocked"):
            self.apply(v.EDIT, {"density": 25})
        self.e.execute("edit.undo")
        self.e.execute(v.EDIT, **polygon([{"anchor": [4, 4], "out": [25, 14]}]+BOX[1:]))
        self.observe()
        with self.assertRaisesRegex(Rejected, "explicit path.inverted"):
            self.apply(v.EDIT, polygon(BOX))
        before = self.state
        with self.assertRaises(Rejected):
            v.parameters(v.EDIT, {"inverted": True}, self.state | {"revision": 0}, self.layer, self.path)
        self.assertEqual(self.e.call("doc.inspect"), before)


if __name__ == "__main__":
    unittest.main()
