"""Raw plane tests. Set PHOTOCRAFT_CLI to the pinned binary for engine integration."""
import base64
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile

from PIL import Image, ImageChops

from engine import Session, pixels
from masks import GRAY, mask_native_region, planes, surface

CLI = os.environ.get("PHOTOCRAFT_CLI") or shutil.which("photocraft-cli")
SIZE = (515, 271)  # partial tiles on both axes; right edge of the third tile
RECT = dict(x=120, y=103, width=223, height=160, antiAlias=False)
BOX = (120, 103, 343, 263)


def gray(block):
    with Image.open(io.BytesIO(base64.b64decode(block["data"], validate=True))) as im:
        if im.mode != "L" or im.format != "PNG":
            raise AssertionError("Expected an unconverted grayscale PNG")
        return im.copy()


class SurfaceChecks(unittest.TestCase):
    def test_default_and_format(self):
        spec = {"format": GRAY, "default": "ff", "tiles": []}
        self.assertEqual(surface(None, spec, SIZE).getextrema(), (255, 255))
        for changes in ({"format": dict(GRAY, sample="U16")}, {"default": "100"},
                        {"tiles": [{"tx": 0, "ty": 1, "hash": "bad"}]}):
            with self.assertRaises(ValueError):
                surface(None, spec | changes, SIZE)

    def test_group_child_identity(self):
        # Small manifest only: do not use this fixture as engine evidence.
        child = dict(id=4, mask=dict(surface=dict(format=GRAY, default="ff", tiles=[]),
                                     enabled=False, linked=True, density=.8, feather=10),
                     content={"kind": "raster"})
        group = dict(id=5, mask=None, content={"kind": "group", "children": [child]})
        manifest = dict(format_version=1, document=dict(
            size={"width": 19, "height": 23}, layers=[group], selection=None))
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("manifest.json", json.dumps(manifest))
        data = dict(width=19, height=23, hasSelection=False,
                    layers=[dict(id=5, hasMask=False, children=[dict(id=4, hasMask=True)])])
        im = Image.new("RGBA", (19, 23))
        self.assertEqual([n for n, *_ in planes(archive, data, im)], ["mask-4"])
        data["layers"][0]["children"][0]["id"] = 8
        with self.assertRaises(ValueError):
            list(planes(archive, data, im))


