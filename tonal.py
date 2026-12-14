"""Allowlisted RGB adjustment layers for PhotoCraft 0.10.0.

These functions only validate/route parameters; the engine performs all editing.
A neutral gray eyedropper is a sample-based correction, not a Kelvin setting.
"""
import re

from stdio import Rejected


NEW = "layer.newAdjustmentLayer."
UPDATE = "layer.setAdjustment"
CHANNELS = {"red", "green", "blue"}
BANDS = {"reds", "yellows", "greens", "cyans", "blues", "magentas"}
TONES = {"shadows", "midtones", "highlights"}
FILTERS = ("warming85", "warmingLBA", "warming81", "cooling80", "coolingLBB", "cooling82")
FIELDS = {
    "curves": {},  # Creation remains in editor.py; patches target an existing layer.
    "levels": {"inBlack": (0, 253), "inWhite": (2, 255), "gamma": (.01, 9.99),
               "outBlack": (0, 255), "outWhite": (0, 255)},
    "exposure": {"exposure": (-20, 20), "offset": (-.5, .5), "gamma": (.01, 9.99)},
    "vibrance": {"vibrance": (-100, 100), "saturation": (-100, 100)},
    "brightnessContrast": {"brightness": (-150, 150), "contrast": (-50, 100)},
    "hueSaturation": {"hue": (-180, 180), "saturation": (-100, 100), "lightness": (-100, 100)},
    "colorBalance": {},
    "photoFilter": {"density": (0, 100)},
}
ACTIONS = {
    NEW + "levels": "inBlack 0..253, inWhite 2..255 (gap>=2), gamma .01..9.99, outBlack/outWhite 0..255; "
                    "same under red/green/blue. Or eyedropper {point:gray,at:[x,y],size?:odd 1..101}.",
    NEW + "exposure": "exposure -20..20 EV, offset -.5..+.5, gamma .01..9.99",
    NEW + "brightnessContrast": "brightness -150..150, contrast -50..100, legacy bool",
    NEW + "vibrance": "vibrance and/or saturation -100..100",
    NEW + "hueSaturation": "hue -180..180, saturation/lightness -100..100; same under reds/yellows/"
                           "greens/cyans/blues/magentas. colorize true: global hue 0..360, saturation 0..100.",
    NEW + "colorBalance": "shadows/midtones/highlights [cyan-red,magenta-green,yellow-blue] -100..100; "
                          "optional preserveLuminosity bool",
    NEW + "photoFilter": "filter " + "|".join(FILTERS) + " or color #rrggbb; density 0..100, "
                         "preserveLuminosity bool",
    UPDATE: "Patch active adjustment only, without a layer argument. Supported: " + ", ".join(FIELDS),
}


def _check(ok, message="Unsupported tonal adjustment or parameter"):
    if not ok:
        raise Rejected(message)


def _numeric(v, lo, hi):
    return type(v) in (int, float) and lo <= v <= hi


def _fields(p, ranges, extra=()):
    _check(isinstance(p, dict) and p and p.keys() <= ranges.keys() | set(extra))
    for key in p.keys() & ranges.keys():
        lo, hi = ranges[key]
        _check(_numeric(p[key], lo, hi), f"{key} requires a number in {lo}..{hi}")


def _levels(p, base):
    _fields(p, FIELDS["levels"])
    low = p.get("inBlack", base.get("inBlack", 0))
    high = p.get("inWhite", base.get("inWhite", 255))
    _check(high - low >= 2, "Input white must be at least 2 above input black")


def _gray_point(p, state):
    _check(isinstance(p, dict) and {"point", "at"} <= p.keys() <= {"point", "at", "size"})
    _check(p["point"] == "gray", "Only neutral gray sampling is supported")
    xy, size = p["at"], p.get("size", 1)
    _check(isinstance(xy, list) and len(xy) == 2 and all(type(v) is int for v in xy)
           and 0 <= xy[0] < state["width"] and 0 <= xy[1] < state["height"],
           "Sample at an integer document pixel")
    _check(type(size) is int and 1 <= size <= 101 and size % 2 == 1,
           "Use an odd sample size in 1..101")


def parameters(command, p, state, active):
    """Return arguments for Session.execute; never permit a caller-supplied ID."""
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict) and p)
    _check(state["mode"] == "Rgb" and state["depth"] == 8, "Requires 8-bit RGB")
    _check(state["selectedLayers"] == [active["id"]] and active["id"] == state["activeLayer"],
           "Select exactly one active layer")
    editing = command == UPDATE
    base = {}
    if editing:
        adj = active.get("adjustment")
        _check(active["kind"] == "Adjustment" and isinstance(adj, dict)
               and adj.get("kind") in FIELDS, "Select a supported adjustment layer")
        kind, base = adj["kind"], adj["params"]
    else:
        kind = command[len(NEW):]
    ranges = FIELDS[kind]
    for key in ("legacy", "colorize", "preserveLuminosity"):
        _check(key not in p or type(p[key]) is bool, f"{key} must be boolean")

    if kind == "curves":
        _check(p.keys() <= CHANNELS | {"points"})
        for points in p.values():
            _check(isinstance(points, list) and 2 <= len(points) <= 19)
            previous = -1
            for pair in points:
                _check(isinstance(pair, list) and len(pair) == 2
                       and all(type(v) is int and 0 <= v <= 255 for v in pair)
                       and pair[0] > previous, "Curve requires strictly increasing integer x")
                previous = pair[0]
    elif kind == "levels":
        if "eyedropper" in p:
            _check(p.keys() == {"eyedropper"})
            _gray_point(p["eyedropper"], state)
        else:
            master = {k: v for k, v in p.items() if k not in CHANNELS}
            if master:
                _levels(master, base)
            for key in p.keys() & CHANNELS:
                _levels(p[key], base.get(key, {}))
    elif kind == "hueSaturation":
        colorize = p.get("colorize", base.get("colorize", False))
        if colorize:
            _fields(p, {**ranges, "hue": (0, 360), "saturation": (0, 100)}, {"colorize"})
            _check(p.get("hue", base.get("hue", 0)) >= 0
                   and p.get("saturation", base.get("saturation", 0)) >= 0)
        else:
            _fields(p, ranges, BANDS | {"colorize"})
            _check(p.get("hue", base.get("hue", 0)) <= 180)
            for key in p.keys() & BANDS:
                _fields(p[key], ranges)
    elif kind == "colorBalance":
        _fields(p, ranges, TONES | {"preserveLuminosity"})
        _check(editing or bool(p.keys() & TONES), "Provide at least one tonal triplet")
        for key in p.keys() & TONES:
            value = p[key]
            _check(isinstance(value, list) and len(value) == 3
                   and all(_numeric(v, -100, 100) for v in value),
                   "Tone requires three numbers in -100..100")
    elif kind == "photoFilter":
        _fields(p, ranges, {"filter", "color", "preserveLuminosity"})
        count = len(p.keys() & {"filter", "color"})
        _check(count == 1 or (editing and count == 0), "Use one filter preset or RGB color")
        if "filter" in p:
            _check(p["filter"] in FILTERS)
        if "color" in p:
            _check(isinstance(p["color"], str) and re.fullmatch(r"#[0-9a-fA-F]{6}", p["color"]))
    else:
        _fields(p, ranges, {"legacy"} if kind == "brightnessContrast" else ())
    return {**p, "layer": active["id"]} if editing else dict(p)
