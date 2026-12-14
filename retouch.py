"""Validate bounded native retouching strokes for the 0.10.0 headless engine.

All brush coordinates are in *document* pixels, never thumbnail coordinates.
Source under the first point, current layer only. The selected layer is
modified; keep a base layer and use a duplicate or a checkpoint first.
"""
import math

from stdio import Rejected


CLONE = "paint.cloneStamp"
HEAL = "paint.healingBrush"
SPOT = "paint.spotHealing"
_TYPES = ("proximityMatch", "contentAware", "createTexture")
_COMMON = ("RGB8 non-base pixel layer (duplicate first); target=pixels, "
           "points=[[x,y,pressure 0..1],...] in document px, size 1..256 px, hardness 0..100%. "
           "Optional opacity/flow/spacing 1..100%. ")
ACTIONS = {
    CLONE: _COMMON + "Clone from source=[sx,sy] under first point, current layer.",
    HEAL: _COMMON + "Heal from source=[sx,sy] under first point, current layer.",
    SPOT: _COMMON + "Spot heal; type=" + "|".join(_TYPES) + ", current layer.",
}


def _check(ok, msg="Invalid retouch parameters"):
    if not ok:
        raise Rejected(msg)


def _number(v, low, high):
    return type(v) in (int, float) and low <= v <= high


def parameters(command, p, state, active):
    """Bind a single native stroke to the checked target; never rasterize implicitly."""
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict))
    _check(state["mode"] == "Rgb" and state["depth"] == 8 and not state.get("quickMask"),
           "Retouch requires RGB8 outside Quick Mask")
    layer = active["id"]
    _check(state["activeLayer"] == layer and state["selectedLayers"] == [layer]
           and active["kind"] == "Pixel" and active["visible"]
           and active["opacity"] > 0 and active["fill"] > 0,
           "Select one visible pixel layer")
    _check(len(state["layers"]) > 1 and state["layers"][-1]["id"] != layer,
           "Preserve the base: duplicate the layer before retouching")
    required = {"target", "points", "size", "hardness", "type" if command == SPOT else "source"}
    _check(required <= p.keys() <= required | {"opacity", "flow", "spacing"}
           and p["target"] == "pixels", "Require explicit pixel target and stroke settings")
    size, spacing = p["size"], p.get("spacing", 20)
    _check(_number(size, 1, 256) and _number(p["hardness"], 0, 100)
           and all(_number(p.get(k, 100), 1, 100) for k in ("opacity", "flow", "spacing")),
           "Size 1..256 px, hardness 0..100%, opacity/flow/spacing 1..100%")
    points = p["points"]
    _check(isinstance(points, list) and 1 <= len(points) <= 512,
           "Use 1..512 pressure points")

    # Keep the full source footprint inside the raster, including interpolation.
    margin = math.ceil(size / 2) + 1

    def inside(x, y):
        return (margin <= x < state["width"] - margin and
                margin <= y < state["height"] - margin)

    for pt in points:
        _check(isinstance(pt, list) and len(pt) == 3
               and _number(pt[0], 0, state["width"]) and _number(pt[1], 0, state["height"])
               and _number(pt[2], 0, 1) and inside(pt[0], pt[1]),
               "Use in-bounds [x,y,pressure] triples with room for the brush")
    _check(any(pt[2] > 0 for pt in points), "Stroke has no pressure")
    length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))
    # Do not accept arbitrarily long walks or very dense, large dabs in one RPC.
    dabs = len(points) + math.ceil(length / (size * spacing / 100))
    _check(length <= 4096 and dabs <= 8192 and dabs * size ** 2 <= 32_000_000,
           "Retouch stroke too dense; split it or increase spacing")
    result = {"spacing": 20, "opacity": 100, "flow": 100, **p, "layer": layer}
    if command == SPOT:
        _check(p["type"] in _TYPES, "Unsupported spot-healing type")
        result["sampleAllLayers"] = False
    else:
        src = p["source"]
        _check(isinstance(src, list) and len(src) == 2
               and _number(src[0], 0, state["width"]) and _number(src[1], 0, state["height"]),
               "Use source=[sx,sy] in document pixels")
        dx, dy = src[0] - points[0][0], src[1] - points[0][1]
        _check(math.hypot(dx, dy) >= 1 and all(inside(x + dx, y + dy) for x, y, _ in points),
               "Sample a distinct source and keep the translated stroke inside the image")
        result.update(sampleLayer="current", aligned=True, mode="normal")
    return result
