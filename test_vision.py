"""Pure observation checks. Set PHOTOCRAFT_CLI to run real headless PNG tests."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from engine import EngineError, Session, pixels
from vision import (
    analyze_engine_regions,
    analyze_image,
    analyze_region,
    compare_regions,
    compare_versions,
    inspect_engine_region,
    inspect_region,
)


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.frame = Image.new("RGBA", (4, 2), (5, 45, 100, 255))
        self.frame.putpixel((0, 1), (255, 0, 101, 51))
        self.frame.putpixel((3, 1), (255, 255, 255, 0))

    def test_exact_region_and_alpha(self):
        before = self.frame.tobytes()
        meta, block = inspect_region(self.frame, 0, 1, 4, 1, document_size=[4, 2])
        self.assertEqual(meta["xywh"], [0, 1, 4, 1])
        self.assertEqual(meta["scale_xy"], [1, 1])
        self.assertFalse(meta["proxy"])
        decoded = pixels(block)
        self.assertEqual(decoded.size, (4, 1))
        self.assertEqual(decoded.tobytes(), before[16:])
        self.assertEqual(self.frame.tobytes(), before)

    def test_invalid_region_and_oversize(self):
        for region in ((-1, 0, 2, 1), (0, -1, 2, 1), (1, 0, 4, 1), (0, 0, 4, 3),
                       (0, 0, 0, 1), (0, 0, 1, -1), (True, 1, 1, 1), (0, 0, 2.0, 1)):
            with self.subTest(region=region), self.assertRaises(ValueError):
                inspect_region(self.frame, *region)
        with patch("vision.MAX_ROI_BYTES", 30), self.assertRaisesRegex(ValueError, "budget"):
            inspect_region(self.frame, 0, 0, 4, 2)
        with self.assertRaisesRegex(ValueError, "tiles"):
            inspect_region(Image.new("RGBA", (1540, 1540)), 0, 0, 1540, 1540)

    def test_stats_ignore_hidden_rgb(self):
        result = analyze_image(self.frame)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["visible_pixels"], 7)
        self.assertEqual(result["transparent_pixels"], 1)
        self.assertEqual(result["opaque_pixels"], 6)
        self.assertEqual(result["histogram"]["A"][51], 1)
        self.assertEqual(result["histogram"]["R"][5], 6)
        self.assertEqual(result["clipping"]["highlight_255"], {"R": 1, "G": 0, "B": 0})
        self.assertEqual(result["clipping"]["shadow_0"], {"R": 0, "G": 1, "B": 0})
        self.assertEqual(result["mean"]["B"], (600 + 101) / 7)
        empty = analyze_image(Image.new("RGBA", (2, 2), (0, 0, 0, 0)))
        self.assertIsNone(empty["mean"]["G"])
        self.assertEqual(sum(empty["histogram"]["R"]), 0)

    def test_proxy_is_explicit(self):
        with self.assertRaisesRegex(ValueError, "proxy"):
            inspect_region(self.frame, 0, 0, 1, 1, document_size=(8, 4))
        self.assertTrue(analyze_image(self.frame, document_size=(8, 4))["proxy"])
        self.assertEqual(compare_versions(self.frame, self.frame,
                                          document_size=[8, 4])["scale_xy"], [0.5, 0.5])

    def test_all_channels_and_protection(self):
        current = self.frame.copy()
        current.putpixel((2, 0), (6, 45, 100, 255))  # opaque color only
        current.putpixel((0, 1), (255, 0, 101, 121))  # alpha only
        current.putpixel((3, 1), (100, 255, 255, 0))  # hidden color only
        protect = Image.new("L", self.frame.size, 0)
        protect.putpixel((2, 0), 1)
        protect.putpixel((3, 0), 255)
        diff = compare_versions(self.frame, current, protected=protect)
        self.assertEqual(diff["changed_xywh"], [0, 0, 4, 2])
        self.assertEqual(diff["changed_pixels"], 3)
        self.assertEqual(diff["max_abs_delta"], 155)
        self.assertEqual(diff["protected_pixels"], 2)
        self.assertEqual(diff["protected_changed_pixels"], 1)
        self.assertIsNone(compare_versions(current, current)["changed_xywh"])

    def test_reject_mismatched_inputs(self):
        for invalid in (Image.new("RGBA", (4, 1)), self.frame.convert("RGB")):
            with self.assertRaises(ValueError):
                compare_versions(self.frame, invalid)
        with self.assertRaises(ValueError):
            compare_versions(self.frame, self.frame, protected=Image.new("L", (8, 3)))

    def test_analyze_region_multi_roi_and_guards(self):
        res = analyze_region(
            self.frame,
            [
                {"label": "top_row", "x": 0, "y": 0, "width": 4, "height": 1},
                {"label": "bottom_row", "x": 0, "y": 1, "width": 4, "height": 1},
                {"x": 3, "y": 1, "width": 1, "height": 1},
            ],
            document_size=[4, 2],
        )
        json.dumps(res, allow_nan=False)
        self.assertFalse(res["proxy"])
        self.assertEqual(len(res["regions"]), 3)
        top, bottom, hidden = res["regions"]
        self.assertEqual(top["label"], "top_row")
        self.assertEqual(top["visible_pixels"], 4)
        self.assertEqual(top["rgb"]["R"]["mean"], 5.0)
        self.assertEqual(top["rgb"]["R"]["near_shadow_le5"], 4)
        self.assertEqual(top["rgb"]["R"]["shadow_0"], 0)
        self.assertEqual(top["luma"]["p95_p05_span"], 0)
        self.assertEqual(bottom["visible_pixels"], 3)
        self.assertEqual(bottom["transparent_pixels"], 1)
        self.assertEqual(bottom["rgb"]["R"]["highlight_255"], 1)
        self.assertEqual(bottom["rgb"]["G"]["shadow_0"], 1)
        self.assertEqual(bottom["rgb"]["G"]["p50"], 45)
        self.assertEqual(hidden["visible_pixels"], 0)
        self.assertIsNone(hidden["luma"]["mean"])
        self.assertIsNone(hidden["luma"]["p95_p05_span"])
        with self.assertRaisesRegex(ValueError, "proxy"):
            analyze_region(self.frame, [{"x": 0, "y": 0, "width": 1, "height": 1}], document_size=(8, 4))
        for bad in (
            [],
            [{"x": 0, "y": 0, "width": 1, "height": 1}] * 9,
            [{"x": 0, "y": 0, "width": 1, "height": 1, "extra": 1}],
            [{"x": 0, "y": 0, "width": 1, "height": 1, "label": "   "}],
            [{"x": -1, "y": 0, "width": 1, "height": 1}],
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                analyze_region(self.frame, bad)

    def test_compare_regions_crop_and_protected(self):
        after = self.frame.copy()
        after.putpixel((0, 0), (20, 45, 100, 255))
        detail, frames = compare_regions(
            self.frame,
            after,
            document_size=[4, 2],
            region={"x": 0, "y": 0, "width": 2, "height": 2},
            protected_regions=[
                {"label": "edited", "x": 0, "y": 0, "width": 2, "height": 1},
                {"label": "untouched", "x": 2, "y": 0, "width": 2, "height": 1},
            ],
        )
        self.assertEqual(len(frames), 2)
        self.assertEqual(detail["region"]["xywh"], [0, 0, 2, 2])
        self.assertEqual(detail["region"]["changed_pixels"], 1)
        self.assertEqual(detail["region"]["max_abs_delta"], 15)
        self.assertFalse(detail["region"]["unchanged"])
        self.assertEqual(pixels(frames[0]).getpixel((0, 0)), (5, 45, 100, 255))
        self.assertEqual(pixels(frames[1]).getpixel((0, 0)), (20, 45, 100, 255))
        edited, untouched = detail["protected_regions"]
        self.assertEqual(edited["label"], "edited")
        self.assertEqual(edited["changed_pixels"], 1)
        self.assertFalse(edited["unchanged"])
        self.assertEqual(untouched["label"], "untouched")
        self.assertEqual(untouched["changed_pixels"], 0)
        self.assertTrue(untouched["unchanged"])
        with self.assertRaisesRegex(ValueError, "proxy"):
            compare_regions(self.frame, after, document_size=(8, 4), region={"x": 0, "y": 0, "width": 1, "height": 1})


@unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"), "Set PHOTOCRAFT_CLI for headless tests")
class HeadlessObservationTests(unittest.TestCase):
    def test_engine_edit_and_protected_pixels(self):
        with tempfile.TemporaryDirectory() as root, Session(os.environ["PHOTOCRAFT_CLI"], root,
                                                          "serve") as engine:
            Image.new("RGB", (257, 173), "#26476f").save(engine.src / "input.png")
            engine.call("doc.open", path="input.png")
            original = pixels(engine.render())
            engine.execute("select.rect", x=12, y=22, width=32, height=37, antiAlias=False)
            engine.execute("edit.fill", contents="color", color="#ff0000")
            observed = pixels(engine.render())
            protected = Image.new("L", original.size, 255)
            protected.paste(0, (12, 22, 44, 59))
            diff = compare_versions(original, observed, protected=protected)
            self.assertEqual(diff["changed_xywh"], [12, 22, 32, 37])
            self.assertEqual(diff["changed_pixels"], 32 * 37)
            self.assertEqual(diff["protected_changed_pixels"], 0)
            self.assertEqual(analyze_image(observed)["clipping"]["highlight_255"]["R"], 32 * 37)

    def test_overlimit_1_to_1_exports(self):
        with tempfile.TemporaryDirectory() as root, Session(os.environ["PHOTOCRAFT_CLI"], root,
                                                          "serve") as engine:
            width, height, n = 2304, 1792, 768
            image = Image.new("RGBA", (width, height), (87, 63, 35, 121))
            origins = [(0, 0), (width-n, 0), (0, height-n), (width-n, height-n),
                       ((width-n)//2, (height-n)//2)]
            for i, (x, y) in enumerate(origins):
                image.paste((22*i, 211, 255, 255), (x+2, y+1, x+42, y+16))
            image.save(engine.src / "input.png")
            engine.call("doc.open", path="input.png")
            state = engine.call("doc.inspect")
            with self.assertRaisesRegex(EngineError, "2048"):
                engine.render()
            proxy = pixels(engine.render(1536))
            self.assertTrue(analyze_image(proxy, document_size=image.size)["proxy"])
            engine.call("doc.save", path="reference.png")
            with Image.open(engine.dst / "reference.png") as reference:
                self.assertEqual(reference.size, image.size)
                for x, y in origins:
                    meta, frame = inspect_engine_region(engine, state, x, y, n, n)
                    self.assertEqual(meta["revision"], state["revision"])
                    self.assertEqual(pixels(frame).tobytes(),
                                     reference.crop((x, y, x+n, y+n)).convert("RGBA").tobytes())
            self.assertFalse(list(engine.dst.glob("roi-*.png")))
            save_calls = []
            orig_call = engine.call
            def counting_call(method, **kwargs):
                if method == "doc.save":
                    save_calls.append(kwargs)
                return orig_call(method, **kwargs)
            with patch.object(engine, "call", side_effect=counting_call):
                multi = analyze_engine_regions(
                    engine,
                    state,
                    [
                        {"label": "tl", "x": 0, "y": 0, "width": 64, "height": 64},
                        {"label": "center", "x": (width - n) // 2, "y": (height - n) // 2, "width": 64, "height": 64},
                        {"label": "br", "x": width - 64, "y": height - 64, "width": 64, "height": 64},
                    ],
                )
            self.assertEqual(len(save_calls), 1)
            self.assertFalse(multi["proxy"])
            self.assertEqual(len(multi["regions"]), 3)
            self.assertEqual(multi["regions"][0]["label"], "tl")
            self.assertGreater(multi["regions"][0]["rgb"]["B"]["highlight_255"], 0)
            self.assertFalse(list(engine.dst.glob("roi-*.png")))
            engine.execute("select.rect", x=10, y=8, width=25, height=14)
            with self.assertRaisesRegex(ValueError, "changed"):
                inspect_engine_region(engine, state, 0, 0, n, n)


if __name__ == "__main__":
    unittest.main()
