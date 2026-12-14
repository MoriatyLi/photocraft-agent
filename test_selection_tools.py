"""Exact selection-plane tests through PhotoCraft's native editor."""
import io
import os
import json
import tempfile
import unittest
from pathlib import Path
from base64 import b64decode

from PIL import Image
from editor import Editor
from engine import Session
from stdio import Rejected
import selection_tools as select


class SelectionContract(unittest.TestCase):
    def test_invalid_variants(self):
        s={"width":80,"height":60,"hasSelection":False,"mode":"Rgb","depth":8}
        bad=[(select.RECT,{"x":0,"y":0,"width":81,"height":6}),
             (select.COLOR_RANGE,{"select":"skinTones"}),
             (select.COLOR_RANGE,{"points":[[80,0]]}),
             (select.COLOR_RANGE,{"color":"#aa0000","colors":["#aa0000"]}),
             (select.COLOR_RANGE,{"select":"midtones","tonalRange":[215,110]}),
             (select.COLOR_RANGE,{"select":"highlights","fuzziness":101}),
             (select.COLOR_RANGE,{"color":"#aa0000","mode":"intersect"})]
        for command,p in bad:
            with self.subTest(command=command,p=p), self.assertRaises(Rejected):
                select.parameters(command,p,s)


@unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"),"requires native engine")
class NativeSelection(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path=Path(d.name)/"sample.png"
        source=Image.new("RGB",(80,60),"black")
        source.paste((220,0,0),(0,0,40,30))
        source.paste((0,0,200),(40,0,80,30))
        source.paste((247,247,247),(40,30,80,60))
        source.save(path)
        self.e=Session(os.environ["PHOTOCRAFT_CLI"],d.name,"serve")
        self.addCleanup(self.e.close)
        self.app=Editor(self.e,path)
        self.info=json.loads(self.app.call("inspect_document",{})["content"][0]["text"])
        self.serial=0

    def edit(self, cmd, p):
        self.serial+=1
        r=self.app.call("edit_and_observe",{**{k:self.info[k] for k in ("document","layer","revision")},
            "request":str(self.serial),"command":cmd,"params":p})["content"]
        self.info=json.loads(r[0]["text"])
        return r

    def masks(self, cmd, p):
        r=self.edit(cmd,p)
        block=r[self.info["frames"].index("selection")+1]
        with Image.open(io.BytesIO(b64decode(block["data"]))) as im:
            return im.copy()

    def test_ellipse_and_intersection_using_document_pixels(self):
        m=self.masks(select.RECT,{"x":3,"y":7,"width":36,"height":32,"ellipse":True,"antiAlias":False})
        self.assertEqual(m.getpixel((3,7)),0)
        self.assertEqual(m.getpixel((20,20)),255)
        m=self.masks(select.RECT,{"x":14,"y":14,"width":38,"height":21,"mode":"intersect","antiAlias":False})
        self.assertEqual(m.getpixel((10,20)),0)
        self.assertEqual(m.getpixel((20,20)),255)
        self.assertEqual(m.getpixel((45,20)),0)

    def test_sampled_colors_and_tones(self):
        a=self.masks(select.COLOR_RANGE,{"color":"#dc0000","fuzziness":0,"sampleAllLayers":True})
        self.assertEqual(a.getpixel((20,10)),255)
        self.assertEqual(a.getpixel((60,10)),0)
        b=self.masks(select.COLOR_RANGE,{"points":[[60,10]],"fuzziness":0,"mode":"add"})
        self.assertEqual(b.getpixel((20,10)),255)
        self.assertEqual(b.getpixel((60,10)),255)
        self.edit("select.deselect",{})
        c=self.masks(select.COLOR_RANGE,{"select":"highlights","tonalRange":215,"fuzziness":0})
        self.assertEqual(c.getpixel((60,46)),255)
        self.assertEqual(c.getpixel((20,10)),0)
        full=self.masks(select.ALL,{})
        self.assertEqual(full.getextrema(),(255,255))
