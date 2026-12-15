"""Pilot gates. Real photos are read only when the operator opts in explicitly."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageCms
import auto_exposure
import editor
import interchange
import workflow
from engine import Session
from stdio import Rejected

CLI = os.environ.get("PHOTOCRAFT_CLI")


def fields(app,request):
    state = app.state()
    return dict(document=app.document,revision=state["revision"],layer=state["activeLayer"],request=request)


def search(app,**params):
    result = app.call("auto_exposure",params)
    return json.loads(result["content"][0]["text"])["exposure_search"]


class ScoringExport(unittest.TestCase):
    def test_only_expected_flattening_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            warning = "2 layer(s) flattened; layers, masks and blend modes are not kept"

            class Exporter:
                dst = Path(tmp)
                warnings = [warning]

                def call(self, method, *, path):
                    Image.new("RGB", (2, 2)).save(self.dst / path)
                    return {"path": path, "warnings": self.warnings}

            engine = Exporter()
            self.assertEqual(auto_exposure.full(engine, (2, 2)).size, (2, 2))
            for warnings in ([warning, "unexpected"], [warning + " extra"], ["profile lost"]):
                engine.warnings = warnings
                with self.assertRaisesRegex(Rejected, "Unverified candidate export"):
                    auto_exposure.full(engine, (2, 2))
                self.assertEqual(list(engine.dst.iterdir()), [])


@unittest.skipUnless(CLI,"requires pinned CLI")
class Pilot(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source = self.root/"test.png"
        Image.new("RGB",(128,96),(88,92,96)).save(source)
        self.app = editor.Editor(Session(CLI,self.root,"serve"),source)
        self.addCleanup(lambda:self.app.engine.close())
        self.app.call("inspect_document",{})

    def test_protected_winner_and_restore(self):
        a = self.app
        before = a.previous.copy()
        data = search(a,**fields(a,"search"),target=150,candidates=[-.5,.5,1],protect=[0,0,40,96])
        self.assertLess(data["final_error"],data["baseline_error"])
        self.assertEqual(before.crop((0,0,40,96)).tobytes(),a.previous.crop((0,0,40,96)).tobytes())
        a.call("restore_checkpoint",dict(document=a.document,revision=a.observed_revision,
                                         request="back",checkpoint=data["checkpoint"]))
        self.assertEqual(a.previous.tobytes(),before.tobytes())

    def test_budget_no_gain_and_failed_trial(self):
        a = self.app
        before = a.previous.tobytes()
        request = dict(fields(a,"search"),target=180,protect=[],candidates=[-1])
        with self.assertRaises(Rejected):
            search(a,**dict(request,candidates=[1,2,3,4,5,6]))
        self.assertEqual(search(a,**request)["chosen_ev"],0)
        self.assertEqual(a.observed_revision,request["revision"])
        with self.assertRaises(Rejected):
            search(a,**request)
        original = auto_exposure.full
        def fail(engine,size):
            if engine is not a.engine:
                raise RuntimeError("injected export failure")
            return original(engine,size)
        with patch.object(auto_exposure,"full",fail), self.assertRaises(RuntimeError):
            search(a,**dict(request,request="fail"))
        self.assertEqual(a.previous.tobytes(),before)
        self.assertEqual(a.state()["revision"],request["revision"])

    def test_psd_reopen_edit_and_resave(self):
        a = self.app
        def edit(command,**p):
            a.call("edit_and_observe",dict(fields(a,str(a.observed_revision)),command=command,params=p))
        def export(name):
            a.call("export_document",dict(document=a.document,revision=a.observed_revision,name=name))
            return a.engine.dst/name
        edit(editor.DUPLICATE)
        edit(editor.SMART)
        edit(editor.BLUR,radius=4)
        edit(editor.RECT,x=20,y=20,width=60,height=40,antiAlias=False)
        edit("layer.layerMask.revealSelection")
        edit(editor.CURVES,points=[[0,30],[255,255]])
        psd = export("first.psd")
        with self.assertRaises(Rejected):
            export("first.psd")
        with Session(CLI,self.root/"second","serve") as second:
            a = editor.Editor(second,psd)
            a.call("inspect_document",{})
            edit("layer.setAdjustment",points=[[0,10],[255,255]])
            edit("layer.select",layer=a.state()["layers"][1]["id"])
            edit(editor.UPDATE,index=0,radius=7)
            edit("layer.layerMask.edit",density=65)
            result = export("after.psd")
            with Session(CLI,self.root/"third","serve") as third:
                check = editor.Editor(third,result)
                check.call("inspect_document",{})
                curves,smart,base = check.state()["layers"]
                self.assertEqual(curves["adjustment"]["params"]["points"][0][1],10)
                self.assertEqual(smart["smartFilters"][0]["params"]["radius"],7)
                self.assertTrue(smart["hasMask"])
                mask = next(m for m in check.observed_masks if m.get("layer")==smart["id"] and m["kind"]=="pixel")
                self.assertAlmostEqual(mask["density_0_1"],.65,delta=.006)

    @unittest.skipUnless(os.getenv("PHOTOCRAFT_APPROVED_JPEG"),"needs approved JPEG")
    def test_local_photo(self):
        source = Path(os.environ["PHOTOCRAFT_APPROVED_JPEG"])
        digest = workflow._sha(source)
        with Session(CLI,self.root/"photo","serve") as session:
            a = editor.Editor(session,source)
            try:
                a.call("inspect_document",{})
                before = auto_exposure.full(session,a.observed_document_size)
                w,h = before.size
                box = (0,0,w//4,h//4)
                data = search(a,**fields(a,"local"),target=145,candidates=[-.5,.5,1],protect=list(box))
                self.assertLessEqual(data["final_error"],data["baseline_error"])
                after = auto_exposure.full(a.engine,(w,h))
                self.assertEqual(before.crop(box).tobytes(),after.crop(box).tobytes())
                print(json.dumps({k:data[k] for k in ("chosen_ev","baseline_error","final_error")}))
            finally:
                a.engine.close()
                self.assertEqual(workflow._sha(source),digest)

    @unittest.skipUnless(os.getenv("PHOTOCRAFT_APPROVED_RAW"),"needs approved sensor file")
    def test_sensor(self):
        source = Path(os.environ["PHOTOCRAFT_APPROVED_RAW"])
        digest = workflow._sha(source)
        with Session(CLI,self.root/"raw","serve",timeout=180) as session:
            a = editor.Editor(session,source)
            a.call("inspect_document",{})
            meta = a.raw_development
            self.assertEqual(meta["decoder"], "LibRaw")
            self.assertGreater(meta["white_level"], 255)
            self.assertGreater(min(meta["mosaic_size"]), 0)
            self.assertEqual((meta["develop_bits"],a.state()["depth"]),(16,8))
            self.assertEqual(meta["white_balance"],"camera")
            self.assertEqual(meta["profile"],"sRGB")
            daylight = self.root/"daylight.png"
            other = interchange.develop(source,daylight,white_balance="daylight")
            self.assertNotEqual(other["wb_rgb"],meta["wb_rgb"])
            with Image.open(daylight) as d, Image.open(session.src/f"decoded-{a.document}.png") as c:
                self.assertTrue(c.info.get("icc_profile"))
                self.assertNotEqual(d.tobytes(),c.tobytes())
            a.call("export_document",dict(document=a.document,revision=a.observed_revision,name="sensor.png"))
            with Image.open(session.dst/"sensor.png") as image:
                self.assertEqual(image.size,a.observed_document_size)
                if image.info.get("icc_profile"):
                    profile = ImageCms.getOpenProfile(io.BytesIO(image.info["icc_profile"]))
                    self.assertIn("srgb", ImageCms.getProfileDescription(profile).lower())
                else:
                    self.assertIn(image.info.get("srgb"), range(4))
                with Image.open(session.src/f"decoded-{a.document}.png") as decoded:
                    self.assertEqual(image.size, decoded.size)
                    for y in range(0, image.height, 128):
                        box = (0, y, image.width, min(y + 128, image.height))
                        self.assertEqual(image.crop(box).convert("RGB").tobytes(),
                                         decoded.crop(box).tobytes())
                print(json.dumps({"mosaic": meta["mosaic_size"], "white_level": meta["white_level"],
                                  "export": image.size, "rawpy": meta["rawpy"]}))
        self.assertEqual(workflow._sha(source),digest)
