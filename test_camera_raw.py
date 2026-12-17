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

    @unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"),"requires real PhotoCraft CLI")
    def test_synthetic_49_field_response_calibration(self):
        """Verify real directional responses across all 49 Camera Raw fields on synthetic targets."""
        from PIL import ImageDraw
        W, H = 160, 96
        img = Image.new("RGB", (W, H), (128, 128, 128))
        draw = ImageDraw.Draw(img)
        for i, g in enumerate((32, 80, 128, 176, 224)):
            draw.rectangle([i * 32, 0, (i + 1) * 32 - 1, 31], fill=(g, g, g))
        hues = (
            (210, 45, 45), (225, 130, 35), (215, 210, 40), (45, 195, 55),
            (40, 195, 205), (45, 80, 215), (145, 55, 205), (210, 50, 165),
        )
        for i, c in enumerate(hues):
            draw.rectangle([i * 20, 32, (i + 1) * 20 - 1, 63], fill=c)
        # Row 2: 0..64 2px checkerboard, 64..96 muted skin, 96..128 smooth midgray, 128..160 chroma noise
        for y in range(64, 96):
            for x in range(0, 64):
                v = 160 if ((x // 2 + y // 2) % 2 == 0) else 96
                img.putpixel((x, y), (v, v, v))
        draw.rectangle([64, 64, 95, 95], fill=(180, 145, 125))
        for y in range(64, 96):
            for x in range(128, 160):
                img.putpixel((x, y), (170 if (x + y) % 2 == 0 else 86, 128, 86 if (x + y) % 2 == 0 else 170))

        def mean_rgb(im, box):
            px = list(im.crop(box).getdata())
            n = len(px)
            return tuple(sum(p[i] for p in px) / n for i in range(3))

        def luma_std(im, box):
            px = list(im.crop(box).convert("L").getdata())
            m = sum(px) / len(px)
            return (sum((v - m) ** 2 for v in px) / len(px)) ** 0.5

        def chroma(rgb):
            return max(rgb) - min(rgb)

        def rb_std(im, box):
            px = list(im.crop(box).getdata())
            diffs = [p[0] - p[2] for p in px]
            m = sum(diffs) / len(diffs)
            return (sum((v - m) ** 2 for v in diffs) / len(diffs)) ** 0.5

        tested_fields = set()
        with tempfile.TemporaryDirectory() as d, Session(os.environ["PHOTOCRAFT_CLI"], d, "serve") as eng:
            img.save(eng.src / "cal.png")
            eng.call("doc.open", path="cal.png")
            eng.execute("layer.smartObjects.convertToSmartObject")
            base = pixels(eng.render())

            def run_case(params):
                tested_fields.update(params)
                eng.execute("filter.cameraRaw", **validate(params))
                out = pixels(eng.render())
                eng.execute("edit.undo")
                return out

            sh_box, md_box, hl_box = (4, 4, 28, 28), (68, 4, 92, 28), (132, 4, 156, 28)
            edge_box, skin_box, smooth_box, cn_box = (4, 68, 60, 92), (68, 68, 92, 92), (100, 68, 124, 92), (132, 68, 156, 92)

            # 1. Exposure, contrast, highlights, shadows, whites, blacks
            out = run_case({"exposure": 1.0})
            self.assertGreater(mean_rgb(out, md_box)[0], mean_rgb(base, md_box)[0] + 30)
            out = run_case({"contrast": 50})
            self.assertLess(mean_rgb(out, sh_box)[0], mean_rgb(base, sh_box)[0])
            self.assertGreater(mean_rgb(out, hl_box)[0], mean_rgb(base, hl_box)[0])
            out = run_case({"highlights": -60})
            self.assertLess(mean_rgb(out, hl_box)[0], mean_rgb(base, hl_box)[0] - 15)
            out = run_case({"shadows": 60})
            self.assertGreater(mean_rgb(out, sh_box)[0], mean_rgb(base, sh_box)[0])
            out = run_case({"whites": 60})
            self.assertGreater(mean_rgb(out, hl_box)[0], mean_rgb(base, hl_box)[0] + 15)
            out = run_case({"blacks": -60})
            self.assertLess(mean_rgb(out, sh_box)[0], mean_rgb(base, sh_box)[0] - 10)

            # 2. Temperature & tint direction
            warm = mean_rgb(run_case({"temperature": 50}), md_box)
            self.assertGreater(warm[0], warm[2])
            magenta = mean_rgb(run_case({"tint": 50}), md_box)
            self.assertGreater(magenta[0], magenta[1])
            self.assertGreater(magenta[2], magenta[1])

            # 3. Vibrance vs saturation (vibrance protects muted skin / vivid hues more than saturation)
            vib = run_case({"vibrance": 60})
            sat = run_case({"saturation": 60})
            self.assertLess(
                chroma(mean_rgb(vib, skin_box)) - chroma(mean_rgb(base, skin_box)),
                chroma(mean_rgb(sat, skin_box)) - chroma(mean_rgb(base, skin_box)),
            )

            # 4. Texture, clarity, dehaze
            self.assertGreater(luma_std(run_case({"texture": 60}), edge_box), luma_std(base, edge_box) + 5)
            self.assertGreater(luma_std(run_case({"clarity": 60}), edge_box), luma_std(base, edge_box))
            dh = run_case({"dehaze": 60})
            self.assertLess(mean_rgb(dh, md_box)[0], mean_rgb(base, md_box)[0] - 30)
            self.assertGreater(luma_std(dh, edge_box), luma_std(base, edge_box) + 5)

            # 5. Parametric + point curves
            self.assertGreater(mean_rgb(run_case({"curveShadows": 50}), sh_box)[0], mean_rgb(base, sh_box)[0] + 5)
            self.assertGreater(mean_rgb(run_case({"curveDarks": 50, "curveSplits": [15, 45, 85]}), md_box)[0], mean_rgb(base, md_box)[0] + 5)
            self.assertGreater(mean_rgb(run_case({"curveLights": 50}), md_box)[0], mean_rgb(base, md_box)[0] + 5)
            self.assertGreater(mean_rgb(run_case({"curveHighlights": 50}), hl_box)[0], mean_rgb(base, hl_box)[0] + 5)
            self.assertGreater(mean_rgb(run_case({"pointCurve": [[0, 0], [128, 170], [255, 255]]}), md_box)[0], 155)
            for key, ch in (("pointCurveRed", 0), ("pointCurveGreen", 1), ("pointCurveBlue", 2)):
                m = mean_rgb(run_case({key: [[0, 0], [128, 170], [255, 255]]}), md_box)
                self.assertGreater(m[ch], 155)
                for other in range(3):
                    if other != ch:
                        self.assertAlmostEqual(m[other], 128.0, delta=1.0)

            # 6. HSL 8 bands order & response
            base_hues = [chroma(mean_rgb(base, (i * 20 + 4, 36, i * 20 + 16, 60))) for i in range(8)]
            for idx in range(8):
                arr = [0] * 8
                arr[idx] = -80
                out = run_case({"hslSat": arr})
                deltas = [chroma(mean_rgb(out, (j * 20 + 4, 36, j * 20 + 16, 60))) - base_hues[j] for j in range(8)]
                self.assertEqual(min(range(8), key=lambda j: deltas[j]), idx)
            self.assertNotEqual(run_case({"hslHue": [60, 0, 0, 0, 0, 0, 0, 0]}).tobytes(), base.tobytes())
            self.assertNotEqual(run_case({"hslLum": [0, 0, 0, 0, 0, -60, 0, 0]}).tobytes(), base.tobytes())

            # 7. Color grading wheels + blending + balance
            g_sh = run_case({"gradeShadows": {"hue": 220, "sat": 60, "lum": 0}})
            self.assertGreater(mean_rgb(g_sh, sh_box)[2], mean_rgb(g_sh, sh_box)[0])
            g_md = run_case({"gradeMidtones": {"hue": 40, "sat": 60, "lum": 0}})
            self.assertGreater(mean_rgb(g_md, md_box)[0], mean_rgb(g_md, md_box)[2])
            g_hl = run_case({"gradeHighlights": {"hue": 45, "sat": 60, "lum": 0}})
            self.assertGreater(mean_rgb(g_hl, hl_box)[0], mean_rgb(g_hl, hl_box)[2])
            g_gl = run_case({"gradeGlobal": {"hue": 45, "sat": 50, "lum": 10}, "gradeBlending": 80, "gradeBalance": 25})
            self.assertGreater(mean_rgb(g_gl, md_box)[0], mean_rgb(g_gl, md_box)[2])

            # 8. Sharpen + masking & noise reduction
            sh0 = run_case({"sharpenAmount": 120, "sharpenRadius": 1.5, "sharpenDetail": 50, "sharpenMasking": 0})
            sh90 = run_case({"sharpenAmount": 120, "sharpenRadius": 1.5, "sharpenDetail": 50, "sharpenMasking": 90})
            self.assertGreater(luma_std(sh0, edge_box), luma_std(sh90, edge_box) + 10)
            nl = run_case({"noiseLuminance": 80, "noiseLuminanceDetail": 20})
            self.assertLess(luma_std(nl, edge_box), luma_std(base, edge_box))
            nc = run_case({"noiseColor": 60, "noiseColorDetail": 40})
            self.assertLess(rb_std(nc, cn_box), rb_std(base, cn_box) * 0.5)

            # 9. Vignette styles & highlight protection
            v_col = run_case({"vignetteStyle": "colorPriority", "vignetteAmount": -60, "vignetteMidpoint": 50,
                              "vignetteRoundness": 0, "vignetteFeather": 50, "vignetteHighlights": 0})
            v_hl = run_case({"vignetteStyle": "highlightPriority", "vignetteAmount": -60, "vignetteMidpoint": 50,
                             "vignetteRoundness": 0, "vignetteFeather": 50, "vignetteHighlights": 80})
            v_po = run_case({"vignetteStyle": "paintOverlay", "vignetteAmount": 60, "vignetteMidpoint": 50,
                             "vignetteRoundness": 0, "vignetteFeather": 50, "vignetteHighlights": 50})
            self.assertGreater(mean_rgb(v_hl, hl_box)[0], mean_rgb(v_col, hl_box)[0] + 30)
            self.assertGreater(mean_rgb(v_po, sh_box)[0], mean_rgb(base, sh_box)[0] + 50)

            # 10. Grain determinism with seed
            g1 = run_case({"grainAmount": 60, "grainSize": 35, "grainRoughness": 50, "seed": 42})
            g2 = run_case({"grainAmount": 60, "grainSize": 35, "grainRoughness": 50, "seed": 42})
            g3 = run_case({"grainAmount": 60, "grainSize": 35, "grainRoughness": 50, "seed": 99})
            self.assertGreater(luma_std(g1, smooth_box), 1.0)
            self.assertEqual(g1.tobytes(), g2.tobytes())
            self.assertNotEqual(g1.tobytes(), g3.tobytes())

            self.assertEqual(tested_fields, set(FIELDS))
