"""Camera Raw schema and rendered-effect regression on a native Smart Object."""

import os
import tempfile
import unittest
from PIL import Image
from camera_raw import FIELDS, validate
from engine import Session, pixels
from stdio import Rejected


def sample(path):
    fixture = Image.new("RGB", (84,64))
    fixture.putdata([((x*11+y*3)%228+8,(y*9+x*2)%228+8,(x*7+y*7)%228+8)
                     for y in range(64) for x in range(84)])
    fixture.save(path)


class CameraRawValidation(unittest.TestCase):
    def test_public_shape_and_limits(self):
        self.assertEqual(len(FIELDS),49)
        good = {"pointCurveRed": [], "curveSplits": [10,40,90], "hslSat": [0]*8,
                "gradeGlobal": {"hue":360, "sat":100, "lum":-100}, "seed": 2**32-1}
        self.assertEqual(validate(good),good)
        for p in ({}, {"pixelScale":1}, {"encodingGamma":2.2}, {"hslSat":[0]*7}, {"seed":-1},
                  {"vignetteStyle":"foo"}, {"curveSplits":[12,11,90]}, {"sharpenRadius":True},
                  {"pointCurve":[[0,0],[0,200]]}, {"gradeShadows":{"sat":6}},
                  {"noiseColorDetail":101}, {"exposure":float("nan")}):
            with self.subTest(p=p), self.assertRaises(Rejected):
                validate(p)

    @unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"),"requires real PhotoCraft CLI")
    def test_real_colour_mixer_curves_grade_details_and_effects(self):
        raw="filter.cameraRaw"
        groups=(
            {"pointCurve": [[0,0],[128,158],[255,255]], "pointCurveRed":[[0,0],[130,141],[255,255]],
             "curveDarks":55,"curveSplits":[18,48,78]},
            {"hslHue":[85,0,0,0,0,0,0,0],"hslSat":[65,0,0,0,0,0,0,0],
             "hslLum":[0,0,0,0,0,-32,0,0]},
            {"gradeShadows":{"hue":225,"sat":35,"lum":15},"gradeGlobal":{"hue":60,"sat":12,"lum":5},
             "gradeBlending":49,"gradeBalance":-25},
            {"sharpenAmount":80,"sharpenRadius":1.75,"sharpenMasking":40,"sharpenDetail":35,
             "noiseLuminance":30,"noiseLuminanceDetail":41,"noiseColor":20,"noiseColorDetail":35},
            {"vignetteStyle":"colorPriority","vignetteAmount":-55,"vignetteMidpoint":41,
             "vignetteRoundness":25,"vignetteFeather":37,"vignetteHighlights":50,
             "grainAmount":37,"grainSize":37,"grainRoughness":65,"seed":721},
        )
        with tempfile.TemporaryDirectory() as d, Session(os.environ["PHOTOCRAFT_CLI"], d, "serve") as eng:
            sample(eng.src/"fixture.png")
            eng.call("doc.open",path="fixture.png")
            eng.execute("layer.smartObjects.convertToSmartObject")
            baseline=pixels(eng.render())
            for params in groups:
                with self.subTest(fields=list(params)):
                    eng.execute(raw,**validate(params))
                    first=pixels(eng.render())
                    self.assertNotEqual(first.tobytes(),baseline.tobytes())
                    self.assertEqual(first.getchannel("A").tobytes(),baseline.getchannel("A").tobytes())
                    st=eng.call("doc.inspect")
                    stored=st["layers"][0]["smartFilters"][0]["params"]
                    for k,v in params.items():
                        self.assertEqual(stored[k],v)
                    eng.execute("layer.smartFilter.setParams",index=0,params={"exposure":0.5})
                    second=pixels(eng.render())
                    self.assertNotEqual(second.tobytes(),first.tobytes())
                    st=eng.call("doc.inspect")
                    stored=st["layers"][0]["smartFilters"][0]["params"]
                    for k,v in params.items():
                        self.assertEqual(stored[k],v)
                    eng.execute("edit.undo")
                    self.assertEqual(pixels(eng.render()).tobytes(),first.tobytes())
                    eng.execute("edit.undo")
                    self.assertEqual(pixels(eng.render()).tobytes(),baseline.tobytes())
