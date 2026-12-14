"""Live tests: set PHOTOCRAFT_CLI to the pinned PhotoCraft 0.10.0 executable."""
import base64
import hashlib
import io
import os
import shutil
import tempfile
import unittest

from PIL import Image

from effective_masks import effective_mask_region
from engine import Session, pixels

CLI = os.environ.get("PHOTOCRAFT_CLI") or shutil.which("photocraft-cli")


@unittest.skipUnless(CLI, "Set PHOTOCRAFT_CLI to run native mask-probe tests")
class EffectiveMaskTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.e = Session(CLI, tmp.name, "serve")
        self.addCleanup(self.e.close)
        self.run_edit = self.e.execute

    def snapshot(self):
        self.path = self.e.dst / "current.pcraft"
        self.e.call("doc.save", path=self.path.name)
        self.state = self.e.call("doc.inspect")
        self.layer = self.state["activeLayer"]

    def isolated(self, box):
        x, y, w, h = box
        before = hashlib.sha256(self.path.read_bytes()).digest()
        info, block = effective_mask_region(CLI, self.path, self.state, self.layer, *box)
        self.assertEqual(self.e.call("doc.inspect"), self.state)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)
        self.assertFalse(info["proxy"])
        self.assertEqual(info["revision"], self.state["revision"])
        self.assertEqual(info["layer"], self.layer)
        self.assertEqual(info["xywh"], [x, y, w, h])
        with Image.open(io.BytesIO(base64.b64decode(block["data"], validate=True))) as im:
            self.assertEqual(im.mode, "L")
            self.assertEqual(im.size, (w, h))
            return info, im.copy()

    def test_native_pixel_vector_combination_feather_and_disable(self):
        self.e.call("doc.new", width=515, height=271, background="white")
        self.run_edit("select.rect", x=120, y=103, width=223, height=160, antiAlias=False)
        self.run_edit("layer.layerMask.revealSelection")
        self.run_edit("layer.layerMask.edit", density=57, feather=4)
        self.run_edit("layer.vectorMask.add", path={"subpaths": [
            {"knots": [[64, 64], [292, 64], [292, 198], [64, 198]]}]})
        self.run_edit("layer.vectorMask.edit", density=65, feather=3, invert=True)
        for enabled in (True, False):
            if not enabled:
                self.run_edit("layer.vectorMask.enabled", enabled=False)
                self.run_edit("layer.layerMask.enabled", enabled=False)
            self.snapshot()
            # On a single opaque 100%-opacity layer with no effects, rendered
            # document alpha independently provides the same quantity.
            expected = pixels(self.e.render()).getchannel("A")
            info, alpha = self.isolated((0, 0, 515, 271))
            self.assertEqual(len(info["includes"]), 2)
            self.assertEqual(alpha.tobytes(), expected.tobytes())
            self.assertEqual(alpha.getextrema() == (255, 255), not enabled)

    def test_native_mask_does_not_measure_layer_content_or_opacity(self):
        im = Image.new("RGBA", (515, 271), (123, 42, 66, 72))
        im.save(self.e.src / "alpha.png")
        self.e.call("doc.open", path="alpha.png")
        self.run_edit("select.rect", x=120, y=103, width=223, height=160, antiAlias=False)
        self.run_edit("layer.layerMask.revealSelection")
        self.snapshot()
        _, coverage = self.isolated((100, 70, 202, 192))
        self.assertEqual(coverage.getpixel((100, 100)), 255)
        self.assertEqual(coverage.getpixel((0, 0)), 0)
        self.assertEqual(pixels(self.e.render()).getpixel((200, 170))[3], 72)

    def test_native_adjustment_mask_is_not_composite_alpha(self):
        self.e.call("doc.new", width=515, height=271, background="white")
        self.run_edit("select.rect", x=120, y=103, width=223, height=160, antiAlias=False)
        self.run_edit("layer.newAdjustmentLayer.curves", points=[[0, 0], [255, 0]])
        self.snapshot()
        _, coverage = self.isolated((0, 0, 515, 271))
        expected = Image.new("L", coverage.size, 0)
        expected.paste(255, (120, 103, 343, 263))
        self.assertEqual(coverage.tobytes(), expected.tobytes())
        composite = pixels(self.e.render())
        self.assertEqual(composite.getchannel("A").getextrema(), (255, 255))
        self.assertEqual(composite.getpixel((200, 200)), (0, 0, 0, 255))
        self.assertEqual(composite.getpixel((20, 20)), (255, 255, 255, 255))

    def test_export_path_beyond_preview_cap(self):
        self.e.call("doc.new", width=2160, height=283, background="white")
        self.run_edit("layer.vectorMask.add", path={"subpaths": [
            {"knots": [[1870, 8], [2110, 8], [2110, 278], [1870, 278]]}]})
        self.run_edit("layer.vectorMask.edit", density=88, feather=3)
        self.snapshot()
        info, region = self.isolated((1840, 4, 320, 277))
        self.assertIn("doc.save PNG", info["source"])
        self.e.call("doc.save", path="reference.png")
        with Image.open(self.e.dst / "reference.png") as exported:
            expected = exported.crop((1840, 4, 2160, 281)).getchannel("A")
            self.assertEqual(region.tobytes(), expected.tobytes())
        self.assertTrue(0 < region.getpixel((30, 50)) < region.getpixel((100, 50)))

    def test_reject_no_mask_wrong_target_invalid_region(self):
        self.e.call("doc.new", width=515, height=271, background="white")
        self.snapshot()
        with self.assertRaisesRegex(ValueError, "no pixel or vector"):
            effective_mask_region(CLI, self.path, self.state, self.layer, 0, 0, 1, 1)
        self.run_edit("layer.layerMask.hideAll")
        self.snapshot()
        for args in [(True, 0, 0, 1, 1), (self.layer+1, 0, 0, 1, 1),
                     (self.layer, -1, 0, 1, 1), (self.layer, 514, 269, 2, 2)]:
            with self.assertRaises(ValueError):
                effective_mask_region(CLI, self.path, self.state, *args)


if __name__ == "__main__":
    unittest.main()
