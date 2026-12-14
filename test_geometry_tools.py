"""Native 0.10.0 geometry checks using a synthetic asymmetric RGB fixture only."""
import hashlib
import os
import shutil
import tempfile
import unittest

from PIL import Image

import geometry_tools as g
from engine import Session, pixels
from stdio import Rejected

CLI = os.environ.get("PHOTOCRAFT_CLI") or shutil.which("photocraft-cli")


class ParameterChecks(unittest.TestCase):
    def setUp(self):
        self.layer = dict(id=1, visible=True, opacity=1, blend="Normal", fill=1,
                          bounds=[0, 0, 6000, 4000])
        self.state = dict(width=6000, height=4000, layers=[self.layer, dict(id=2, kind="Adjustment")])

    def valid(self, cmd, params):
        return g.parameters(cmd, params, self.state, self.layer)

    def test_geometry_boundaries(self):
        self.assertEqual(self.valid(g.CROP, dict(x=5999, y=3999, width=1, height=1)),
                         dict(x=5999, y=3999, width=1, height=1, deleteCroppedPixels=False))
        size = dict(width=6000, height=6000, resample="nearest")
        self.assertEqual(self.valid(g.SIZE, size), size)
        for command, params in [
            (g.CROP, dict(x=-1, y=0, width=2, height=2)),
            (g.CROP, dict(x=0, y=0, width=2, height=2, deleteCroppedPixels=True)),
            (g.CROP, dict(x=5999, y=3999, width=2, height=1)),
            (g.CROP, dict(x=0, y=0, width=6000, height=4000)),
            (g.SIZE, size | dict(height=4000)),
            (g.SIZE, dict(width=True, height=1, resample="nearest")),
            (g.SIZE, dict(width=0, height=1, resample="nearest")),
            (g.SIZE, dict(width=16385, height=1, resample="nearest")),
            (g.SIZE, size | dict(height=6001)), (g.SIZE, size | dict(resample="none")),
            (g.SIZE, size | dict(resample="invented")), (g.SIZE, size | dict(percent=2)),
            (g.ROTATE+"90cw", dict(angle=45)), ("image.rotation.arbitrary", {}),
        ]:
            with self.subTest(params=params), self.assertRaises(Rejected):
                self.valid(command, params)
        self.state.update(width=8, height=4)
        with self.assertRaises(Rejected):
            self.valid(g.SIZE, dict(width=65, height=4, resample="bicubic"))
        with self.assertRaises(Rejected):  # off-canvas area after a crop
            self.valid(g.SIZE, dict(width=16, height=8, resample="bicubic"))

    def test_nested_layer_budget(self):
        size = dict(width=6000, height=6000, resample="nearest")
        child = dict(id=4, kind="Pixel", visible=False, bounds=[0, 0, 6000, 4000])
        group = dict(id=3, kind="Group", bounds=None, children=[child])
        self.state["layers"].append(dict(id=5, kind="Group", children=[group]))
        self.assertEqual(self.valid(g.SIZE, size), size)
        # Offset height 4000 scales to ceil(3999*1.5)-floor(-1*1.5) = 6001.
        for bounds in ([0, -1, 6000, 4000], [0, 0, 17000, 1], [0, 0, 1, -1],
                       [0, 0, 10], [0, 0, 1, True], None):
            child["bounds"] = bounds
            with self.subTest(bounds=bounds), self.assertRaises(Rejected):
                self.valid(g.SIZE, size)
        del group["children"]
        with self.assertRaises(Rejected):
            self.valid(g.SIZE, size)

    def test_layer_boundaries(self):
        self.assertEqual(self.valid(g.SELECT, {"layer": 2}), {"layer": 2, "mode": "replace"})
        self.assertEqual(self.valid(g.PROPS, {"opacity": 0}), {"opacity": 0, "layer": 1})
        for command, params in [
            (g.SELECT, {"layer": True}), (g.SELECT, {"layer": 1}), (g.SELECT, {"layer": 3}),
            (g.SELECT, {"layer": 2, "mode": "add"}), (g.NEW, {"name": " "}),
            (g.NEW, {"name": "a\nb"}), (g.NEW, {"name": "x", "position": "below"}),
            (g.PROPS, {"opacity": 30}), (g.PROPS, {"fill": float("nan")}),
            (g.PROPS, {"visible": 0}), (g.PROPS, {"layer": 2, "visible": False}),
            (g.PROPS, {"visible": True}), (g.PROPS, {"blend": "Pass Through"}),
            (g.PROPS, {"locked": True}),
        ]:
            with self.subTest(params=params), self.assertRaises(Rejected):
                self.valid(command, params)


