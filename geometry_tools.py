"""Validated subset of native canvas and layer operations, PhotoCraft 0.10.0.

Canvas edits affect the document, not only the selected layer. Coordinates are
input document pixels from top left; crop clears the selection. A crop keeps
off-canvas pixels, so the native project is *not* a redacted export. Resizing
is resampling; the engine uses bilinear sampling on masks and selections.
"""
from math import ceil, cos, floor, hypot, radians, sin, sqrt
from pathlib import Path
from struct import pack, unpack
import zipfile

from masks import _document

from stdio import Rejected
from vision import MAX_EXPORT_PIXELS

SIZE = "image.imageSize"
CROP = "image.crop"
ANGLE = "image.rotation.arbitrary"
AFFINE = "edit.transform"
ROTATE = "image.imageRotation."
TURNS = {ROTATE + suffix: label for suffix, label in (
    ("90cw", "rotate 90 degrees clockwise"), ("90ccw", "rotate 90 degrees counterclockwise"),
    ("180", "rotate 180 degrees"), ("flipCanvasHorizontal", "mirror left/right"),
    ("flipCanvasVertical", "mirror top/bottom"))}
NEW = "layer.new.layer"
PROPS = "layer.setProps"
SELECT = "layer.select"
MODES = ("Normal", "Multiply", "Screen", "Overlay", "Soft Light", "Darken", "Lighten", "Color", "Luminosity")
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
    ANGLE: "Rotate whole flat pixel stack; angle 0.01..179.99 except 90 degrees, direction cw|ccw, "
           "interpolation nearest|bilinear|bicubic. Enlarges canvas; Background fills corners with "
           "background color. No masks, selection, guides, extra channels, links or effects.",
    AFFINE: "Active top-level unmasked/unlinked pixel layer; no selection or effects. "
            "matrix [a,b,c,d,e,f] maps document (x,y) to (ax+cy+e,bx+dy+f), scales 0.25..4. "
            "interpolation nearest|bilinear|bicubic. Keep transformed centre on canvas. "
            "Or instead of matrix, quad = four integer document [x,y] corners TL,TR,BR,BL; "
            "nearest|bilinear only, mild convex perspective. Maps full layer bounds (>=4x4); "
            "source and corners must fit the canvas. Canvas fixed; Background becomes normal.",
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


def _warp_targets(command, state, active, snapshot):
    """Only inspect editor-owned metadata; no trust in a client-supplied path."""
    _check(state["selectedLayers"] == [active["id"]] and state["activeLayer"] == active["id"]
           and not state["hasSelection"] and not state["quickMask"]
           and state["channels"]["target"] == {"kind": "composite"},
           "Select one top-level pixel layer with no selection or channel target")
    _check(isinstance(snapshot, Path) and snapshot.name == state.get("path")
           and snapshot.name.endswith(f"-v{state['revision']}.pcraft"), "Inspect current geometry first")
    with zipfile.ZipFile(snapshot) as z:
        doc, _ = _document(z, state)
    _check(doc["selection"] is None and doc.get("quick_mask") is None
           and doc.get("timeline") is None, "Cannot warp a selection, Quick Mask or timeline")
    if command == ANGLE:
        # mode_cmds.rs::rotate_arbitrary clears guides and moves locked layers.
        _check(doc["guides"] == {"horizontal": [], "vertical": []} and not doc["channels"]
               and not state["channels"]["alpha"], "Arbitrary rotation excludes guides and extra channels")
    roots = state["layers"]
    _check(active in roots and [r["id"] for r in roots] == [r["id"] for r in reversed(doc["layers"])],
           "Require matching top-level layers")
    bounds = []
    for index, (row, stored) in enumerate(zip(reversed(roots), doc["layers"])):
        if command == AFFINE and row["id"] != active["id"]:
            continue
        locks = stored["locks"]
        # doc/src/lib.rs:668,1091: the native Background has both these locks.
        background = index == 0 and locks["transparency"] and locks["position"] and not stored["clipped"]
        _check(row["kind"] == "Pixel" and stored["content"]["kind"] == "raster"
               and not row["clipped"] and row["linkGroup"] is None
               and not row["hasMask"] and not row["hasVectorMask"]
               and stored["mask"] is None and stored.get("vector_mask") is None
               and not stored["effects"]["items"] and not stored.get("video")
               and not locks["all"] and not locks["pixels"] and not locks["artboard"]
               and (background or not (locks["position"] or locks["transparency"])),
               "Only unlocked, unlinked top-level pixel layers without masks, clipping or effects")
        box = row["bounds"]
        _check(isinstance(box, list) and len(box) == 4
               and all(type(n) is int and abs(n) <= MAX_SIDE for n in box)
               and min(box[2:]) >= 0, "Unverified or oversized source bounds")
        if box[2] and box[3]:
            bounds.append(box)
    _check(bounds and sum(w*h for _, _, w, h in bounds) <= MAX_EXPORT_PIXELS,
           "Nothing to transform or aggregate input exceeds 36 MP")
    return bounds


