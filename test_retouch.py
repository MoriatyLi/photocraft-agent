"""Synthetic retouch checks; no user input, GUI, or substitute editing engine."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest

from PIL import Image, ImageChops

from engine import Session, pixels
from retouch import CLONE, HEAL, SPOT, NEW, parameters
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

    def test_blank_top_sampling_with_visible_adjustment(self):
        s = self.s
        s.call("doc.open", path=self.src.name)
        base = pixels(s.render())
        s.execute("layer.newAdjustmentLayer.invert")
        before = pixels(s.render())
        self.assertNotEqual(base.getpixel((32, 48)), before.getpixel((32, 48)))
        prior = s.call("doc.inspect")
        new = parameters(NEW, {}, prior, prior["layers"][0])
        s.execute(NEW, **new)
        self.assertEqual(pixels(s.render()).tobytes(), before.tobytes())
        s.execute("select.rect", x=84, y=40, width=12, height=16, antiAlias=False)
        controls = [(kind, dict(SAMPLED, sampleLayer=source))
                    for kind in (CLONE, HEAL) for source in ("currentAndBelow", "all")]
        controls += [(SPOT, dict(STROKE, type=spot, sampleAllLayers=True)) for spot in SPOTS]
        for kind, settings in controls:
            with self.subTest(kind=kind, settings=settings):
                state = s.call("doc.inspect")
                top = state["layers"][0]
                self.assertEqual(top["bounds"], [0, 0, 0, 0])
                args = parameters(kind, settings, state, top)
                s.execute(kind, **args)
                after = pixels(s.render())
                changed = s.call("doc.inspect")
                self.assertEqual(changed["layers"][1:], state["layers"][1:])
                self.assertNotEqual(changed["layers"][0]["bounds"], [0, 0, 0, 0])
                box = ImageChops.difference(before, after).getbbox(alpha_only=False)
                self.assertTrue(box and box[0] >= 84 and box[1] >= 40 and box[2] <= 96 and box[3] <= 56)
                center = after.getpixel((86, 48))
                self.assertNotEqual(center, before.getpixel((86, 48)))
                if kind == CLONE:
                    self.assertEqual(center, before.getpixel((32, 48)))  # composite, not raw layer
                elif kind == HEAL:
                    self.assertNotEqual(center, before.getpixel((32, 48)))
                self.assertTrue(changed["canUndo"])
                self.assertEqual(changed["history"][:-1], state["history"])
                s.execute("edit.undo")
                self.assertEqual(before.tobytes(), pixels(s.render()).tobytes())

    def test_editor_blank_layer_reopen_hide_and_reject_unsafe_sampling(self):
        from editor import Editor
        with tempfile.TemporaryDirectory() as d, Session(CLI, d, "serve") as engine:
            editor = Editor(engine, self.src)
            baseline = editor.call("inspect_document", {})["content"]
            original = pixels(baseline[1])
            current = json.loads(baseline[0]["text"])

            def edit(request, cmd, params):
                nonlocal current
                args = dict({k: current[k] for k in ("document", "revision", "layer")},
                            command=cmd, params=params, request=request)
                result = editor.call("edit_and_observe", args)["content"]
                current = json.loads(result[0]["text"])
                return pixels(result[1])

            self.assertEqual(edit("new", NEW, {"name": "Corrections"}).tobytes(), original.tobytes())
            self.assertEqual(current["layers"][0]["name"], "Corrections")
            self.assertEqual(current["layers"][0]["bounds"], [0, 0, 0, 0])
            for bad in [SAMPLED, dict(SAMPLED, sampleLayer="background")]:
                with self.assertRaises(Rejected):
                    edit("bad", CLONE, bad)
                self.assertEqual(editor.state()["revision"], current["revision"])
            stamp = edit("stamp", CLONE, dict(SAMPLED, sampleLayer="currentAndBelow"))
            self.assertEqual(stamp.getpixel((86, 48)), original.getpixel((32, 48)))
            heal = edit("heal", HEAL, dict(SAMPLED, points=[[69, 48, 1]], sampleLayer="all"))
            self.assertNotEqual(heal.tobytes(), stamp.tobytes())
            shutil.copyfile(engine.dst / current["project"], self.s.src / "layers.pcraft")
            self.s.call("doc.open", path="layers.pcraft")
            self.assertEqual(pixels(self.s.render()).tobytes(), heal.tobytes())
            self.s.execute("layer.hideLayers", layer=current["layer"])
            self.assertEqual(pixels(self.s.render()).tobytes(), original.tobytes())


class CrossLayerValidation(unittest.TestCase):
    def test_flat_stack_only_and_no_target_override(self):
        top = dict(LAYER, blend="Normal", bounds=[0, 0, 0, 0])
        base = dict(LAYER, id=2, bounds=[0, 0, 128, 96])
        normal = dict(STATE, layers=[top, base])
        for row in ({"layer": 5}, {"name": "bad\n"}, {"position": "below"}, {"clipToPrevious": True}):
            with self.assertRaises(Rejected):
                parameters(NEW, row, normal, top)
        args = dict(SAMPLED, sampleLayer="all")
        for patch in ({"hasMask": True}, {"hasVectorMask": True}, {"clipped": True},
                      {"blend": "Multiply"}, {"fill": .5}, {"opacity": .9}):
            target = dict(top, **patch)
            with self.assertRaises(Rejected):
                parameters(CLONE, args, dict(STATE, layers=[target, base]), target)
        for rows in ([dict(top, id=9), top, base], [top, dict(base, visible=False)],
                     [top, dict(base, kind="Group")], [top, dict(base, bounds=[0, 0, 0, 0])]):
            with self.assertRaises(Rejected):
                parameters(HEAL, args, dict(STATE, layers=rows), top)
        for invalid in ("true", 1, None):
            with self.assertRaises(Rejected):
                parameters(SPOT, dict(STROKE, type="contentAware", sampleAllLayers=invalid), normal, top)
