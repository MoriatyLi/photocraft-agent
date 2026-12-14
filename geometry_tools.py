"""Validated subset of native canvas and layer operations, PhotoCraft 0.10.0.

Canvas edits affect the document, not only the selected layer. Coordinates are
input document pixels from top left; crop clears the selection. A crop keeps
off-canvas pixels, so the native project is *not* a redacted export. Resizing
is resampling; the engine uses bilinear sampling on masks and selections.
"""
from math import ceil, floor
from struct import pack

from stdio import Rejected
from vision import MAX_EXPORT_PIXELS

SIZE = "image.imageSize"
CROP = "image.crop"
ROTATE = "image.imageRotation."
TURNS = {ROTATE + suffix: label for suffix, label in (
    ("90cw", "rotate 90 degrees clockwise"), ("90ccw", "rotate 90 degrees counterclockwise"),
    ("180", "rotate 180 degrees"), ("flipCanvasHorizontal", "mirror left/right"),
    ("flipCanvasVertical", "mirror top/bottom"))}
NEW = "layer.new.layer"
PROPS = "layer.setProps"
SELECT = "layer.select"
MODES = ("Normal", "Multiply", "Screen", "Overlay", "Darken", "Lighten")
RESAMPLERS = ("nearest", "bilinear", "bicubic", "lanczos")
# Adapter limits, not PhotoCraft's larger internal canvas limits. Avoid expanding
# hidden surfaces by an unbounded factor on a previously cropped document.
MAX_SIDE = 16384
MAX_SCALE = 8
ACTIONS = {
    SIZE: "Whole document; integer width,height px (1..16384, <=36MP, <=8x per axis); "
          "resample: nearest|bilinear|bicubic|lanczos. Masks/selections use bilinear.",
    CROP: "Whole document; integer x,y,width,height in current document px from top left. "
          "Inside canvas only. Clears selection; retains cropped pixels in project.",
    **{cmd: f"Whole document: {label}; no parameters." for cmd, label in TURNS.items()},
    NEW: "Add a blank pixel layer above the active layer; name required, optional "
         "opacity 0..1 and mode " + "|".join(MODES),
    PROPS: "Active layer only: visible bool, opacity or fill 0..1, blend " + "|".join(MODES)
           + ". Changing Background's opacity, fill or blend can convert it to Layer 0.",
    SELECT: "params.layer must be a different existing top-level integer layer id. "
            "Replaces layer selection; outer layer must still be the current id.",
}


def _check(condition, message="Invalid geometry or layer parameters"):
    if not condition:
        raise Rejected(message)


def _fraction(n):
    return type(n) in (int, float) and 0 <= n <= 1


def _check_surface_budget(layers, sx, sy):
    """Check every inspectable layer surface, including hidden descendants."""
    _check(isinstance(layers, list), "Cannot verify layers")
    pending = list(layers)
    while pending:
        row = pending.pop()
        _check(isinstance(row, dict), "Cannot verify layer")
        kind, bounds = row.get("kind"), row.get("bounds")
        if kind == "Group" or "children" in row:
            children = row.get("children")
            _check(isinstance(children, list), "Cannot verify layer group contents")
            pending.extend(children)
        if bounds is None and kind in ("Group", "Adjustment", "Fill"):
            continue  # These native layer kinds have no raster of their own.
        _check(isinstance(bounds, list) and len(bounds) == 4
               and all(type(v) is int and -2**31 <= v < 2**31 for v in bounds)
               and min(bounds[2:]) >= 0, "Cannot verify layer bounds")
        x, y, bw, bh = bounds
        if not bw or not bh:
            continue
        # PhotoCraft's scaled_rect rounds endpoints outward, not just width
        # and height. Crops can leave a nonzero (even negative) origin.
        x0, x1 = floor(x*sx), ceil((x+bw)*sx)
        y0, y1 = floor(y*sy), ceil((y+bh)*sy)
        rw, rh = x1-x0, y1-y0
        _check(min(x0, y0) >= -2**31 and max(x1, y1) < 2**31
               and rw <= MAX_SIDE and rh <= MAX_SIDE and rw*rh <= MAX_EXPORT_PIXELS,
               "Resized layer exceeds adapter coordinate or pixel budget")


def _changed(k, previous, requested):
    if k in ("opacity", "fill") and _fraction(previous):
        # Native layer fractions are f32: JSON 0.1 inspects as 0.10000000149...
        return pack("f", previous) != pack("f", requested)
    return previous != requested


def parameters(command, p, state, active):
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict))
    if command in TURNS:
        _check(not p, "Canvas turns take no parameters")
        return {}
    if command in (SIZE, CROP):
        required = {"width", "height", "resample"} if command == SIZE else {"x", "y", "width", "height"}
        _check(p.keys() == required)
        _check(all(type(p[k]) is int for k in required - {"resample"}), "Use integer pixel coordinates")
        w, h = p["width"], p["height"]
        ow, oh = state["width"], state["height"]
        _check(1 <= w <= MAX_SIDE and 1 <= h <= MAX_SIDE and w*h <= MAX_EXPORT_PIXELS,
               "Invalid canvas size or adapter pixel budget exceeded")
        _check((w, h) != (ow, oh), "Dimensions already match")
        if command == SIZE:
            _check(p["resample"] in RESAMPLERS, "Explicit supported resampler required")
            _check(w <= ow*MAX_SCALE and h <= oh*MAX_SCALE, "Resize exceeds 8x on an axis")
            _check_surface_budget(state.get("layers"), w/ow, h/oh)
            return dict(p)
        _check(0 <= p["x"] <= ow-w and 0 <= p["y"] <= oh-h, "Crop must stay inside the canvas")
        return {**p, "deleteCroppedPixels": False}
    if command == SELECT:
        _check(p.keys() == {"layer"} and type(p["layer"]) is int)
        _check(p["layer"] != active["id"] and any(row["id"] == p["layer"] for row in state["layers"]),
               "Select a different top-level layer in this document")
        return {"layer": p["layer"], "mode": "replace"}
    if command == NEW:
        _check({"name"} <= p.keys() <= {"name", "mode", "opacity"})
        name = p["name"]
        _check(isinstance(name, str) and 1 <= len(name) <= 96 and name.strip() and name.isprintable(),
               "Invalid layer name")
        _check(p.get("mode", "Normal") in MODES and _fraction(p.get("opacity", 1)))
        return {**p, "position": "above"}
    _check(p and p.keys() <= {"opacity", "fill", "visible", "blend"})
    _check(type(p.get("visible", True)) is bool and p.get("blend", "Normal") in MODES)
    _check(all(_fraction(p[k]) for k in ("opacity", "fill") if k in p))
    _check(any(_changed(k, active.get(k), v) for k, v in p.items()), "Layer properties already match")
    return {**p, "layer": active["id"]}
