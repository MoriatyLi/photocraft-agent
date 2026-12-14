"""Validate bounded native retouching strokes for the 0.10.0 headless engine.

All brush coordinates are in *document* pixels, never thumbnail coordinates.
Source under the first point. Paint on a duplicate, or on a blank top layer
with explicit sampling of the visible composite. Keep the base untouched.
"""
import math

import layer_tree
from stdio import Rejected


NEW = "layer.new.layer"
CLONE = "paint.cloneStamp"
HEAL = "paint.healingBrush"
SPOT = "paint.spotHealing"
NESTED_EDITS = frozenset((CLONE, HEAL, SPOT))
_TYPES = ("proximityMatch", "contentAware", "createTexture")
_COMMON = ("RGB8 non-base pixel layer; target=pixels, "
           "points=[[x,y,pressure 0..1],...] in document px, size 1..256 px, hardness 0..100%. "
           "Optional opacity/flow/spacing 1..100%. Nested: composite on a blank layer or current on a full-canvas "
           "Normal working copy at the top of unlocked Pass Through groups above a pixel base. ")
_SAMPLE = ("source=[sx,sy] under first point, sampleLayer=current (default), "
           "currentAndBelow or all (cross-layer requires a plain top working layer).")
ACTIONS = {
    NEW: "Blank Normal working layer above selected top layer. Optional name. "
         "Then explicitly sample below for clone/heal, or sampleAllLayers=true for spot healing.",
    CLONE: _COMMON + "Optional mode normal/multiply/screen, aligned bool. Clone: " + _SAMPLE,
    HEAL: _COMMON + "Heal: " + _SAMPLE,
    SPOT: _COMMON + "Spot heal; type=" + "|".join(_TYPES) +
          "; sampleAllLayers bool (default false, true requires a plain top working layer).",
}


def _check(ok, msg="Invalid retouch parameters"):
    if not ok:
        raise Rejected(msg)


def _number(v, low, high):
    return type(v) in (int, float) and low <= v <= high


def _nested_target(state, snapshot, live, layer, parents, cross):
    """Use the editor-owned snapshot: doc.inspect omits all layer locks."""
    base = state["layers"][-1]
    bounds = [0, 0, state["width"], state["height"]]
    if cross:
        _check(live[layer][0].get("bounds") == [0,0,0,0],
               "Use current-layer sampling or start on a blank nested layer")
    _check(base["kind"] == "Pixel" and base["visible"] and base["bounds"] == bounds
           and base["opacity"] > 0 and base["fill"] > 0
           and (cross or live[layer][0].get("bounds") == bounds),
           "Nested retouch requires a full-canvas working copy above a visible pixel base")
    _check(state.get("channels", {}).get("target") == {"kind": "composite"}
           and not any(state.get(k) for k in ("layerMaskView", "isolatedLayers", "timeline", "symmetry")),
           "Use composite channels without isolation, timeline, mask view or symmetry")
    rows = layer_tree._movement_snapshot(state, snapshot, live)
    for key in (*parents, layer):
        row, _, index = live[key]
        saved = rows[key][0]
        locks = saved.get("locks")
        _check(isinstance(locks, dict) and all(locks.get(k) is False
               for k in ("all", "pixels", "position", "transparency", "artboard")),
               "Nested working layer or ancestor is locked")
        group = key != layer
        _check(index == 0 and row.get("visible") is True and row["opacity"] == row["fill"] == 1
               and row.get("kind") == ("Group" if group else "Pixel")
               and row.get("blend") == ("Pass Through" if group else "Normal")
               and not any(row.get(k) for k in ("clipped", "hasMask", "hasVectorMask", "linkGroup"))
               and saved["content"].get("kind") == ("group" if group else "raster")
               and saved["content"].get("artboard") is None
               and saved.get("video") is None and not saved.get("effects", {}).get("items"),
               "Use a plain Normal working copy at the top of visible, unmasked Pass Through groups")


