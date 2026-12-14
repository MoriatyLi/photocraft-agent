"""Native smart-filter oracle tests. All inputs are disposable synthetic data."""
import base64
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from PIL import Image

from effective_masks import effective_filter_mask_region, effective_mask_region
from engine import EngineError, Session, TransportError, pixels

CLI = os.environ.get("PHOTOCRAFT_CLI") or shutil.which("photocraft-cli")
SIZE = (515, 271)
ENABLE = "layer.smartFilter.disableFilterMask"


@unittest.skipUnless(CLI, "Set PHOTOCRAFT_CLI for smart-filter coverage tests")
class FilterMaskTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.e = Session(CLI, tmp.name, "serve")
        self.addCleanup(self.e.close)
        self.exec = self.e.execute
        # On opaque black, an invert filter returns white; the red channel
        # after actual smart-filter mixing independently measures its weight.
        self.e.call("doc.new", width=SIZE[0], height=SIZE[1], background="black")
        self.exec("layer.smartObjects.convertToSmartObject")

    def create_mask(self, soft=False):
        self.exec("select.rect", x=120, y=103, width=223, height=160,
                  antiAlias=False, feather=5 if soft else 0)
        if soft:
            self.exec("select.inverse")
        self.exec("image.adjustments.invert")

    def snapshot(self):
        self.path = self.e.dst / "current.pcraft"
        self.e.call("doc.save", path=self.path.name)
        self.state = self.e.call("doc.inspect")
        self.layer = self.state["activeLayer"]

    def coverage(self, region=(0, 0, *SIZE)):
        self.snapshot()
        before = hashlib.sha256(self.path.read_bytes()).digest()
        info, block = effective_filter_mask_region(CLI, self.path, self.state,
                                                   self.layer, *region)
        self.assertEqual(self.e.call("doc.inspect"), self.state)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)
        self.assertEqual(info["revision"], self.state["revision"])
        self.assertEqual(info["xywh"], list(region))
        self.assertFalse(info["proxy"])
        self.assertEqual(info["representation"], "isolated_smart_filter_mask_coverage_u8")
        self.assertEqual([m["kind"] for m in info["includes"]], ["smart_filter"])
        with Image.open(io.BytesIO(base64.b64decode(block["data"], validate=True))) as im:
            self.assertEqual(im.mode, "L")
            self.assertEqual(im.size, region[2:])
            return info, im.copy()

    def test_native_mask_control_and_delete(self):
        self.create_mask()
        expected = Image.new("L", SIZE)
        expected.paste(255, (120, 103, 343, 263))
        for enabled in (True, False, True):
            self.exec(ENABLE, enabled=enabled)
            info, weight = self.coverage()
            self.assertEqual(info["mask_enabled"], enabled)
            self.assertEqual(weight, expected if enabled else Image.new("L", SIZE, 255))
            self.assertEqual(weight, pixels(self.e.render()).getchannel("R"))
        self.exec("layer.smartFilter.deleteFilterMask")
        with self.assertRaisesRegex(ValueError, "no smart-filter mask"):
            self.coverage()

    def test_inverted_soft_coverage_is_independent_of_layer_mask_and_stack(self):
        self.create_mask(soft=True)
        reference = pixels(self.e.render()).getchannel("R")
        self.assertTrue(0 < reference.getpixel((120, 150)) < 255)
        self.assertEqual(reference.getpixel((200, 150)), 0)
        region = (93, 82, 280, 179)
        expected = reference.crop((93, 82, 373, 261))
        self.assertEqual(self.coverage(region)[1], expected)
        self.exec("layer.smartFilter.disableSmartFilters", enabled=False)
        info, frame = self.coverage(region)
        self.assertFalse(info["stack_enabled"])
        self.assertEqual(frame, expected)
        self.assertEqual(pixels(self.e.render()).getchannel("R").getextrema(), (0, 0))
        self.exec("layer.smartFilter.disableSmartFilters", enabled=True)
        self.exec("layer.smartFilter.setVisible", index=0, visible=False)
        info, frame = self.coverage(region)
        self.assertEqual(info["visible_filter_count"], 0)
        self.assertEqual(frame, expected)
        self.exec("layer.layerMask.hideAll")
        self.assertEqual(self.coverage(region)[1], expected)
        _, layer_only = effective_mask_region(CLI, self.path, self.state, self.layer, *region)
        self.assertEqual(pixels(layer_only).getchannel("R").getextrema(), (0, 0))

    def test_imported_density_and_ignored_filter_feather(self):
        self.create_mask(soft=True)
        self.snapshot()
        # No filter-mask density/feather setter in the pinned command list.
        # Change only the test fixture, then force native filter recomputation
        # so that stale cache pixels cannot be used as reference evidence.
        with zipfile.ZipFile(self.path) as src, zipfile.ZipFile(self.e.src / "fixture.pcraft", "x") as dst:
            for name in src.namelist():
                data = src.read(name)
                if name == "manifest.json":
                    doc = json.loads(data)
                    mask = doc["document"]["layers"][0]["content"]["filter_mask"]
                    mask.update(density=0.6, feather=10.0)
                    data = json.dumps(doc)
                dst.writestr(name, data)
        self.assertFalse(self.e.call("doc.open", path="fixture.pcraft")["warnings"])
        self.exec(ENABLE, enabled=False)
        self.exec(ENABLE, enabled=True)
        info, weight = self.coverage()
        self.assertEqual(info["includes"][0]["feather_px"], 10)
        self.assertFalse(info["feather_applied"])
        self.assertEqual(info["includes"][0]["density_0_1"], .6)
        self.assertEqual(weight.getextrema(), (102, 255))
        self.assertEqual(weight, pixels(self.e.render()).getchannel("R"))

    def test_reject_inconsistent_stack_and_invalid_region(self):
        self.create_mask()
        self.snapshot()
        for box in [(False, 1, 2, 3), (1, 1, 0, 3), (10, 10, 506, 21)]:
            with self.assertRaises(ValueError):
                effective_filter_mask_region(CLI, self.path, self.state, self.layer, *box)
        self.state["layers"][0]["smartFiltersEnabled"] = False
        with self.assertRaisesRegex(ValueError, "stack and snapshot disagree"):
            effective_filter_mask_region(CLI, self.path, self.state, self.layer, 0, 0, 1, 1)

    def test_only_exact_png_budget_error_allows_export_retry(self):
        self.create_mask()
        expected = pixels(self.e.render()).getchannel("R")
        budget = "automation PNG exceeds 5242880 bytes"
        with patch.object(Session, "render", side_effect=EngineError(budget)):
            info, frame = self.coverage()
        self.assertIn("doc.save PNG", info["source"])
        self.assertEqual(frame, expected)
        for error in (EngineError("unexpected PNG failure"), TransportError(budget)):
            with patch.object(Session, "render", side_effect=error), self.assertRaises(type(error)):
                self.coverage()


if __name__ == "__main__":
    unittest.main()
