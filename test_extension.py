"""Numerical acceptance tests through the MCP editor dispatcher."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops
from editor import Editor
from engine import Session, pixels
from stdio import Rejected
from layer_tree import hierarchy

CLI = os.getenv("PHOTOCRAFT_CLI")
LEFT = {"subpaths":[{"knots":[[0,0],[64,0],[64,96],[0,96]]}]}
TOP = {"subpaths":[{"knots":[[0,0],[128,0],[128,48],[0,48]]}]}
CLONE = dict(target="pixels", points=[[86,48,1],[95,48,.65]], size=18, hardness=100,
             source=[32,48], sampleLayer="all")


@unittest.skipUnless(CLI, "requires pinned engine")
class Extension(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.src = self.root/"sample.png"
        self.im = Image.new("RGB",(128,96))
        self.im.putdata([(x+30, y*2+30, 120) for y in range(96) for x in range(128)])
        self.im.save(self.src)
        self.app = Editor(Session(CLI,self.root,"serve"),self.src)
        self.addCleanup(lambda: self.app.engine.close())
        self.n = 0
        self.observe()

    def observe(self):
        self.info = json.loads(self.app.call("inspect_document",{})["content"][0]["text"])

    def edit(self, cmd, **p):
        self.n += 1
        args = {k:self.info[k] for k in ("document","revision","layer")}
        reply = self.app.call("edit_and_observe",dict(args,request=str(self.n),command=cmd,params=p))
        self.info = json.loads(reply["content"][0]["text"])
        return self.info["layer"]

    def select(self, layer):
        if self.info["selectedLayers"] != [layer]:
            self.edit("layer.select", layer=layer)

    def reopen(self):
        with Session(CLI,self.root/"verify","serve") as s:
            shutil.copy(self.app.engine.dst/self.app.engine_path,s.src/"verify.pcraft")
            self.assertFalse(s.call("doc.open",path="verify.pcraft")["warnings"])
            self.assertEqual(pixels(s.render()).tobytes(),self.app.previous.tobytes())
            return hierarchy(s.call("doc.inspect")["layers"])

    def grouped(self, blank=False):
        child = self.edit("layer.new.layer" if blank else "layer.duplicate")
        group = self.edit("layer.new.group", name="Folder")
        self.select(child)
        self.edit("layer.moveTo",target=group,position="into")
        return group,child

    def test_masks_and_lock(self):
        group,child = self.grouped()
        self.edit("layer.layerStyle.colorOverlay",color="#ff0000",opacity=100)
        self.edit("layer.vectorMask.add",path=TOP)
        self.edit("layer.layerMask.revealAll")
        self.select(group)
        self.edit("layer.vectorMask.add",path=LEFT)
        self.edit("layer.layerMask.revealAll")
        self.edit("layer.lockLayers",all=True)
        self.select(child)
        for cmd,params in [("layer.vectorMask.edit",dict(inverted=True)),("layer.layerMask.delete",{}),
                           ("layer.lockLayers",dict(all=True)),("layer.setEffectsVisible",dict(visible=False))]:
            with self.assertRaises(Rejected):
                self.edit(cmd, **params)
        tree = self.reopen()
        for i in (child,group):
            self.assertTrue(tree[i][0]["hasVectorMask"] and tree[i][0]["hasMask"])
        for xy in [(15,15),(15,70),(100,15),(100,70)]:
            expected = (255,0,0) if xy == (15,15) else self.im.getpixel(xy)
            self.assertEqual(self.app.previous.getpixel(xy)[:3],expected)
        self.select(group)
        self.edit("layer.lockLayers",all=False)
        before = self.app.previous.copy()
        a = self.edit("layer.newAdjustmentLayer.curves",points=[[0,100],[255,255]])
        self.edit("layer.vectorMask.add",path=TOP)
        self.assertTrue(self.reopen()[a][0]["hasVectorMask"])
        self.assertNotEqual(before.getpixel((90,30)),self.app.previous.getpixel((90,30)))
        self.assertEqual(before.getpixel((90,70)),self.app.previous.getpixel((90,70)))

    def test_set_move_clip_effect(self):
        low = self.edit("layer.duplicate")
        self.edit("layer.vectorMask.add",path=LEFT)
        high = self.edit("layer.duplicate")
        self.edit("layer.vectorMask.edit",enabled=False)
        group = self.edit("layer.new.group",name="Group")
        self.select(low)
        self.edit("layer.lockLayers",position=True)
        self.select(high)
        with self.assertRaises(Rejected):
            self.edit("layer.moveTo",target=group,position="into",layers=[high,low])
        self.select(low)
        self.edit("layer.lockLayers",position=False)
        self.edit("layer.moveTo",target=group,position="into",layers=[high,low])
        self.select(high)
        self.edit("layer.createClippingMask")
        self.edit("layer.layerStyle.colorOverlay",color="#00ff00",opacity=100)
        tree = self.reopen()
        self.assertEqual(tree[high][1:],((group,),0))
        self.assertTrue(tree[high][0]["clipped"])
        self.assertEqual(self.app.previous.getpixel((25,40))[:3],(0,255,0))
        self.assertEqual(self.app.previous.getpixel((90,40))[:3],self.im.getpixel((90,40)))
        self.edit("layer.setEffectsVisible",visible=False)
        self.edit("layer.releaseClippingMask")
        self.assertFalse(self.reopen()[high][0]["clipped"])

    def test_mesh_and_selection(self):
        self.edit("layer.duplicate")
        before = self.app.previous.tobytes()
        with self.assertRaises(Rejected):
            self.edit("edit.transform.warp",offsets=[[70,1]]*4,interpolation="nearest")
        self.edit("edit.transform.warp",offsets=[[6,0]]*4,interpolation="bilinear")
        self.assertLess(self.app.previous.getpixel((64,48))[0],94)
        self.assertEqual(self.app.previous.getchannel("A").getextrema(),(255,255))
        self.reopen()
        self.edit("edit.undo")
        self.assertEqual(self.app.previous.tobytes(),before)
        self.edit("select.rect",x=15,y=20,width=16,height=20,antiAlias=False)
        self.edit("edit.transform",selectionPolicy="movePixels",dx=50,dy=5)
        self.assertEqual(self.info["selectionBounds"],[65,25,16,20])
        self.assertEqual(self.app.previous.getpixel((70,35))[:3],self.im.getpixel((20,30)))
        self.assertEqual(self.app.previous.getpixel((20,30))[:3],self.im.getpixel((20,30)))
        self.reopen()
        self.edit("edit.undo")
        self.assertEqual(self.app.previous.tobytes(),before)

    def test_resample(self):
        from masks import mask_native_region
        self.edit("select.rect",x=32,y=16,width=64,height=64,antiAlias=False)
        layer = self.edit("layer.layerMask.revealSelection")
        before = self.app.previous.tobytes()
        for trans in [dict(matrix=[1,0,.125,1,.5,0]),dict(quad=[[8,4],[120,4],[126,90],[2,90]])]:
            self.edit("edit.transform",maskPolicy="resampleLinked",interpolation="bilinear",**trans)
            raw = pixels(mask_native_region(self.app.engine.dst/self.app.engine_path,self.app.state(),
                         f"mask-{layer}",0,0,128,96)).getchannel("R")
            self.assertEqual(self.app.previous.getchannel("A").tobytes(),raw.tobytes())
            self.assertGreater(len(set(raw.tobytes())),2)
            self.assertEqual(raw.getpixel((64,48)),255)
            self.assertEqual(raw.getpixel((12,48)),0)
            self.assertNotEqual(self.app.previous.tobytes(),before)
            self.assertEqual(self.app.previous.getpixel((64,48))[2],120)
            self.reopen()
            self.edit("edit.undo")
            self.assertEqual(self.app.previous.tobytes(),before)

    def test_nested_clone(self):
        group,child = self.grouped(True)
        self.select(group)
        self.edit("select.rect",x=84,y=40,width=12,height=16,antiAlias=False)
        self.select(child)
        for mode in ("normal","multiply","screen"):
            self.edit("paint.cloneStamp",**CLONE,mode=mode,aligned=False)
            im = self.app.previous.convert("RGB")
            if mode == "normal":
                self.assertEqual(im.getpixel((86,48)),self.im.getpixel((32,48)))
                self.reopen()
            box = ImageChops.difference(im,self.im).getbbox()
            self.assertTrue(box and box[0]>=84 and box[1]>=40 and box[2]<=96 and box[3]<=56)
            self.edit("edit.undo")
            self.assertEqual(self.app.previous.convert("RGB").tobytes(),self.im.tobytes())
        self.select(group)
        self.edit("layer.layerMask.revealAll")
        self.select(child)
        with self.assertRaises(Rejected):
            self.edit("paint.cloneStamp",**CLONE)
