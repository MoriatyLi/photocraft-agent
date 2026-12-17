"""Real headless .pcraft regressions. No GUI, external files or API keys."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from editor import Editor, CURVES, SMART, BLUR, UPDATE, RECT
from engine import EngineError, Session, pixels
from stdio import Rejected

CLI = os.environ.get("PHOTOCRAFT_CLI")


def decode(response):
    meta, *images = response["content"]
    return json.loads(meta["text"]), images


@unittest.skipUnless(CLI, "Set PHOTOCRAFT_CLI to a pinned 0.10.0 binary")
class NativeWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        session = Session(CLI, self.root, "serve")
        self.addCleanup(session.close)
        self.editor = Editor(session)
        self.addCleanup(lambda: self.editor.engine.close())
        self.flow = self.editor.workflow
        self.meta, self.images = decode(self.editor.call("inspect_document", {}))
        self.baseline = pixels(self.images[0]).tobytes()
        self.source = self.root / "input" / ("source-" + self.editor.document + ".png")
        self.digest = hashlib.sha256(self.source.read_bytes()).digest()
        self.serial = 0

    def args(self, **extra):
        self.serial += 1
        return dict(document=self.meta["document"], revision=self.meta["revision"],
                    request=f"wf-{self.serial}", **extra)

    def act(self, name, **kwargs):
        args = self.args(**kwargs)
        if name in ("list_checkpoints", "compare_checkpoint"):
            args.pop("request")
        output = self.editor.call(name, args)
        meta, frames = decode(output)
        if frames and name != "compare_checkpoint":
            self.meta, self.images = meta, frames
        return meta

    def edit(self, command, **params):
        args = self.args(layer=self.meta["layer"], command=command, params=params)
        self.meta, self.images = decode(self.editor.call("edit_and_observe", args))

    def test_restore_reopen_and_shape(self):
        self.edit(SMART)
        self.edit(BLUR, radius=2)
        smart = self.act("create_checkpoint")
        smart_pixels = pixels(self.images[0]).tobytes()
        self.edit(UPDATE, index=0, radius=7)
        self.assertNotEqual(smart_pixels, pixels(self.images[0]).tobytes())
        self.edit(RECT, x=12, y=32, width=64, height=86)
        self.edit(CURVES, points=[[0, 16], [128, 162], [255, 222]])
        adjustment = self.act("create_checkpoint")
        layers = self.meta["layers"]
        selection = self.meta["selectionBounds"]
        revision = self.meta["revision"]
        current = self.act("restore_checkpoint", checkpoint=smart["checkpoint"])
        self.assertEqual(current["revision"], revision + 1)
        self.assertEqual(self.editor.state()["native_revision"], 1)
        self.assertEqual(pixels(self.images[0]).tobytes(), smart_pixels)
        self.assertTrue(current["undo_history_reset"])
        self.edit(UPDATE, index=0, radius=5)
        self.assertEqual(self.meta["revision"], revision + 2)
        current = self.act("restore_checkpoint", checkpoint=adjustment["checkpoint"])
        self.assertEqual(current["layers"], layers)
        self.assertEqual(current["selectionBounds"], selection)
        self.assertGreaterEqual(len(self.images), 5)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), self.digest)

    def test_named_forks_and_retry(self):
        self.act("create_branch", branch="style_B")
        self.edit(CURVES, points=[[0, 20], [255, 211]])
        pixels_a = pixels(self.images[0]).tobytes()
        current = self.act("switch_branch", branch="style_B")
        self.assertEqual(pixels(self.images[0]).tobytes(), self.baseline)
        self.assertEqual(current["active_branch"], "style_B")
        self.edit(SMART)
        with self.assertRaises(Rejected):
            self.edit(BLUR, radius=-1)
        self.edit(BLUR, radius=4)
        pixels_b = pixels(self.images[0]).tobytes()
        self.assertNotEqual(pixels_a, pixels_b)
        request = self.args(branch="main")
        reply = self.flow.call(self.editor, "switch_branch", request)
        self.assertEqual(self.flow.call(self.editor, "switch_branch", request), reply)
        self.meta, self.images = decode(reply)
        self.assertEqual(pixels(self.images[0]).tobytes(), pixels_a)
        with self.assertRaises(Rejected):
            self.flow.call(self.editor, "switch_branch", dict(request, request="outdated"))
        with self.assertRaises(Rejected):
            self.act("create_branch", branch="../escape")
        self.act("switch_branch", branch="style_B")
        self.assertEqual(pixels(self.images[0]).tobytes(), pixels_b)
        summary = self.act("list_checkpoints")
        self.assertEqual(summary["active_branch"], "style_B")
        stored = json.loads((self.root / "checkpoints" / "index.json").read_text(encoding="utf8"))
        self.assertEqual(stored["branch_heads"], summary["branch_heads"])
        self.assertEqual(stored["checkpoints"], summary["checkpoints"])
        self.assertNotIn("layers", json.dumps(stored))
        self.assertNotIn(str(self.root), json.dumps(stored))

    def test_restore_failure_preserves_live_document(self):
        snap = self.act("create_checkpoint")
        self.edit(SMART)
        self.edit(BLUR, radius=6)
        old = self.editor.engine
        rev = self.meta["revision"]
        with patch.object(Editor, "observe", side_effect=RuntimeError("preview failed")):
            with self.assertRaisesRegex(RuntimeError, "preview failed"):
                self.act("restore_checkpoint", checkpoint=snap["checkpoint"])
        self.assertIs(self.editor.engine, old)
        self.assertEqual(self.editor.state()["revision"], rev)
        corrupt = self.flow._path(snap["checkpoint"])
        corrupt.write_bytes(b"not a native project")
        with self.assertRaisesRegex(Rejected, "integrity"):
            self.act("restore_checkpoint", checkpoint=snap["checkpoint"])
        self.assertIs(self.editor.engine, old)
        self.assertEqual(self.editor.state()["revision"], rev)
        self.edit(UPDATE, index=0, radius=2)

    def test_proxy_is_not_full_size_evidence(self):
        source = self.root / "synthetic.png"
        Image.new("RGB", (2250, 120), (11, 23, 174)).save(source)
        with Session(CLI, self.root / "large", "serve") as engine:
            editor = Editor(engine, source)
            flow = editor.workflow
            try:
                note, _ = decode(editor.call("inspect_document", {}))
                request = dict(document=editor.document, revision=note["revision"], request="large-1")
                data, _ = decode(flow.call(editor, "create_checkpoint", request))
                self.assertEqual(data["pixel_verification"], "proxy RGBA8 only")
                request.update(checkpoint=data["checkpoint"], request="large-2")
                new, images = decode(flow.call(editor, "restore_checkpoint", request))
                self.assertTrue(new["proxy"])
                self.assertEqual(list(pixels(images[0]).size), data["verified_size"])
            finally:
                editor.engine.close()

    def test_pause_handoff_saved_copy_and_resume(self):
        self.edit(SMART)
        self.edit(BLUR, radius=2)
        old_args = self.args(layer=self.meta["layer"], command=UPDATE,
                             params={"index": 0, "radius": 9})
        with self.assertRaises(Rejected):
            self.act("handoff")
        pause = self.act("pause")
        self.assertTrue(pause["paused"])
        with self.assertRaises(Rejected):
            self.editor.call("edit_and_observe", old_args)
        with self.assertRaises(Rejected):
            self.act("create_checkpoint")
        handoff = self.act("handoff")["handoff"]
        self.assertEqual(Path(handoff).name, handoff)
        leaf = self.editor.engine.dst / handoff
        original = leaf.read_bytes()
        leaf.write_bytes(b"incomplete save")
        with self.assertRaises((EngineError, Rejected)):
            self.act("resume")
        self.assertTrue(self.flow.paused)
        self.assertEqual(self.editor.state()["revision"], pause["revision"])
        # A separate headless writer simulates a manual save, not a GUI acceptance result.
        with Session(CLI, self.root / "other", "serve") as writer:
            (writer.src / "working.pcraft").write_bytes(original)
            writer.call("doc.open", path="working.pcraft")
            writer.execute(UPDATE, index=0, params={"radius": 13})
            expected = pixels(writer.render()).tobytes()
            writer.call("doc.save", path="modified.pcraft")
            leaf.write_bytes((writer.dst / "modified.pcraft").read_bytes())
        self.assertNotEqual(expected, pixels(self.images[0]).tobytes())
        note = self.act("resume")
        self.assertFalse(note["paused"])
        self.assertTrue(note["handoff_loaded"])
        self.assertEqual(note["revision"], pause["revision"] + 1)
        self.assertEqual(pixels(self.images[0]).tobytes(), expected)
        with self.assertRaises(Rejected):
            self.editor.call("edit_and_observe", old_args)
        self.edit(UPDATE, index=0, radius=4)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), self.digest)

    def test_pause_resume_without_handoff(self):
        self.act("pause")
        note = self.act("resume")
        self.assertFalse(note["handoff_loaded"])
        self.assertFalse(self.flow.paused)
        self.assertEqual(pixels(self.images[0]).tobytes(), self.baseline)

    def test_cancel_recovers_frozen_copy_without_touching_manual_file(self):
        with self.assertRaises(Rejected):
            self.act("cancel_handoff")
        self.act("pause")
        path = self.editor.engine.dst / self.act("handoff")["handoff"]
        path.write_bytes(b"unreadable user edit")
        note = self.act("cancel_handoff")
        self.assertTrue(note["handoff_cancelled"])
        self.assertFalse(note["handoff_loaded"])
        self.assertEqual(path.read_bytes(), b"unreadable user edit")
        self.assertEqual(pixels(self.images[0]).tobytes(), self.baseline)
        self.assertFalse(self.flow.paused)

    def test_recovery_index_failure_never_replays_accepted_write(self):
        args = self.args()
        with patch.object(Path, "replace", side_effect=OSError("injected storage failure")):
            reply = self.editor.call("create_checkpoint", args)
        note, _ = decode(reply)
        self.assertIn("Do not retry", note["warnings"][0])
        self.assertEqual(reply, self.editor.call("create_checkpoint", args))
        self.assertEqual(len(self.act("list_checkpoints")["checkpoints"]), 1)

    def test_compare_checkpoint_regions_protection_and_geometry_rejection(self):
        base = self.act("create_checkpoint")
        base_pixels = pixels(self.images[0])
        # Edit only the top-left 64x64 patch via selection + curves adjustment layer.
        self.edit(RECT, x=0, y=0, width=64, height=64)
        self.edit(CURVES, points=[[0, 32], [128, 185], [255, 218]])
        rev_before = self.meta["revision"]
        reply = self.editor.call(
            "compare_checkpoint",
            {
                "document": self.meta["document"],
                "revision": rev_before,
                "checkpoint": base["checkpoint"],
                "region": {"x": 0, "y": 0, "width": 64, "height": 64},
                "protected_regions": [
                    {"label": "edited_zone", "x": 8, "y": 8, "width": 32, "height": 32},
                    {"label": "protected_far_corner", "x": self.meta["width"] - 48, "y": self.meta["height"] - 48, "width": 48, "height": 48},
                ],
            },
        )
        note, frames = decode(reply)
        # Strictly read-only: revision unchanged.
        self.assertEqual(self.editor.state()["revision"], rev_before)
        self.assertEqual(note["frames"], ["checkpoint-before-1to1", "current-after-1to1"])
        self.assertEqual(len(frames), 2)
        self.assertEqual(pixels(frames[0]).tobytes(), base_pixels.crop((0, 0, 64, 64)).tobytes())
        self.assertEqual(pixels(frames[1]).tobytes(), pixels(self.images[0]).crop((0, 0, 64, 64)).tobytes())
        self.assertGreater(note["overall"]["changed_pixels"], 0)
        self.assertGreater(note["region"]["changed_pixels"], 0)
        self.assertFalse(note["region"]["unchanged"])
        edited, safe = note["protected_regions"]
        self.assertEqual(edited["label"], "edited_zone")
        self.assertGreater(edited["changed_pixels"], 0)
        self.assertFalse(edited["unchanged"])
        self.assertEqual(safe["label"], "protected_far_corner")
        self.assertEqual(safe["changed_pixels"], 0)
        self.assertTrue(safe["unchanged"])
        # After cropping (canvas dimensions change), direct pixel comparison must be rejected.
        self.edit("image.crop", x=0, y=0, width=self.meta["width"] - 16, height=self.meta["height"] - 16)
        with self.assertRaisesRegex(Rejected, "dimension changes"):
            self.act("compare_checkpoint", checkpoint=base["checkpoint"])
