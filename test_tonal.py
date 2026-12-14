"""Validation and native synthetic-image acceptance for tonal adjustments."""
import hashlib
import os
import shutil
import tempfile
import unittest

from PIL import Image, ImageChops

import tonal
from engine import Session, pixels
from stdio import Rejected

CLI = os.environ.get("PHOTOCRAFT_CLI")
NEW = tonal.NEW
STATE = dict(mode="Rgb", depth=8, activeLayer=2, selectedLayers=[2], width=64, height=48)
PIXEL = dict(id=2, kind="Pixel")


class Validation(unittest.TestCase):
    def test_valid_and_invalid_boundaries(self):
        for kind, ranges in tonal.FIELDS.items():
            if kind == "curves":
                continue
            for key, (low, high) in ranges.items():
                with self.subTest(kind=kind, field=key):
                    base = {"filter": "warming85"} if kind == "photoFilter" else {}
                    for value in (low, high):
                        p = {**base, key: value}
                        self.assertEqual(tonal.parameters(NEW + kind, p, STATE, PIXEL), p)
                    for value in (low - .001, high + .001, False, "1", None, float("nan"), float("inf")):
                        with self.assertRaises(Rejected):
                            tonal.parameters(NEW + kind, {**base, key: value}, STATE, PIXEL)

    def test_no_implicit_parameter_changes_or_redirection(self):
        for kind, p in [
            ("levels", {"inBlack": 127, "inWhite": 128}),  # silently clamped by the engine
            ("levels", {"red": {"bad": 48}}),
            ("levels", {"red": {}}),
            ("levels", {"eyedropper": {"point": "gray", "at": [64, 0]}}),
            ("levels", {"eyedropper": {"point": "gray", "at": [2, 2], "size": 2}}),
            ("exposure", {"path": "work", "exposure": 2}),
            ("brightnessContrast", {"legacy": 1}),
            ("vibrance", {}),
            ("colorBalance", {"midtones": [1, 2]}),
            ("colorBalance", {"highlights": [0, True, 0]}),
            ("colorBalance", {"preserveLuminosity": "true"}),
            ("photoFilter", {"filter": "unsupported"}),
            ("photoFilter", {"filter": "warming85", "color": "#111111"}),
            ("photoFilter", {"color": "808080"}),
            ("hueSaturation", {"colorize": True, "reds": {"lightness": 5}}),
            ("hueSaturation", {"colorize": True, "hue": -1}),
            ("hueSaturation", {"hue": 180.1}),
            ("hueSaturation", {"blues": {"range": [0, 10, 20, 30]}}),
        ]:
            with self.subTest(kind=kind, p=p), self.assertRaises(Rejected):
                tonal.parameters(NEW + kind, p, STATE, PIXEL)
        for state in (dict(STATE, selectedLayers=[2, 3]), dict(STATE, activeLayer=99),
                      dict(STATE, depth=16), dict(STATE, mode="Cmyk")):
            with self.assertRaises(Rejected):
                tonal.parameters(NEW + "levels", {"gamma": 2}, state, PIXEL)
        with self.assertRaises(Rejected):
            tonal.parameters(tonal.UPDATE, {"gamma": 2}, STATE, PIXEL)
        layer = dict(id=2, kind="Adjustment", adjustment={"kind": "levels", "params": {
            "inWhite": 110, "red": {"inBlack": 34}}})
        for p in ({"inBlack": 109}, {"red": {"inWhite": 35}}, {"layer": 3, "gamma": 2}):
            with self.assertRaises(Rejected):
                tonal.parameters(tonal.UPDATE, p, STATE, layer)
        layer["adjustment"]["kind"] = "curves"
        for pts in ([[0, 1], [0, 4]], [[1, False], [5, 7]], [[1, 3]]):
            with self.assertRaises(Rejected):
                tonal.parameters(tonal.UPDATE, {"points": pts}, STATE, layer)


def _active(state):
    return next(l for l in state["layers"] if l["id"] == state["activeLayer"])


def _edit(s, cmd, params):
    before = s.call("doc.inspect")
    args = tonal.parameters(cmd, params, before, _active(before))
    s.execute(cmd, **args)
    after = s.call("doc.inspect")
    if after["revision"] <= before["revision"]:
        raise AssertionError("No revision change")
    return _active(after), pixels(s.render())


