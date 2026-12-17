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

    def test_warp_budget_includes_hidden_pixels_and_filter_support(self):
        with self.assertRaisesRegex(Rejected, "Rotated canvas"):
            self.valid(g.ANGLE, dict(angle=45, direction="ccw", interpolation="nearest"))
        for bounds in [[[0, 0, 6000, 6000]], [[-2000, 0, 5000, 4000]]*2,
                       [[0, 0, 16383, 1]]]:
            with self.subTest(bounds=bounds), self.assertRaisesRegex(Rejected, "Warped layer"):
                g._warp_budget(bounds, [1, 0, 0, 1, 1, 1], "nearest", (80, 80), layer=False)

    def test_quad_winding_horizons_and_budget(self):
        rect = [[0, 0], [12, 0], [12, 8], [0, 8]]
        for q, message in (
            (rect, "Identity"), (rect[::-1], "Order"), (rect[1:]+rect[:1], "Order"),
            (rect[:2]+rect[2:][::-1], "Order"), (rect[:3]+rect[:1], "Order"),
            ([[0, 0], [12, 3], [8, 8], [7, 4]], "convex"),
            ([[5, 0], [6, 0], [12, 8], [0, 8]], "Forward projective horizon"),
            ([[0, 0], [12, 0], [8, 8], [5, 8]], "Inverse projective horizon"),
            ([[1, 1], [2, 1], [2, 7], [1, 7]], "scale limits"),
            (rect[:3], "integer"), (rect+rect, "integer"), (None, "integer"),
            *[([p]+rect[1:], "integer") for p in ([0, 0, 0], [True, 0], [0, 8.1],
                                                   [0, float("nan")], [13, 0], [-1, 1])],
        ):
            with self.subTest(quad=q), self.assertRaisesRegex(Rejected, message):
                g._quad_rect(q, [0, 0, 12, 8], [12, 8])
        for w, h in ((6000, 6000), (16384, 100)):
            with self.assertRaisesRegex(Rejected, "budget"):
                g._quad_rect([[1, 0], [w-1, 0], [w, h], [0, h]], [0, 0, w, h], [w, h])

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
        snapshot = None
        if command in (g.ANGLE, g.AFFINE):
            snapshot = self.e.dst / f"geometry-v{before['revision']}.pcraft"
            self.assertFalse(self.e.call("doc.save", path=snapshot.name)["warnings"])
            before = self.state()
        self.e.execute(command, **g.parameters(command, params, before, active, snapshot))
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

    def test_arbitrary_rotation_direction_pixels_and_restore(self):
        for direction in ("cw", "ccw"):
            for interp in ("nearest", "bilinear", "bicubic"):
                with self.subTest(direction=direction, interp=interp):
                    _, im = self.apply(g.ANGLE, angle=30, direction=direction, interpolation=interp)
                    self.assertEqual(im.size, (15, 13))
                    self.assertEqual(im.getpixel((0, 0)), (255, 255, 255, 255))
                    if interp == "nearest":
                        # Inverse-map asymmetric destination pixel centres. Skip
                        # ties where platform differences can choose either texel.
                        c, s = 3**.5/2, (.5 if direction == "cw" else -.5)
                        checked = 0
                        for i in range(15):
                            for j in range(13):
                                x, y = i-7, j-6
                                u, v = 6+c*x+s*y, 4-s*x+c*y
                                if 0 < u < 12 and 0 < v < 8 and not (u.is_integer() or v.is_integer()):
                                    self.assertEqual(im.getpixel((i, j)), self.original.getpixel((int(u), int(v))))
                                    checked += 1
                        self.assertGreater(checked, 70)
                    self.restore()

    def test_affine_exact_moves_and_undo(self):
        for matrix, shift in (([1, 0, 0, 1, 1, 2], lambda y: (1, 2)),
                              ([1, 0, .5, 1, 0, 0], lambda y: ((y+1)//2, 0))):
            with self.subTest(matrix=matrix):
                state, im = self.apply(g.AFFINE, matrix=matrix, interpolation="nearest")
                self.assertEqual(im.size, (12, 8))
                self.assertEqual(state["layers"][0]["name"], "Layer 0")
                for y in range(8):
                    dx, dy = shift(y)
                    for x in range(12):
                        expected = ((0, 0, 0, 0) if x < dx or y < dy
                                    else self.original.getpixel((x-dx, y-dy)))
                        self.assertEqual(im.getpixel((x, y)), expected)
                self.restore()
                self.assertEqual(self.state()["layers"][0]["name"], "Background")

    def test_affine_on_duplicate_preserves_other_layer(self):
        old = self.state()["activeLayer"]
        self.e.execute("layer.duplicate")
        for interp in ("bilinear", "bicubic"):
            state, im = self.apply(g.AFFINE, matrix=[.5, 0, 0, .5, 3, 2], interpolation=interp)
            self.assertEqual(state["layers"][1]["id"], old)
            self.assertEqual(state["layers"][1]["bounds"], [0, 0, 12, 8])
            self.assertEqual(im.getpixel((0, 0)), self.original.getpixel((0, 0)))
            self.assertNotEqual(im.getpixel((4, 3)), self.original.getpixel((4, 3)))
            self.restore()
        state, _ = self.apply(g.ANGLE, direction="ccw", angle=45, interpolation="nearest")
        self.assertEqual((state["width"], state["height"]), (15, 15))
        self.restore()

    def test_true_perspective_pixels_and_undo(self):
        # Centred trapezoid: top width 8, bottom width 12. Unlike affine
        # scaling the inverse compression factor depends on output row.
        quad = [[2, 0], [10, 0], [12, 8], [0, 8]]
        for interp in ("nearest", "bilinear"):
            with self.subTest(interpolation=interp):
                state, im = self.apply(g.AFFINE, quad=quad, interpolation=interp)
                self.assertEqual(im.size, self.original.size)
                self.assertEqual(state["layers"][0]["name"], "Layer 0")
                count = 0
                for y in range(8):
                    for x in range(12):
                        scale = 24/(16+y+.5)
                        u, v = 6+(x+.5-6)*scale, (y+.5)*scale
                        if interp == "nearest":
                            expected = (self.original.getpixel((int(u), int(v))) if 0 <= u < 12
                                        and 0 <= v < 8 else (0, 0, 0, 0))
                        elif .5 <= u < 11.5 and .5 <= v < 7.5:
                            # Bilinear interpolation reproduces the input RGB
                            # ramps exactly away from partially covered edges.
                            i, j = u-.5, v-.5
                            expected = (round(i*19+3), round(j*29+1), round(i*5+j*11), 255)
                        else:
                            continue
                        self.assertEqual(im.getpixel((x, y)), expected)
                        count += 1
                self.assertGreaterEqual(count, 50)
                self.restore()
                self.assertEqual(self.state()["layers"][0]["name"], "Background")

    def test_quad_offset_layer_and_rejections(self):
        quad = [[3, 1], [9, 1], [10, 7], [2, 7]]
        args = dict(quad=quad, interpolation="nearest")
        before = self.state()["revision"]
        for bad in (dict(matrix=[1, 0, 0, 1, 0, 1]), dict(rect=[0, 0, 3, 1]), dict(target="mask"),
                    dict(layer=1), dict(interpolation="bicubic"), dict(quad=quad[::-1])):
            with self.subTest(bad=bad), self.assertRaises(Rejected):
                self.apply(g.AFFINE, **(args | bad))
        self.assertEqual(self.state()["revision"], before)
        _, small = self.apply(g.AFFINE, matrix=[2/3, 0, 0, .75, 2, 1], interpolation="nearest")
        self.assertEqual(self.state()["layers"][0]["bounds"], [2, 1, 8, 6])
        _, moved = self.apply(g.AFFINE, **args)
        self.assertEqual(moved.getpixel((2, 1))[3], 0)
        self.assertEqual(moved.getpixel((3, 1)), small.getpixel((2, 1)))
        self.assertEqual(moved.getpixel((9, 6)), small.getpixel((9, 6)))
        self.e.execute("edit.undo")
        self.assertEqual(pixels(self.e.render()), small)
        self.restore()
        self.apply(g.CROP, x=1, y=0, width=11, height=8)
        with self.assertRaisesRegex(Rejected, "full layer bounds"):
            self.apply(g.AFFINE, **args)
        self.restore()

    def test_warp_rejects_unsafe_state_and_parameters(self):
        turn = dict(angle=30, direction="cw", interpolation="nearest")
        move = dict(matrix=[1, 0, 0, 1, 1, 2], interpolation="nearest")
        rev = self.state()["revision"]
        for bad in [dict(angle=a) for a in (0, -1, True, 90, 180, 360, float("nan"))] + [
                dict(direction="up"), dict(interpolation="automatic"), dict(target="pixels")]:
            with self.subTest(bad=bad), self.assertRaises(Rejected):
                self.apply(g.ANGLE, **(turn | bad))
        for bad in [dict(matrix=m) for m in (
                [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, .2, 0], [1, 0, 0, 0, 1, 2],
                [1, 0, 0, 1, 500, 0], [1, 0, .1, .249, 1, 2], [4, 0, .1, 1, 0, 0],
                [True, 0, 0, 1, 1, 2], [float("inf"), 0, 0, 1, 1, 2], [1, 0], None)] + [
                dict(interpolation="bogus"), dict(quad=[]), dict(layer=1), dict(target="mask")]:
            with self.subTest(bad=bad), self.assertRaises(Rejected):
                self.apply(g.AFFINE, **(move | bad))
        self.assertEqual(self.state()["revision"], rev)
        self.e.execute("view.newGuide", orientation="horizontal", position=3)
        with self.assertRaisesRegex(Rejected, "guides"):
            self.apply(g.ANGLE, **turn)
        self.e.execute("view.clearGuides")
        self.e.execute("layer.duplicate")
        for cmd, params in [("layer.lockLayers", dict(position=True)),
                            ("select.rect", dict(x=2, y=2, width=3, height=4)),
                            ("layer.layerMask.revealAll", {}), ("layer.groupLayers", {})]:
            self.e.execute(cmd, **params)
            for action, args in ((g.ANGLE, turn), (g.AFFINE, move)):
                with self.subTest(cmd=cmd, action=action), self.assertRaises(Rejected):
                    self.apply(action, **args)
            self.restore()
        self.assertEqual(pixels(self.e.render()), self.original)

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

    def test_soft_light_luminosity_and_color_blend_modes(self):
        """Verify Soft Light, Luminosity and Color across color/gray patches, masks, reopen and undo."""
        base = self.original
        half_w = base.width // 2
        inside = (max(0, half_w // 2), min(base.height - 1, 2))
        outside = (min(base.width - 1, half_w + 2), min(base.height - 1, 2))
        for mode in ("Soft Light", "Luminosity", "Color"):
            state, _ = self.apply(g.NEW, name=f"bm_{mode}", mode=mode, opacity=0.75)
            self.assertEqual(state["layers"][0]["blend"], mode)
            self.e.execute("edit.fill", contents="color", color="#e06040")
            self.e.execute("select.rect", x=0, y=0, width=half_w, height=base.height, antiAlias=False)
            self.e.execute("layer.layerMask.revealSelection")
            rendered = pixels(self.e.render())
            self.assertNotEqual(rendered.getpixel(inside), base.getpixel(inside))
            self.assertEqual(rendered.getpixel(outside), base.getpixel(outside))
            fname = f"blend_{mode.replace(' ', '_')}.pcraft"
            self.e.call("doc.save", path=fname)
            with tempfile.TemporaryDirectory() as other, Session(CLI, other, "serve") as eng2:
                (eng2.src / fname).write_bytes((self.e.dst / fname).read_bytes())
                eng2.call("doc.open", path=fname)
                self.assertEqual(eng2.call("doc.inspect")["layers"][0]["blend"], mode)
                self.assertEqual(pixels(eng2.render()).tobytes(), rendered.tobytes())
            self.apply(g.PROPS, blend="Normal")
            self.e.execute("edit.undo")
            self.assertEqual(pixels(self.e.render()).tobytes(), rendered.tobytes())
            for _ in range(4):
                self.e.execute("edit.undo")
            self.assertEqual(pixels(self.e.render()), base)
        # Verify 50% neutral gray Soft Light dodge/burn identity & directional shift
        self.apply(g.NEW, name="dodge_burn", mode="Soft Light", opacity=1.0)
        self.e.execute("edit.fill", contents="color", color="#808080")
        mid = pixels(self.e.render())
        self.assertEqual(mid.tobytes(), base.tobytes())
        self.e.execute("edit.fill", contents="color", color="#c0c0c0")
        bright = pixels(self.e.render())
        self.e.execute("edit.fill", contents="color", color="#404040")
        dark = pixels(self.e.render())
        self.assertGreater(sum(bright.getpixel(inside)[:3]), sum(base.getpixel(inside)[:3]))
        self.assertLess(sum(dark.getpixel(inside)[:3]), sum(base.getpixel(inside)[:3]))
        for _ in range(4):
            self.e.execute("edit.undo")
        self.assertEqual(pixels(self.e.render()), base)


if __name__ == "__main__":
    unittest.main()
