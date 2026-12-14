"""Synthetic retouch checks; no user input, GUI, or substitute editing engine."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest

from PIL import Image, ImageChops

from engine import Session, pixels
from retouch import CLONE, HEAL, SPOT, parameters
from stdio import Rejected


CLI = os.environ.get("PHOTOCRAFT_CLI")
LAYER = dict(id=3, kind="Pixel", visible=True, opacity=1, fill=1)
STATE = dict(mode="Rgb", depth=8, width=128, height=96, layers=[LAYER, {"id": 2}],
             activeLayer=3, selectedLayers=[3])
POINTS = [[86, 48, 1], [95, 48, .65]]
STROKE = dict(target="pixels", points=POINTS, size=18, hardness=100)
SAMPLED = dict(STROKE, source=[32, 48])
SPOTS = ("proximityMatch", "contentAware", "createTexture")


class RetouchValidation(unittest.TestCase):
    def test_binding_units_and_pressure(self):
        for kind in (CLONE, HEAL):
            result = parameters(kind, SAMPLED, STATE, LAYER)
            self.assertEqual(result["layer"], 3)
            self.assertEqual(result["opacity"], 100)
            self.assertEqual(result["sampleLayer"], "current")
            self.assertEqual(result["points"], POINTS)
            self.assertNotIn("layer", SAMPLED)
            soft = dict(SAMPLED, opacity=1, hardness=0, flow=1, spacing=1, size=1)
            self.assertEqual(parameters(kind, soft, STATE, LAYER)["spacing"], 1)
        for method in SPOTS:
            args = parameters(SPOT, dict(STROKE, type=method), STATE, LAYER)
            self.assertIs(args["sampleAllLayers"], False)

    def test_invalid_targets_and_geometry(self):
        for layer in (dict(LAYER, kind="Smart Object"), dict(LAYER, id=4),
                      dict(LAYER, visible=False), dict(LAYER, opacity=0)):
            with self.assertRaises(Rejected):
                parameters(CLONE, SAMPLED, STATE, layer)
        for state in (dict(STATE, layers=[LAYER]), dict(STATE, selectedLayers=[3, 2]),
                      dict(STATE, depth=16), dict(STATE, mode="Lab"), dict(STATE, quickMask=True)):
            with self.assertRaises(Rejected):
                parameters(HEAL, SAMPLED, state, LAYER)
        for patch in [
            dict(layer=2), dict(offset=[5, 6]), dict(target="mask"), dict(wrap=True),
            dict(source=[86, 48]), dict(source=[109, 48]),  # next point runs off the right
            dict(source=[0, 0]), dict(source=[32]), dict(source=[True, 48]),
            dict(sampleLayer="all"), dict(size=False), dict(size=257),
            dict(flow=101), dict(opacity=0), dict(hardness=-1), dict(spacing=float("nan")),
            dict(points=[[80, 48, 0]]), dict(points=[[80, 48, 1.01]]),
            dict(points=[[float("inf"), 48, 1]]), dict(points=[[86, 48]]),
            dict(points=[]), dict(points=POINTS * 257), dict(points=POINTS * 240),
        ]:
            with self.subTest(patch=tuple(patch)), self.assertRaises(Rejected):
                parameters(CLONE, dict(SAMPLED, **patch), STATE, LAYER)
        for p in (dict(STROKE, type="unverified"), dict(SAMPLED, type="proximityMatch"),
                  dict(STROKE, type="proximityMatch", sampleAllLayers=True)):
            with self.assertRaises(Rejected):
                parameters(SPOT, p, STATE, LAYER)


@unittest.skipUnless(CLI, "set PHOTOCRAFT_CLI to the pinned binary")
class NativeRetouch(unittest.TestCase):
    def setUp(self):
        self.root = self.enterContext(tempfile.TemporaryDirectory())
        self.s = self.enterContext(Session(CLI, self.root, "serve"))
        self.src = self.s.src / "pattern.png"
        image = Image.new("RGB", (128, 96))
        image.putdata([(255, 0, 0) if 82 <= x <= 90 and 44 <= y <= 52
                       else (94 + ((x // 4 + y // 4) % 2) * 34, 110 + x // 4, 132 + y // 3)
                       for y in range(96) for x in range(128)])
        image.save(self.src)
        self.digest = hashlib.sha256(self.src.read_bytes()).digest()

    def tearDown(self):
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).digest(), self.digest)

    def test_five_modes_preserve_outside_selection(self):
        s = self.s
        s.call("doc.open", path=self.src.name)
        s.execute("layer.duplicate")
        s.execute("select.rect", x=84, y=40, width=12, height=16, antiAlias=False)
        before = pixels(s.render())
        fixture = [(CLONE, SAMPLED), (HEAL, SAMPLED)]
        fixture.extend((SPOT, dict(STROKE, type=method)) for method in SPOTS)
        for kind, p in fixture:
            with self.subTest(kind=kind, method=p.get("type")):
                state = s.call("doc.inspect")
                args = parameters(kind, p, state, state["layers"][0])
                result = s.execute(kind, **args)
                self.assertIn("damage", result)
                if kind != SPOT:
                    self.assertEqual(result["offset"], [-54, 0])
                next_state = s.call("doc.inspect")
                self.assertGreater(next_state["revision"], state["revision"])
                self.assertEqual(next_state["activeLayer"], state["activeLayer"])
                self.assertEqual(next_state["selectionBounds"], [84, 40, 12, 16])
                after = pixels(s.render())
                cx = after.getpixel((86, 48))
                self.assertNotEqual(cx, before.getpixel((86, 48)))
                if kind == CLONE:
                    self.assertEqual(cx, before.getpixel((32, 48)))
                elif kind == HEAL:
                    self.assertNotEqual(cx, before.getpixel((32, 48)))
                box = ImageChops.difference(before, after).getbbox(alpha_only=False)
                self.assertTrue(box and box[0] >= 84 and box[1] >= 40 and box[2] <= 96 and box[3] <= 56)
                # Move back by observed history, not by an assumed number of commands.
                while next_state["history"] != state["history"]:
                    history = next_state["history"]
                    self.assertTrue(next_state["canUndo"] and history[:len(state["history"])] == state["history"])
                    s.execute("edit.undo")
                    next_state = s.call("doc.inspect")
                    self.assertLess(len(next_state["history"]), len(history))
                self.assertEqual(before.tobytes(), pixels(s.render()).tobytes())

    def test_editor_guard_and_persistent_base(self):
        from editor import Editor
        with tempfile.TemporaryDirectory() as d, Session(CLI, d, "serve") as engine:
            editor = Editor(engine, self.src)
            baseline = editor.call("inspect_document", {})["content"]
            original = pixels(baseline[1])
            current = json.loads(baseline[0]["text"])

            def make(request, cmd, params):
                return dict({k: current[k] for k in ("document", "revision", "layer")},
                            command=cmd, params=params, request=request)

            with self.assertRaises(Rejected):
                editor.call("edit_and_observe", make("base", CLONE, SAMPLED))
            copy = editor.call("edit_and_observe", make("copy", "layer.duplicate", {}))
            current = json.loads(copy["content"][0]["text"])
            stroke = make("stamp", CLONE, SAMPLED)
            result = editor.call("edit_and_observe", stroke)["content"]
            self.assertEqual(result, editor.call("edit_and_observe", stroke)["content"])
            frame = pixels(result[1])
            self.assertEqual(frame.getpixel((86, 48)), original.getpixel((32, 48)))
            self.assertNotEqual(frame.tobytes(), original.tobytes())
            saved = json.loads(result[0]["text"])
            shutil.copyfile(engine.dst / saved["project"], self.s.src / "proof.pcraft")
            self.s.call("doc.open", path="proof.pcraft")
            self.assertEqual(pixels(self.s.render()).tobytes(), frame.tobytes())
            self.s.execute("layer.hideLayers", layer=saved["layer"])
            self.assertEqual(pixels(self.s.render()).tobytes(), original.tobytes())


    def test_clone_pressure_and_controls_change_real_pixels(self):
        s = self.s
        s.call("doc.open", path=self.src.name)
        s.execute("layer.duplicate")
        initial = s.call("doc.inspect")
        original = pixels(s.render())
        reference = None
        for patch in [{}, {"points": [[86, 48, .25], [105, 48, .25]]},
                      {"hardness": 20}, {"flow": 20}, {"opacity": 20},
                      {"size": 12}, {"spacing": 95}]:
            p = {**SAMPLED, "points": [[86, 48, 1], [105, 48, 1]], **patch}
            s.execute(CLONE, **parameters(CLONE, p, initial, initial["layers"][0]))
            frame = pixels(s.render())
            self.assertNotEqual(frame.tobytes(), original.tobytes())
            if reference is None:
                reference = frame
            else:
                self.assertNotEqual(frame.tobytes(), reference.tobytes(), patch)
            after = s.call("doc.inspect")
            self.assertEqual(after["history"][:-1], initial["history"])
            self.assertTrue(after["canUndo"])
            s.execute("edit.undo")
            self.assertEqual(pixels(s.render()).tobytes(), original.tobytes())