@unittest.skipUnless(CLI, "set PHOTOCRAFT_CLI to the pinned binary")
class NativeTonal(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.session = self.enterContext(Session(CLI, self.folder, "serve"))
        self.src = self.session.src / "sample.png"
        image = Image.new("RGB", (64, 48))
        image.putdata([(x * 4, y * 5, 107) for y in range(48) for x in range(64)])
        image.save(self.src)
        self.digest = hashlib.sha256(self.src.read_bytes()).digest()
        self.session.call("doc.open", path=self.src.name)
        self.baseline = pixels(self.session.render())

    def tearDown(self):
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).digest(), self.digest)

    def test_seven_layers_edit_save_reopen_and_protection(self):
        s = self.session
        s.execute("select.rect", x=8, y=5, width=48, height=37, antiAlias=False)
        for k, create, update in [
            ("levels", {"inBlack": 5, "red": {"gamma": 1.1}}, {"inWhite": 221}),
            ("exposure", {"exposure": .3}, {"offset": -.02}),
            ("vibrance", {"vibrance": 50}, {"saturation": -23}),
            ("brightnessContrast", {"brightness": 18}, {"contrast": 32}),
            ("hueSaturation", {"reds": {"hue": 16}}, {"saturation": -20}),
            ("colorBalance", {"shadows": [25, -10, 5]}, {"midtones": [10, 2, -20]}),
            ("photoFilter", {"filter": "warming85", "density": 30}, {"density": 54}),
        ]:
            with self.subTest(kind=k):
                previous = pixels(s.render())
                created, frame = _edit(s, NEW + k, create)
                self.assertTrue(created["hasMask"])
                self.assertEqual(created["adjustment"]["kind"], k)
                self.assertNotEqual(previous.tobytes(), frame.tobytes())
                edited, changed = _edit(s, tonal.UPDATE, update)
                self.assertEqual(created["id"], edited["id"])
                self.assertNotEqual(frame.tobytes(), changed.tobytes())
                bounds = ImageChops.difference(self.baseline, changed).getbbox(alpha_only=False)
                self.assertIsNotNone(bounds)
                self.assertTrue(bounds[0] >= 8 and bounds[1] >= 5 and bounds[2] <= 56 and bounds[3] <= 42)
        state = s.call("doc.inspect")
        self.assertEqual(len(state["layers"]), 8)
        s.call("doc.save", path="test.pcraft")
        with tempfile.TemporaryDirectory() as d, Session(CLI, d, "serve") as replay:
            shutil.copyfile(s.dst / "test.pcraft", replay.src / "test.pcraft")
            replay.call("doc.open", path="test.pcraft")
            self.assertEqual(replay.call("doc.inspect")["layers"], state["layers"])
            self.assertEqual(pixels(replay.render()).tobytes(), changed.tobytes())
            _, once_more = _edit(replay, tonal.UPDATE, {"density": 18})
            self.assertNotEqual(changed.tobytes(), once_more.tobytes())

    def test_gray_point_and_curve_patch(self):
        s = self.session
        point = {"point": "gray", "at": [32, 22], "size": 3}
        _, frame = _edit(s, NEW + "levels", {"eyedropper": point})
        self.assertNotEqual(self.baseline.tobytes(), frame.tobytes())
        r, g, b, _ = frame.getpixel((32, 22))
        self.assertLessEqual(max(r, g, b) - min(r, g, b), 1)
        s.execute(NEW + "curves", points=[[0, 0], [255, 255]], blue=[[0, 5], [255, 255]])
        first = pixels(s.render())
        points = [[0, 0], [128, 168], [255, 255]]
        adj, second = _edit(s, tonal.UPDATE, {"points": points})
        self.assertNotEqual(first.tobytes(), second.tobytes())
        self.assertEqual(adj["adjustment"]["params"]["points"], points)
        self.assertEqual(adj["adjustment"]["params"]["blue"], [[0, 5], [255, 255]])

    def test_warming_and_cooling_presets(self):
        s = self.session
        colors = set()
        for preset in tonal.FILTERS:
            layer, frame = _edit(s, NEW + "photoFilter", {"filter": preset, "density": 45})
            colors.add(layer["adjustment"]["params"]["color"])
            self.assertNotEqual(frame.tobytes(), self.baseline.tobytes())
            s.execute("edit.undo")
            self.assertEqual(pixels(s.render()).tobytes(), self.baseline.tobytes())
        self.assertEqual(len(colors), len(tonal.FILTERS))

    def test_editor_round_trip_and_wrong_target(self):
        from editor import Editor
        import json

        with tempfile.TemporaryDirectory() as d, Session(CLI, d, "serve") as engine:
            editor = Editor(engine, self.src)
            current = editor.call("inspect_document", {})["content"]
            for index, (cmd, params) in enumerate([
                (NEW + "exposure", {"exposure": .45, "gamma": 1.08}),
                (tonal.UPDATE, {"exposure": -.5}),
            ]):
                note = json.loads(current[0]["text"])
                args = {k: note[k] for k in ("document", "layer", "revision")}
                args.update(request=str(index), command=cmd, params=params)
                if index:
                    with self.assertRaises(Rejected):
                        editor.call("edit_and_observe", {**args, "params": {**params, "layer": 99}})
                    self.assertEqual(editor.state()["revision"], note["revision"])
                next_frame = editor.call("edit_and_observe", args)["content"]
                self.assertNotEqual(pixels(current[1]).tobytes(), pixels(next_frame[1]).tobytes())
                self.assertEqual(editor.call("edit_and_observe", args)["content"], next_frame)
                current = next_frame
            adj = _active(editor.state())["adjustment"]["params"]
            self.assertAlmostEqual(adj["gamma"], 1.08, places=5)
            self.assertEqual(adj["exposure"], -.5)