@unittest.skipUnless(CLI, "Set PHOTOCRAFT_CLI to run live mask tests")
class RealMasks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Session(CLI, tmp.name, "serve")
        self.addCleanup(self.engine.close)
        im = Image.new("RGB", SIZE, "#808080")
        im.paste("black", (144, 83, 300, 200))
        im.save(self.engine.src / "sample.png")
        self.engine.call("doc.open", path="sample.png")
        self.baseline = pixels(self.engine.render())
        self.assertEqual(self.baseline, im.convert("RGBA"))
        self.expected = Image.new("L", SIZE)
        self.expected.paste(255, BOX)

    def observe(self):
        e = self.engine
        state = e.call("doc.inspect")
        composite = pixels(e.render())
        path = "saved.pcraft"
        e.call("doc.save", path=path)
        info = []
        pairs = {label: (gray(raw), pixels(overlay))
                 for label, raw, overlay in planes(e.dst / path, state, composite, info)}
        self.assertEqual(state["revision"], e.call("doc.inspect")["revision"])
        return composite, pairs, {row["kind"]: row for row in info}

    def test_selection_boolean_quick_mask_and_pixel_properties(self):
        run = self.engine.execute
        run("select.rect", **RECT)
        composite, pairs, info = self.observe()
        self.assertEqual(composite, self.baseline)
        plane, overlay = pairs["selection"]
        self.assertEqual(plane, self.expected)
        self.assertEqual(overlay.crop(BOX), composite.crop(BOX))
        self.assertNotEqual(overlay.getpixel((20, 20)), composite.getpixel((20, 20)))
        run("select.editInQuickMaskMode")
        self.assertEqual(self.observe()[1]["quick-mask"][0], self.expected)
        run("select.editInQuickMaskMode")
        run("select.rect", mode="subtract", x=140, y=120, width=80, height=76, antiAlias=False)
        sub = self.expected.copy()
        sub.paste(0, (140, 120, 220, 196))
        self.assertEqual(self.observe()[1]["selection"][0], sub)
        run("select.rect", mode="add", x=140, y=120, width=80, height=76, antiAlias=False)
        run("layer.layerMask.revealSelection")
        masked, pairs, info = self.observe()
        key = info["pixel"]["label"]
        self.assertNotIn("selection", pairs)
        self.assertEqual(pairs[key][0], self.expected)
        self.assertEqual(masked.getchannel("A"), self.expected)
        run("layer.layerMask.edit", density=50, feather=3)
        changed, pairs, info = self.observe()
        self.assertEqual(pairs[key][0], self.expected)
        self.assertEqual(info["pixel"]["density_0_1"], .5)
        self.assertEqual(info["pixel"]["feather_px"], 3)
        self.assertEqual(info["pixel"]["effective_mask"], "not_observed")
        self.assertTrue(127 <= changed.getpixel((10, 10))[3] <= 128)
        self.assertTrue(128 < changed.getpixel((121, 113))[3] < 255)
        run("layer.layerMask.enabled", enabled=False)
        disabled, pairs, info = self.observe()
        self.assertFalse(info["pixel"]["enabled"])
        self.assertEqual(pairs[key][0], self.expected)
        self.assertEqual(disabled, self.baseline)
        run("layer.layerMask.delete")
        self.assertEqual(self.observe()[1], {})

    def test_adjustment_layer_protects_outside_and_feather_is_not_binary(self):
        run = self.engine.execute
        run("select.rect", **RECT)
        run("layer.newAdjustmentLayer.curves", points=[[0, 0], [128, 192], [255, 255]])
        composite, pairs, info = self.observe()
        self.assertEqual(pairs[info["pixel"]["label"]][0], self.expected)
        diff = ImageChops.difference(composite, self.baseline)
        self.assertEqual(diff.getbbox(alpha_only=False), BOX)
        self.assertGreater(composite.getpixel((126, 125))[0], self.baseline.getpixel((126, 125))[0])
        run("select.rect", x=60, y=45, width=370, height=138, feather=6)
        _, pairs, _ = self.observe()
        raw = pairs["selection"][0]
        self.assertTrue(0 < raw.getpixel((60, 110)) < raw.getpixel((70, 110)) < 255)
        run("layer.newAdjustmentLayer.curves", points=[[0, 0], [128, 64], [255, 255]])
        changed, pairs, _ = self.observe()
        self.assertTrue(any(im == raw for key, (im, _) in pairs.items() if key.startswith("mask-")))
        self.assertEqual(changed.crop((0, 0, 20, 20)), composite.crop((0, 0, 20, 20)))
        self.assertLess(changed.getpixel((70, 110))[0], changed.getpixel((60, 110))[0])

    def test_smart_filter_mask_changes_coverage_not_source(self):
        run = self.engine.execute
        run("layer.smartObjects.convertToSmartObject")
        run("select.rect", **RECT)
        run("filter.blur.gaussianBlur", radius=4)
        masked, pairs, info = self.observe()
        label = info["smart_filter"]["label"]
        self.assertEqual(pairs[label][0], self.expected)
        self.assertEqual(masked.crop((0, 0, 515, 103)), self.baseline.crop((0, 0, 515, 103)))
        self.assertNotEqual(masked.crop(BOX), self.baseline.crop(BOX))
        run("layer.smartFilter.disableFilterMask", enabled=False)
        unmasked, pairs, info = self.observe()
        self.assertFalse(info["smart_filter"]["enabled"])
        self.assertEqual(pairs[label][0], self.expected)
        self.assertNotEqual(unmasked.crop((0, 0, 515, 103)), masked.crop((0, 0, 515, 103)))
        run("layer.smartFilter.deleteFilterMask")
        self.assertNotIn(label, self.observe()[1])

    def test_proxy_is_labeled_and_regions_are_native(self):
        e = self.engine
        e.execute("select.rect", **RECT)
        state = e.call("doc.inspect")
        proxy = pixels(e.render(256))
        e.call("doc.save", path="region.pcraft")
        path = e.dst / "region.pcraft"
        self.assertEqual(max(proxy.size), 256)
        info = []
        with self.assertRaises(ValueError):
            list(planes(path, state, proxy))
        label, block, _ = list(planes(path, state, proxy, info, allow_proxy=True))[0]
        self.assertEqual(info[0]["bounds_xywh"], [120, 103, 223, 160])
        self.assertEqual(info[0]["document_size"], list(SIZE))
        self.assertEqual(info[0]["render_size"], list(proxy.size))
        self.assertTrue(info[0]["proxy"])
        self.assertEqual(gray(block), self.expected.resize(proxy.size, Image.Resampling.NEAREST))
        for x, y, w, h in [(0, 0, 132, 114), (200, 220, 192, 51), (501, 260, 14, 11)]:
            crop = mask_native_region(path, state, label, x, y, w, h)
            self.assertEqual(gray(crop), self.expected.crop((x, y, x+w, y+h)))
        for xywh in [(True, 0, 1, 1), (0, 0, 2049, 1), (-1, 0, 12, 3), (10, 50, 510, 42)]:
            with self.assertRaises(ValueError):
                mask_native_region(path, state, label, *xywh)
        with self.assertRaises(ValueError):
            mask_native_region(path, state, "missing", 0, 0, 1, 1)

    def test_vector_path_not_synthetic_raster(self):
        self.engine.execute("layer.vectorMask.add", path={
            "subpaths": [{"knots": [[64, 64], [192, 64], [192, 198], [64, 198]]}]})
        composite, pairs, info = self.observe()
        self.assertEqual(pairs, {})
        self.assertEqual(info["vector"]["representation"], "native_vector_path")
        self.assertEqual(info["vector"]["path"]["subpaths"][0]["knots"][2]["anchor"],
                         {"x": 192, "y": 198})
        self.assertEqual(composite.getpixel((16, 16))[3], 0)
        self.assertEqual(composite.getpixel((127, 127))[3], 255)
        self.engine.execute("layer.vectorMask.edit", invert=True)
        inv, _, info = self.observe()
        self.assertTrue(info["vector"]["path"]["inverted"])
        self.assertEqual(inv.getpixel((16, 16))[3], 255)
        self.assertEqual(inv.getpixel((127, 127))[3], 0)


if __name__ == "__main__":
    unittest.main()