def _warp_budget(boxes, matrix, interpolation, canvas, *, layer):
    # algo/src/transform.rs::corner_bounds includes a pixel for filter support.
    a, b, c, d, e, f = matrix
    total = 0
    pad = 1
    # Bicubic reduction first scales the source, rounding each edge outward
    # by <1 reduced pixel, then divides the map by that reduction factor.
    scale = sqrt(abs(a*d-b*c))
    if interpolation == "bicubic" and scale < 1:
        pad += ceil(max(abs(a)+abs(c), abs(b)+abs(d))/scale)
    for x, y, w, h in boxes:
        corners = [(i, j) for i in (x, x+w) for j in (y, y+h)]
        mapped = [(a*i+c*j+e, b*i+d*j+f) for i, j in corners]
        xs, ys = zip(*mapped)
        rw = ceil(max(xs))-floor(min(xs))+2*pad
        rh = ceil(max(ys))-floor(min(ys))+2*pad
        total += rw*rh
        _check(max(rw, rh) <= MAX_SIDE and total <= MAX_EXPORT_PIXELS,
               "Warped layer bounds exceed adapter side or aggregate pixel budget")
        if layer:
            _check(0 <= sum(xs)/4 < canvas[0] and 0 <= sum(ys)/4 < canvas[1],
                   "Keep the transformed content centre on the canvas")
            if interpolation == "nearest":
                _check(any(max(abs(i-u), abs(j-v)) >= .5 for (i, j), (u, v) in zip(corners, mapped)),
                       "Subpixel displacement would not change nearest samples")


def _quad_rect(quad, box, canvas):
    """Verify the native rect→quad map on the source AND the filter margins.

    Limit to nearest/bilinear: native bicubic can pre-resize the input, which
    rounds the source frame outward and changes the required horizon checks.
    """
    x, y, w, h = box
    cw, ch = canvas
    _check(w >= 4 and h >= 4 and 0 <= x <= cw-w and 0 <= y <= ch-h,
           "Quad requires full layer bounds inside the canvas, minimum 4x4")
    _check(isinstance(quad, list) and len(quad) == 4 and all(
        isinstance(pt, list) and len(pt) == 2 and all(type(v) is int for v in pt)
        and 0 <= pt[0] <= cw and 0 <= pt[1] <= ch for pt in quad),
        "Expected four in-canvas integer [x,y] corners")
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = quad
    _check(max(x0, x3) < min(x1, x2) and max(y0, y1) < min(y2, y3),
           "Order unambiguous corners top-left, top-right, bottom-right, bottom-left")
    for i, (u, v) in enumerate(quad):
        a, b = quad[i-2]
        c, d = quad[i-1]
        _check((c-a)*(v-d) > (d-b)*(u-c), "Quad must be strictly convex, clockwise on screen")
    _check(quad != [[x, y], [x+w, y], [x+w, y+h], [x, y+h]], "Identity quad")
    xs, ys = zip(*quad)
    # Native corner_bounds rounds out, then pads by one. Reserve an extra
    # pixel on each side in case evaluating an integer corner differs by ulps.
    left, right, top, bottom = min(xs)-2, max(xs)+2, min(ys)-2, max(ys)+2
    _check(max(right-left, bottom-top) <= MAX_SIDE and (right-left)*(bottom-top) <= MAX_EXPORT_PIXELS,
           "Padded quad exceeds adapter budget")

    # Same square_to_quad as algo/src/transform.rs, in layer-local coordinates.
    # H = [[a,b,c],[d,e,f],[g,k,1]] maps (u,v,1) to (X*W,Y*W,W).
    sx, sy = x0-x1+x2-x3, y0-y1+y2-y3
    dx1, dx2, dy1, dy2 = x1-x2, x3-x2, y1-y2, y3-y2
    den = dx1*dy2-dx2*dy1
    _check(den != 0, "Singular quad")
    gu, kv = (sx*dy2-dx2*sy)/den, (dx1*sy-sx*dy1)/den
    a, b, c = (x1-x0+gu*x1)/w, (x3-x0+kv*x3)/h, x0
    d, e, f = (y1-y0+gu*y1)/w, (y3-y0+kv*y3)/h, y0
    g, k = gu/w, kv/h
    det = a*(e-f*k)-b*(d-f*g)+c*(d*k-e*g)
    _check(det > 1e-8, "Singular projective transform")

    # W and inverse W are affine; bounding all four corners bounds each
    # entire rectangle, including the native +/-1 source sampling footprint.
    corners = [(u, v) for u in (-1, w+1) for v in (-1, h+1)]
    ws = [1+g*u+k*v for u, v in corners]
    _check(min(ws) >= .25, "Forward projective horizon too close to source")
    for u in (left, right):
        for v in (top, bottom):
            inv_w = ((d*k-e*g)*u+(b*g-a*k)*v+a*e-b*d)/det
            _check(.25 <= inv_w <= 4, "Inverse projective horizon too close to output")
    _check(max(ws) <= 4, "Excessive perspective variation")

    # J = N/W². N is affine, so its spectral norm is bounded by the
    # largest corner norm. det(J)=det(H)/W³ then also bounds ||J^-1||.
    for u, v in corners:
        p, q = a-c*g+(a*k-b*g)*v, b-c*k+(b*g-a*k)*u
        r, s = d-f*g+(d*k-e*g)*v, e-f*k+(e*g-d*k)*u
        norm = (hypot(p+s, q-r)+hypot(p-s, q+r))/2
        _check(norm <= 4*min(ws)**2 and norm <= 4*det*min(ws),
               "Quad exceeds conservative local 0.25..4 scale limits")
    return [x, y, x+w, y+h]