@unittest.skipUnless(CLI, "set PHOTOCRAFT_CLI to test live geometry")
class NativeGeometry(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        e = self.e = Session(CLI, temp.name, "serve")
        self.addCleanup(e.close)
        self.src = e.src / "grid.png"
        im = Image.new("RGB", (12, 8))
        for y in range(8):
            for x in range(12):
                im.putpixel((x, y), (x*19+3, y*29+1, x*5+y*11))
        im.save(self.src)
        self.sha = hashlib.sha256(self.src.read_bytes()).digest()
        e.call("doc.open", path="grid.png")
        self.original = pixels(e.render())
        self.assertEqual(self.original, im.convert("RGBA"))

    def tearDown(self):
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).digest(), self.sha)

    def state(self):
        return self.e.call("doc.inspect")

    def apply(self, command, **params):
        before = self.state()
        active = next(x for x in before["layers"] if x["id"] == before["activeLayer"])
        self.e.execute(command, **g.parameters(command, params, before, active))
        state = self.state()
        self.assertGreater(state["revision"], before["revision"])
        im = pixels(self.e.render())
        self.assertEqual(im.size, (state["width"], state["height"]))
        return state, im

    def restore(self):
        self.e.execute("edit.undo")
        self.assertEqual(pixels(self.e.render()), self.original)

    def test_turns_against_integer_coordinate_map(self):
        mapping = {
            "90cw": lambda x, y: (7-y, x), "90ccw": lambda x, y: (y, 11-x),
            "180": lambda x, y: (11-x, 7-y),
            "flipCanvasHorizontal": lambda x, y: (11-x, y),
            "flipCanvasVertical": lambda x, y: (x, 7-y),
        }
        for name, destination in mapping.items():
            with self.subTest(name=name):
                state, im = self.apply(g.ROTATE+name)
                self.assertEqual(im.size, (8, 12) if name.startswith("90") else (12, 8))
                for y in range(8):
                    for x in range(12):
                        self.assertEqual(im.getpixel(destination(x, y)), self.original.getpixel((x, y)))
                self.restore()

    def test_crop_keeps_hidden_pixels_and_clears_selection(self):
        self.e.execute("select.rect", x=1, y=1, width=2, height=2)
        before = self.state()
        state, im = self.apply(g.CROP, x=3, y=2, width=7, height=4)
        self.assertEqual(im.size, (7, 4))
        self.assertFalse(state["hasSelection"])
        self.assertEqual(state["layers"][0]["bounds"], [-3, -2, 12, 8])
        for y in range(4):
            for x in range(7):
                self.assertEqual(im.getpixel((x, y)), self.original.getpixel((x+3, y+2)))
        saved = self.e.call("doc.save", path="crop.pcraft")
        self.assertFalse(saved["warnings"])
        self.restore()
        self.assertEqual(self.state()["selectionBounds"], before["selectionBounds"])
        shutil.copyfile(self.e.dst / "crop.pcraft", self.e.src / "reopen.pcraft")
        self.e.call("doc.open", path="reopen.pcraft")
        self.assertEqual(pixels(self.e.render()), im)
        self.assertEqual(self.state()["layers"][0]["bounds"], [-3, -2, 12, 8])

    def test_resample_and_restore(self):
        for method in g.RESAMPLERS:
            with self.subTest(method=method):
                _, im = self.apply(g.SIZE, width=24, height=16, resample=method)
                self.assertEqual(im.size, (24, 16))
                self.assertNotEqual(im.getpixel((0, 0)), im.getpixel((23, 15)))
                if method == "nearest":
                    for y in range(16):
                        for x in range(24):
                            self.assertEqual(im.getpixel((x, y)), self.original.getpixel((x//2, y//2)))
                self.restore()

    def test_group_resize_and_fraction_no_op(self):
        self.e.execute("layer.duplicate")
        self.apply(g.PROPS, opacity=.1)
        with self.assertRaises(Rejected):
            self.apply(g.PROPS, opacity=.1)
        self.e.execute("layer.groupLayers")
        self.e.execute("layer.groupLayers")
        state, im = self.apply(g.SIZE, width=24, height=16, resample="nearest")
        child = state["layers"][0]["children"][0]["children"][0]
        self.assertEqual(child["bounds"], [0, 0, 24, 16])
        self.assertEqual(im.size, (24, 16))

    def test_layer_create_select_and_update(self):
        old = self.state()["activeLayer"]
        state, im = self.apply(g.NEW, name="Overlay", mode="Screen", opacity=.75)
        top = state["activeLayer"]
        self.assertNotEqual(top, old)
        self.assertEqual(state["layers"][0]["name"], "Overlay")
        self.assertEqual(state["layers"][0]["blend"], "Screen")
        self.assertEqual(state["layers"][0]["opacity"], .75)
        self.assertEqual(im, self.original)
        state, _ = self.apply(g.PROPS, blend="Multiply", opacity=.5, fill=.25, visible=False)
        updated = state["layers"][0]
        self.assertEqual((updated["blend"], updated["opacity"], updated["fill"], updated["visible"]),
                         ("Multiply", .5, .25, False))
        state, _ = self.apply(g.SELECT, layer=old)
        self.assertEqual(state["selectedLayers"], [old])
        state, faded = self.apply(g.PROPS, opacity=.5)
        self.assertEqual(state["layers"][0], updated | {"selected": False})
        self.assertEqual(state["layers"][1]["name"], "Layer 0")
        self.assertLess(faded.getpixel((5, 3))[3], 255)
        self.restore()


if __name__ == "__main__":
    unittest.main()
