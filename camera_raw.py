"""Pinned PhotoCraft Camera Raw public parameters; internal pipeline fields omitted."""
from stdio import Rejected

SCALARS = dict.fromkeys((
    "temperature", "tint", "contrast", "highlights", "shadows", "whites", "blacks",
    "texture", "clarity", "dehaze", "vibrance", "saturation", "curveHighlights",
    "curveLights", "curveDarks", "curveShadows", "gradeBalance", "vignetteAmount",
    "vignetteRoundness",
), (-100, 100))
SCALARS.update(dict.fromkeys((
    "gradeBlending", "sharpenDetail", "sharpenMasking", "noiseLuminance",
    "noiseLuminanceDetail", "noiseColor", "noiseColorDetail", "grainAmount",
    "grainSize", "grainRoughness", "vignetteMidpoint", "vignetteFeather",
    "vignetteHighlights",
), (0, 100)))
SCALARS.update(exposure=(-5, 5), sharpenAmount=(0, 150), sharpenRadius=(0.5, 3))
CURVES = ("pointCurve", "pointCurveRed", "pointCurveGreen", "pointCurveBlue")
MIXER = ("hslHue", "hslSat", "hslLum")
WHEELS = ("gradeShadows", "gradeMidtones", "gradeHighlights", "gradeGlobal")
FIELDS = frozenset(SCALARS) | frozenset(CURVES + MIXER + WHEELS) | {
    "curveSplits", "vignetteStyle", "seed",
}
FORM = "; ".join(
    [", ".join(f"{k} {lo}..{hi}" for k, (lo, hi) in SCALARS.items()),
     "pointCurve (+Red/Green/Blue): [] or 2..19 ascending input/output pairs on 0..255",
     "hslHue/hslSat/hslLum: eight values each on -100..100; red/orange/yellow/green/aqua/blue/purple/magenta",
     "curveSplits: three strictly ascending percentages on 5..95",
     "gradeShadows/Midtones/Highlights/Global: complete {hue 0..360, sat 0..100, lum -100..100}",
     "vignetteStyle: highlightPriority, colorPriority or paintOverlay; seed: unsigned 32-bit"]
)


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high


def _valid(name, value):
    if name in SCALARS:
        return _number(value, *SCALARS[name])
    if name in CURVES:
        return isinstance(value, list) and (
            not value or (2 <= len(value) <= 19
                          and all(isinstance(p, list) and len(p) == 2 and
                                  all(_number(n, 0, 255) for n in p) for p in value)
                          and all(a[0] < b[0] for a, b in zip(value, value[1:])))
        )
    if name == "curveSplits":
        return (isinstance(value, list) and len(value) == 3 and
                all(_number(n, 5, 95) for n in value) and value[0] < value[1] < value[2])
    if name in MIXER:
        return isinstance(value, list) and len(value) == 8 and all(_number(n, -100, 100) for n in value)
    if name in WHEELS:
        return (isinstance(value, dict) and value.keys() == {"hue", "sat", "lum"} and
                _number(value["hue"], 0, 360) and _number(value["sat"], 0, 100) and
                _number(value["lum"], -100, 100))
    if name == "seed":
        return type(value) is int and 0 <= value <= 0xffffffff
    if name == "vignetteStyle":
        return isinstance(value, str) and value in ("highlightPriority", "colorPriority", "paintOverlay")
    return False


def validate(params):
    """Reject unknown, unsafe or ambiguously partial inputs; preserve caller types."""
    if not isinstance(params, dict) or not params:
        raise Rejected("Camera Raw requires at least one parameter")
    for name, value in params.items():
        if name not in FIELDS:
            raise Rejected("Unsupported Camera Raw parameter")
        if not _valid(name, value):
            raise Rejected(f"Invalid Camera Raw value for {name}")
    return params