def parameters(command, p, state, active, snapshot=None):
    """Bind a single native stroke to the checked target; never rasterize implicitly."""
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict))
    _check(state["mode"] == "Rgb" and state["depth"] == 8 and not state.get("quickMask"),
           "Retouch requires RGB8 outside Quick Mask")
    layer = active["id"]
    _check(state["activeLayer"] == layer and state["selectedLayers"] == [layer]
           and active["visible"] and active["opacity"] > 0 and active["fill"] > 0,
           "Select one visible layer")
    if command == NEW:
        _check(p.keys() <= {"name"}, "Only a new layer name is accepted")
        name = p.get("name", "Retouch")
        _check(isinstance(name, str) and 0 < len(name) <= 96
               and name.isprintable() and name.strip(), "Invalid working layer name")
        _check(state["layers"][0]["id"] == layer and not active.get("clipped")
               and active["kind"] in ("Pixel", "Smart Object", "Adjustment"),
               "Select an unclipped top pixel, smart object, or adjustment layer")
        return dict(name=name, position="above", clipToPrevious=False,
                    mode="Normal", opacity=1, fillNeutral=False)
    _check(active["kind"] == "Pixel", "Select a visible pixel layer")
    _check(len(state["layers"]) > 1 and state["layers"][-1]["id"] != layer,
           "Preserve the base: create a working layer or duplicate before retouching")
    required = {"target", "points", "size", "hardness", "type" if command == SPOT else "source"}
    sample_key = "sampleAllLayers" if command == SPOT else "sampleLayer"
    if command == CLONE:
        _check(p.get("mode","normal") in ("normal","multiply","screen"), "Invalid clone blend")
        _check(type(p.get("aligned",True)) is bool, "Invalid clone alignment")
        required = required | ({"mode","aligned"} & p.keys())
    _check(required <= p.keys() <= required | {"opacity", "flow", "spacing", sample_key}
           and p["target"] == "pixels", "Require explicit pixel target and stroke settings")
    if command == SPOT:
        cross = p.get(sample_key, False)
        _check(type(cross) is bool, "sampleAllLayers must be boolean")
    else:
        sample = p.get(sample_key, "current")
        _check(sample in ("current", "currentAndBelow", "all"), "Unsupported sampling mode")
        cross = sample != "current"
    live = layer_tree.hierarchy(state["layers"])
    _check(layer in live and live[layer][0] == active, "Target differs from the live layer tree")
    parents = live[layer][1]
    if parents:
        _nested_target(state, snapshot, live, layer, parents, cross)
    elif cross:
        # Restrict both composite modes to the top of a flat stack: no accidental
        # double application of visible adjustments above the retouching layer.
        layers = state["layers"]
        _check(layers[0]["id"] == layer and active.get("blend") == "Normal"
               and active["opacity"] == active["fill"] == 1
               and not any(active.get(k) for k in ("clipped", "hasMask", "hasVectorMask"))
               and all(row["kind"] in ("Pixel", "Smart Object", "Adjustment") for row in layers)
               and any(row.get("visible") and row["kind"] in ("Pixel", "Smart Object")
                       and row.get("opacity", 0) > 0 and row.get("fill", 0) > 0
                       and row.get("bounds") != [0, 0, 0, 0] for row in layers[1:]),
               "Composite sampling requires an unmasked Normal top layer above visible content")
    else:
        _check(active.get("bounds") != [0, 0, 0, 0],
               "Empty layer: explicitly sample below or use a populated duplicate")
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
        result["sampleAllLayers"] = cross
    else:
        src = p["source"]
        _check(isinstance(src, list) and len(src) == 2
               and _number(src[0], 0, state["width"]) and _number(src[1], 0, state["height"]),
               "Use source=[sx,sy] in document pixels")
        dx, dy = src[0] - points[0][0], src[1] - points[0][1]
        _check(math.hypot(dx, dy) >= 1 and all(inside(x + dx, y + dy) for x, y, _ in points),
               "Sample a distinct source and keep the translated stroke inside the image")
        result.update(sampleLayer=sample, aligned=p.get("aligned",True), mode=p.get("mode","normal"))
    return result
