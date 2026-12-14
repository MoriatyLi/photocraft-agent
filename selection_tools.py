"""Validated selection operations backed by PhotoCraft's native masks."""
import re
from stdio import Rejected

ALL = "select.all"
RECT = "select.rect"
COLOR_RANGE = "select.colorRange"
MODES = ("replace", "add", "subtract", "intersect")
COLORS = ("reds", "yellows", "greens", "cyans", "blues", "magentas")
TONES = ("highlights", "midtones", "shadows")
ACTIONS = {
    ALL: "Select the current whole canvas; no parameters",
    RECT: "x,y,width,height integer document pixels, feather 0..64 px; "
          "optional mode replace|add|subtract|intersect, ellipse bool, antiAlias bool",
    COLOR_RANGE: "Select sampledColors (explicit RGB color or point(s)), reds/yellows/greens/cyans/"
                 "blues/magentas or highlights/midtones/shadows; mode, invert, sampleAllLayers, "
                 "fuzziness 0..200 for sampling, 0..100 for tones, optional matching tonalRange; "
                 "replace respects current selection; deselect first for a fresh full-canvas range",
}


def _need(check, message="Invalid selection parameters"):
    if not check:
        raise Rejected(message)


def _hex(x):
    return isinstance(x, str) and bool(re.fullmatch(r"#[a-fA-F0-9]{6}", x))


def _floating(n, low, high):
    return type(n) in (int, float) and low <= n <= high


def _combination(p, state):
    mode = p.get("mode", "replace")
    _need(mode in MODES, "Invalid selection combination")
    if mode in ("subtract", "intersect"):
        _need(state["hasSelection"], "Create a selection before subtracting or intersecting")


def parameters(command, p, state):
    _need(isinstance(p, dict))
    if command == ALL:
        _need(not p, "Select All does not take parameters")
    elif command == RECT:
        required = {"x","y","width","height"}
        _need(required <= p.keys() <= required | {"mode","ellipse","antiAlias","feather"})
        _need(all(type(p[k]) is int for k in required))
        for pos, length in (("x","width"),("y","height")):
            _need(0 <= p[pos] < p[pos]+p[length] <= state[length], "Selection must stay inside the canvas")
        _need(_floating(p.get("feather", 0), 0, 64))
        _need(all(type(p[k]) is bool for k in ("ellipse","antiAlias") if k in p))
        _combination(p,state)
    elif command == COLOR_RANGE:
        _need(state["mode"] == "Rgb" and state["depth"] == 8, "Color Range requires RGB8")
        common = {"select","fuzziness","mode","invert","sampleAllLayers"}
        kind = p.get("select", "sampledColors")
        _need(kind in COLORS + TONES + ("sampledColors",))
        if kind == "sampledColors":
            keys = p.keys() & {"color","colors","points"}
            _need(p.keys() <= common | {"color","colors","points"} and len(keys) == 1,
                  "Choose exactly one explicit RGB color, RGB list, or document point list")
            key, = keys
            v = p[key]
            if key == "color":
                _need(_hex(v))
            elif key == "colors":
                _need(isinstance(v, list) and 1 <= len(v) <= 16 and all(_hex(x) for x in v))
            else:
                _need(isinstance(v, list) and 1 <= len(v) <= 32)
                _need(all(isinstance(pt, list) and len(pt) == 2 and
                          all(type(n) is int for n in pt) and
                          0 <= pt[0] < state["width"] and 0 <= pt[1] < state["height"] for pt in v))
        elif kind in TONES:
            _need(p.keys() <= common | {"tonalRange"})
            if "tonalRange" in p:
                v = p["tonalRange"]
                if kind == "midtones":
                    _need(isinstance(v, list) and len(v) == 2 and
                          all(_floating(n, 0, 255) for n in v) and v[0] < v[1])
                else:
                    _need(_floating(v, 0, 255))
        else:
            _need(p.keys() <= common - {"fuzziness"}, "Hue presets do not use a custom fuzziness")
        if "fuzziness" in p:
            _need(_floating(p["fuzziness"], 0, 100 if kind in TONES else 200))
        _need(all(type(p[k]) is bool for k in ("invert","sampleAllLayers") if k in p))
        _combination(p,state)
    else:
        raise Rejected("Unsupported selection command")
    return dict(p)