def _warp(command, p, state, active, snapshot):
    quad = command == AFFINE and "quad" in p
    keys = {"angle", "direction", "interpolation"} if command == ANGLE else {
        "quad" if quad else "matrix", "interpolation"}
    _check(p.keys() == keys and p["interpolation"] in ("nearest", "bilinear", "bicubic"),
           "Require explicit geometry and interpolation")
    w, h = state["width"], state["height"]
    _check(max(w, h) <= MAX_SIDE and w*h <= MAX_EXPORT_PIXELS, "Input canvas too large")
    if command == ANGLE:
        value = p["angle"]
        _check(type(value) in (int, float) and .01 <= value <= 179.99 and p["direction"] in ("cw", "ccw"),
               "Require 0.01..179.99 degrees and cw or ccw")
        # Native mode_cmds.rs parses f32 before computing rotated_size in f64.
        deg, = unpack("f", pack("f", value))
        _check(deg != 90, "Use a lossless fixed 90-degree turn")
        theta = radians(deg if p["direction"] == "cw" else -deg)
        c, s = cos(theta), sin(theta)
        nw = ceil(w*abs(c)+h*abs(s)-1e-6)
        nh = ceil(w*abs(s)+h*abs(c)-1e-6)
        _check(max(nw, nh) <= MAX_SIDE and nw*nh <= MAX_EXPORT_PIXELS,
               "Rotated canvas exceeds adapter budget")
        matrix = [c, s, -s, c, nw/2-(c*w/2-s*h/2), nh/2-(s*w/2+c*h/2)]
    elif quad:
        _check(p["interpolation"] != "bicubic", "Quad supports nearest or bilinear only")
    else:
        matrix = p["matrix"]
        _check(isinstance(matrix, list) and len(matrix) == 6
               and all(type(n) in (int, float) and abs(n) <= MAX_SIDE for n in matrix),
               "Expected a bounded [a,b,c,d,e,f] matrix")
        a, b, c, d, e, f = matrix
        # Singular values bound expansion and contraction in *every* direction.
        u, v = hypot(a+d, b-c), hypot(a-d, b+c)
        _check(abs(u-v)/2 >= .25 and (u+v)/2 <= 4, "Require axis scales between 0.25 and 4")
        _check(max(abs(a-1), abs(b), abs(c), abs(d-1), abs(e), abs(f)) >= 1e-9,
               "Identity transform")
    try:
        boxes = _warp_targets(command, state, active, snapshot)
    except Rejected:
        raise
    except (OSError, zipfile.BadZipFile, ValueError, TypeError, KeyError, IndexError,
            AttributeError, OverflowError, RecursionError) as exc:
        raise Rejected("Could not verify native geometry snapshot") from exc
    if quad:
        _check(len(boxes) == 1, "Expected one source layer")
        rect = _quad_rect(p["quad"], boxes[0], (w, h))
        return {**p, "layer": active["id"], "target": "pixels", "rect": rect}
    _warp_budget(boxes, matrix, p["interpolation"], (w, h), layer=command == AFFINE)
    if command == ANGLE:
        return dict(p)
    return {**p, "layer": active["id"], "target": "pixels"}


def _changed(k, previous, requested):
    if k in ("opacity", "fill") and _fraction(previous):
        # Native layer fractions are f32: JSON 0.1 inspects as 0.10000000149...
        return pack("f", previous) != pack("f", requested)
    return previous != requested


def parameters(command, p, state, active, snapshot=None):
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict))
    if command in (ANGLE, AFFINE):
        return _warp(command, p, state, active, snapshot)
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
