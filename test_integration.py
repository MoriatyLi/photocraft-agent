"""End-to-end acceptance against the pinned local engine, synthetic inputs only."""
import json
import os
import tempfile
import unittest

from PIL import ImageChops

from editor import Editor, Rejected, RECT, CURVES, SMART, BLUR, RAW, UPDATE
from engine import Session, pixels
from probe import Probe
from verify import classify


CLI = os.environ.get("PHOTOCRAFT_CLI")


def result(body):
    note, *frames = body["content"]
    return json.loads(note["text"]), frames


@unittest.skipUnless(CLI, "set PHOTOCRAFT_CLI to the pinned binary")
class RealEngine(unittest.TestCase):
    def test_official_mcp_rounds_and_restoration_machine_oracle(self):
        with tempfile.TemporaryDirectory() as root, Session(CLI, root) as session:
            probe = Probe(session)
            self.assertEqual(probe.count, 918)
            for i in range(1, 4):
                a, b = probe.next()
                grade, restored = probe.answer(i, *classify(pixels(a), pixels(b)))
                self.assertTrue(grade["correct"] and grade["restored"])
                self.assertEqual(pixels(a).tobytes(), pixels(restored).tobytes())

    def test_editor_write_guard_and_real_observations(self):
        with tempfile.TemporaryDirectory() as root, Session(CLI, root, "serve") as engine:
            editor = Editor(engine)
            current, initial = result(editor.call("inspect_document", {}))
            baseline = pixels(initial[0])
            serial = 0

            def edit(command, params, overrides=None):
                nonlocal serial
                serial += 1
                args = {k: current[k] for k in ("document", "layer", "revision")}
                args.update(command=command, params=params, request=f"t-{serial}")
                args.update(overrides or {})
                return args, result(editor.call("edit_and_observe", args))

            for bad in [{"document": "alien"}, {"layer": -3}, {"revision": -1}]:
                with self.assertRaises(Rejected):
                    edit(RECT, {"x": 0, "y": 0, "width": 32, "height": 32}, bad)
            commands, _ = result(editor.call("search_commands", {"query": "gaussian"}))
            self.assertGreater(commands["total"], 0)
            req, (current, frames) = edit(RECT, {"x": 9, "y": 11, "width": 55, "height": 65})
            self.assertEqual(len(frames), 3)
            self.assertEqual(result(editor.call("edit_and_observe", req))[0]["revision"], current["revision"])
            with self.assertRaises(Rejected):
                editor.call("edit_and_observe", dict(req, params={"x": 1}))
            _, (current, frames) = edit(CURVES, {"points": [[0, 17], [128, 155], [255, 234]]})
            self.assertIn("selection", current["frames"])
            after = pixels(frames[0])
            self.assertEqual(ImageChops.difference(baseline, after).getbbox(alpha_only=False),
                             (9, 11, 64, 76))
            identity = {k: current[k] for k in ("document", "revision")}
            obs, [crop] = result(editor.call("inspect_region", dict(identity, x=9, y=11, width=55, height=65)))
            self.assertEqual(obs["revision"], current["revision"])
            self.assertEqual(pixels(crop).tobytes(), after.crop((9, 11, 64, 76)).tobytes())
            self.assertEqual(result(editor.call("analyze_image", identity))[0]["revision"], current["revision"])
            self.assertEqual(result(editor.call("compare_last_edit", identity))[0]["revision"], current["revision"])
            repeated, _ = result(editor.call("inspect_document", {}))
            self.assertEqual(repeated["revision"], current["revision"])
            self.assertEqual(result(editor.call("compare_last_edit", identity))[0]["revision"], current["revision"])
            with self.assertRaises(Rejected):
                editor.call("inspect_region", dict(identity, x=250, y=0, width=55, height=1))

    def test_save_failure_does_not_repeat_native_write(self):
        with tempfile.TemporaryDirectory() as root, Session(CLI, root, "serve") as engine:
            editor = Editor(engine)
            state, _ = result(editor.call("inspect_document", {}))
            args = {**{k: state[k] for k in ("document", "layer", "revision")}, "request": "write-1",
                    "command": RECT, "params": {"x": 0, "y": 0, "width": 32, "height": 32}}
            render = engine.render
            def unavailable():
                raise RuntimeError("injected preview failure")
            engine.render = unavailable
            with self.assertRaisesRegex(RuntimeError, "injected"):
                editor.call("edit_and_observe", args)
            with self.assertRaisesRegex(Rejected, "Inspect"):
                editor.call("edit_and_observe", {**args, "request": "write-2"})
            engine.render = render
            observed, _ = result(editor.call("inspect_document", {}))
            self.assertGreater(observed["revision"], state["revision"])
            with self.assertRaisesRegex(Rejected, "Already attempted"):
                editor.call("edit_and_observe", args)
            engine.call("doc.close", index=0, discard=True)
            from probe import sample
            sample(engine.src / "replacement.png")
            engine.call("doc.open", path="replacement.png")
            with self.assertRaisesRegex(Rejected, "identity changed"):
                editor.call("inspect_document", {})

    def test_brush_supports_native_pressure_and_explicit_pixel_mask(self):
        with tempfile.TemporaryDirectory() as root, Session(CLI, root, "serve") as engine:
            editor = Editor(engine)
            state, frames = result(editor.call("inspect_document", {}))
            seq = 0
            def perform(command, params):
                nonlocal state, seq
                seq += 1
                args = dict({k: state[k] for k in ("document","revision","layer")},
                            command=command,params=params,request=str(seq))
                state, frames = result(editor.call("edit_and_observe",args))
                return frames
            opts = {"target":"pixels","points":[[20,30,.2],[95,30,.2]],
                    "size":28,"hardness":.8,"flow":.74,"color":"#362e1d"}
            baseline=pixels(frames[0])
            with self.assertRaises(Rejected):
                perform("paint.stroke",dict(opts,points=[[20,30,1],[9999,40,1]]))
            light=pixels(perform("paint.stroke",opts)[0])
            heavy=pixels(perform("paint.stroke",dict(opts,points=[[20,90,1],[95,90,1]]))[0])
            light_box=ImageChops.difference(baseline,light).getbbox(alpha_only=False)
            heavy_box=ImageChops.difference(light,heavy).getbbox(alpha_only=False)
            self.assertGreater(heavy_box[3]-heavy_box[1],light_box[3]-light_box[1])
            perform("layer.layerMask.revealAll",{})
            masker=perform("paint.stroke",dict(opts,target="mask",color="#000000",
                         points=[[28,140,1],[86,140,1]]))
            i=next(i for i,v in enumerate(state["frames"]) if v.startswith("mask-"))
            gray=pixels(masker[i])
            self.assertLess(gray.getpixel((55,140))[0],255)
            self.assertEqual(gray.getpixel((180,180))[0],255)

    def test_smart_filter_and_mask_workflows(self):
        with tempfile.TemporaryDirectory() as root, Session(CLI, root, "serve") as engine:
            editor = Editor(engine)
            state, frames = result(editor.call("inspect_document", {}))
            commands = [
                (RECT, {"x": 4, "y": 4, "width": 40, "height": 50}),
                ("select.modify.expand", {"radius": 3}),
                ("select.modify.contract", {"radius": 3}),
                ("select.modify.feather", {"radius": 1.0}),
                ("select.inverse", {}),
                ("layer.layerMask.revealSelection", {}),
                ("layer.layerMask.edit", {"density": 77, "feather": 1.0}),
                ("layer.layerMask.enabled", {}),
                ("layer.layerMask.delete", {}),
                (SMART, {}), (BLUR, {"radius": 3.0}), (RAW, {"exposure": 0.3, "temperature": 24, "highlights": -37}),
                (UPDATE, {"index": 0, "radius": 5.0}),
                ("layer.smartFilter.move", {"index": 0, "to": 1}),
                (UPDATE, {"index": 0, "noiseLuminance": 36, "sharpenAmount": 40}),
            ]
            for i, (command, params) in enumerate(commands):
                with self.subTest(command=command):
                    prev = state["revision"]
                    state, frames = result(editor.call("edit_and_observe", dict(
                        {k: state[k] for k in ("document", "layer", "revision")},
                        request=str(i), command=command, params=params)))
                    self.assertEqual(pixels(frames[0]).size, (256, 256))
                    self.assertGreater(state["revision"], prev)
            self.assertTrue(any(layer["kind"] == "Smart Object" and len(layer["smartFilters"]) == 2
                                for layer in state["layers"]))
