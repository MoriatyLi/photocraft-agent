"""Synthetic integration through the actual MCP editor."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from base64 import b64decode
from PIL import Image, ImageChops

from editor import Editor, definitions
from engine import Session, pixels
from stdio import Rejected


def unpack(reply):
    h, *frames = reply["content"]
    return json.loads(h["text"]), frames


@unittest.skipUnless(os.getenv("PHOTOCRAFT_CLI"), "requires pinned PhotoCraft CLI")
class ExpandedWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Session(os.environ["PHOTOCRAFT_CLI"], tmp.name, "serve")
        self.addCleanup(self.engine.close)
        src=Path(tmp.name)/"source.png"
        fixture=Image.new("RGB",(256,256))
        fixture.putdata([(45+(x*3+y)%140,55+(x+y*2)%140,30+(x*2+y*4)%160)
                         for y in range(256) for x in range(256)])
        fixture.save(src)
        self.editor = Editor(self.engine, src)
        self.info, self.frames = unpack(self.editor.call("inspect_document", {}))
        self.request = 0

    def revision(self):
        return {k: self.info[k] for k in ("document", "revision")}

    def edit(self, command, **p):
        self.request += 1
        args = {**self.revision(), "layer": self.info["layer"], "request": f"expanded-{self.request}",
                "command": command, "params": p}
        self.info, self.frames = unpack(self.editor.call("edit_and_observe", args))
        return pixels(self.frames[0])

    def test_tonal_edit_raw_and_geometric_revision_boundaries(self):
        before = pixels(self.frames[0])
        exposure = self.edit("layer.newAdjustmentLayer.exposure", exposure=.5)
        self.assertIsNotNone(ImageChops.difference(before,exposure).getbbox(alpha_only=False))
        layer = self.info["layer"]
        brighter = self.edit("layer.setAdjustment", exposure=1.1)
        self.assertEqual(self.info["layer"], layer)
        self.assertIsNotNone(ImageChops.difference(brighter,exposure).getbbox(alpha_only=False))
        self.edit("layer.select", layer=self.info["layers"][-1]["id"])
        self.edit("layer.smartObjects.convertToSmartObject")
        self.edit("filter.cameraRaw", hslHue=[35,0,0,0,0,0,0,0], sharpenRadius=1.5)
        tuned = self.edit("layer.smartFilter.setParams", index=0,
                          gradeGlobal={"hue":50,"sat":20,"lum":9})
        self.assertIsNotNone(ImageChops.difference(tuned,brighter).getbbox(alpha_only=False))
        state=self.editor.state()
        params=next(l for l in state["layers"] if l["id"]==self.info["layer"])["smartFilters"][0]["params"]
        self.assertEqual(params["hslHue"][0],35)
        resized=self.edit("image.imageSize", width=110,height=92,resample="bilinear")
        self.assertEqual(resized.size,(110,92))
        self.assertIsNone(self.info["changed_xywh"])
        with self.assertRaisesRegex(Rejected,"No preceding"):
            self.editor.call("compare_last_edit", self.revision())
        rotated=self.edit("image.imageRotation.90cw")
        self.assertEqual(rotated.size,(92,110))
        crop=self.edit("image.crop", x=4,y=8,width=60,height=77)
        self.assertEqual(crop.size,(60,77))
        enum=next(x for x in definitions() if x["name"]=="edit_and_observe")["inputSchema"]["properties"]["command"]["enum"]
        self.assertIn("layer.setAdjustment",enum)
        self.assertIn("image.crop",enum)

    def test_effective_mask_isolated_from_pixel_alpha_and_density(self):
        self.edit("select.rect",x=28,y=31,width=75,height=63)
        self.edit("layer.layerMask.revealSelection")
        self.edit("layer.layerMask.edit",density=50)
        args={**self.revision(),"x":0,"y":0,"width":130,"height":130,"layer":self.info["layer"]}
        state=self.editor.state()
        observation,frames=unpack(self.editor.call("inspect_effective_mask",args))
        self.assertEqual(observation["revision"],args["revision"])
        with Image.open(io.BytesIO(b64decode(frames[0]["data"]))) as im:
            self.assertEqual(im.size,(130,130))
            self.assertEqual(im.getpixel((60,60)),255)
            self.assertIn(im.getpixel((10,10)),(127,128))
        self.assertEqual(self.editor.state(),state)
        with self.assertRaises(Rejected):
            self.editor.call("inspect_effective_mask",{**args,"revision":args["revision"]-1})


    def test_effective_smart_filter_mask_can_be_read_disabled_and_restored(self):
        self.edit("layer.smartObjects.convertToSmartObject")
        self.edit("select.rect",x=28,y=31,width=75,height=63,antiAlias=False)
        self.edit("filter.blur.gaussianBlur",radius=3)
        def read_coverage():
            args={**self.revision(),"x":0,"y":0,"width":130,"height":130,"layer":self.info["layer"]}
            state=self.editor.state()
            reply,frames=unpack(self.editor.call("inspect_effective_filter_mask",args))
            self.assertEqual(reply["revision"],args["revision"])
            with Image.open(io.BytesIO(b64decode(frames[0]["data"]))) as im:
                result=im.getpixel((60,60)),im.getpixel((10,10))
            self.assertEqual(state,self.editor.state())
            return result
        self.assertEqual(read_coverage(),(255,0))
        self.edit("layer.smartFilter.disableFilterMask",enabled=False)
        self.assertEqual(read_coverage(),(255,255))
        with self.assertRaises(Rejected):
            self.edit("layer.smartFilter.disableFilterMask",enabled=False)
        self.edit("edit.undo")
        self.assertEqual(read_coverage(),(255,0))
        self.edit("layer.smartFilter.deleteFilterMask")
        with self.assertRaises(Rejected):
            read_coverage()
        self.edit("edit.undo")
        self.assertEqual(read_coverage(),(255,0))


    def test_masked_transform_routes_only_current_validated_snapshot(self):
        self.edit("select.rect",x=30,y=36,width=72,height=65,antiAlias=False)
        self.edit("layer.layerMask.revealSelection")
        self.edit("layer.vectorMask.add",path={"subpaths":[{"knots":[[23,30],[116,30],[116,112],[23,112]]}]})
        def coverage():
            args={**self.revision(),"x":0,"y":0,"width":140,"height":140,"layer":self.info["layer"]}
            _, frames=unpack(self.editor.call("inspect_effective_mask",args))
            with Image.open(io.BytesIO(b64decode(frames[0]["data"]))) as im:
                return im.copy()
        original=coverage()
        self.assertEqual(original.getbbox(),(30,36,102,101))
        observed=self.engine.dst/self.editor.engine_path
        backup=observed.read_bytes()
        state=self.editor.state()
        transform={"matrix":[1,0,0,1,9,7],"interpolation":"nearest","maskPolicy":"moveLinked"}
        try:
            observed.write_bytes(backup+b"changed")
            with self.assertRaisesRegex(Rejected,"digest mismatch"):
                self.edit("edit.transform",**transform)
            self.assertEqual(self.editor.state(),state)
        finally:
            observed.write_bytes(backup)
        self.edit("edit.transform",**transform)
        self.assertEqual(coverage().getbbox(),(39,43,111,108))
        self.edit("edit.undo")
        self.assertTrue(coverage().tobytes()==original.tobytes())
