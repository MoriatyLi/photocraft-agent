"""Bounded native vector masks on pixels, adjustments and groups.

PhotoCraft 0.10.0 vector_cmds.rs silently replaces an existing vector mask
on add, defaults malformed path fields and interprets invert as a toggle.
Validate the compact syntax from vector_cmds.rs::parse_path against the
editor-owned observation. No flattening: only PhotoCraft evaluates curves,
fill rules and ordered boolean operations.
"""
import zipfile
import layer_tree
from pathlib import Path
from struct import pack

from masks import _document, _records
from stdio import Rejected

ADD = "layer.vectorMask.add"
EDIT = "layer.vectorMask.edit"
_OPS = ("combine", "subtract", "intersect", "exclude")
_RULES = {"NonZero": "nonzero", "EvenOdd": "evenodd"}
_PATH = ('path={"subpaths":[{"knots":[[x,y],...]}]}, optional path.fillRule nonzero|evenodd, '
         'path.inverted bool. 1..16 closed subpaths; first op combine (default), subsequent '
         'op required: combine|subtract|intersect|exclude. Each has 3..128 knots, 256 total. '
         'Use [x,y] or {anchor:[x,y],in?:[x,y],out?:[x,y],smooth?:bool} with an absolute handle. '
         'Integer canvas points incl. edges; simple anchor polygon, no collinear turns or repeated closure.')
ACTIONS = {
    ADD: "Active pixel, group or adjustment layer without a vector mask. Required " + _PATH,
    EDIT: "Active pixel, group or adjustment layer with a vector mask. Set enabled/linked bool, density 0..100%, "
          "feather 0..1000 px, inverted bool (absolute, without path) or replace entire path "
          "(see add; specify path.inverted when replacing complex geometry).",
}


def _check(condition, why="Invalid vector mask parameters"):
    if not condition:
        raise Rejected(why)


def _turn(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _cross(a, b, c, d):
    # Closed intervals: touching an unrelated edge is not simple either.
    for i in (0, 1):
        if (max(a[i], b[i]) < min(c[i], d[i]) or max(c[i], d[i]) < min(a[i], b[i])):
            return False
    return (_turn(a, b, c)*_turn(a, b, d) <= 0 and
            _turn(c, d, a)*_turn(c, d, b) <= 0)


def _point(p, state, stored):
    if stored:
        _check(isinstance(p, dict) and p.keys() == {"x", "y"})
        p = [p["x"], p["y"]]
        _check(all(type(v) is int or type(v) is float and v.is_integer() for v in p))
        p = list(map(int, p))
    _check(isinstance(p, list) and len(p) == 2 and all(type(n) is int for n in p)
           and 0 <= p[0] <= state["width"] and 0 <= p[1] <= state["height"],
           "Expected integer document [x,y] pairs inside the canvas")
    return tuple(p)


def _knot(knot, state, stored):
    if not stored and isinstance(knot, list):
        a = _point(knot, state, False)
        return a, a, a, False
    _check(isinstance(knot, dict))
    if stored:
        _check(knot.keys() == {"anchor", "in_ctrl", "out_ctrl", "smooth"})
    else:
        _check("anchor" in knot and knot.keys() <= {"anchor", "in", "out", "smooth"}
               and ("in" in knot or "out" in knot), "A curve knot requires an anchor and handle")
    smooth = knot.get("smooth", False)
    _check(type(smooth) is bool)
    a = _point(knot["anchor"], state, stored)
    incoming = _point(knot["in_ctrl"] if stored else knot.get("in", knot["anchor"]), state, stored)
    outgoing = _point(knot["out_ctrl"] if stored else knot.get("out", knot["anchor"]), state, stored)
    return a, incoming, outgoing, smooth


def _ring(knots):
    # Guard the anchor polygon, not the rendered Beziers. Curve crossings
    # are handled by the native fill rule; no polygon approximation is sent.
    points = [k[0] for k in knots]
    _check(len(set(points)) == len(points), "Repeated polygon vertex")
    edges = list(zip(points, points[1:]+points[:1]))
    for i, (a, b) in enumerate(edges):
        _check(_turn(points[i-1], a, b), "Collinear polygon turn")
        for j in range(i+2, len(edges)):
            if i == 0 and j == len(edges)-1:
                continue
            _check(not _cross(a, b, *edges[j]), "Self-intersecting polygon")
    # Each contour is a separate component (no native 'join' here). Reversal
    # requires swapping the incoming and outgoing handles at every anchor.
    k = points.index(min(points))
    ring = tuple(knots[k:]+knots[:k])
    reverse = tuple((a, o, i, s) for a, i, o, s in ring[:1]+ring[:0:-1])
    return min(ring, reverse)


def _path(path, state, *, stored=False):
    _check(isinstance(path, dict))
    if stored:
        _check(path.keys() == {"subpaths", "fill_rule", "inverted"})
        rule = _RULES.get(path["fill_rule"])
    else:
        _check("subpaths" in path and path.keys() <= {"subpaths", "fillRule", "inverted"})
        rule = path.get("fillRule", "nonzero")
    inverted = path.get("inverted", False)
    _check(rule in _RULES.values() and type(inverted) is bool)
    subs = path["subpaths"]
    _check(isinstance(subs, list) and 1 <= len(subs) <= 16, "Expected 1..16 subpaths")
    components = []
    total = 0
    for index, sub in enumerate(subs):
        _check(isinstance(sub, dict) and "knots" in sub and sub.keys() <= {"knots", "op", "closed"})
        _check(sub.get("closed", not stored) is True, "Only closed subpaths are supported")
        op = sub.get("op", None if index or stored else "combine")
        if stored:
            _check(op in tuple(o.title() for o in _OPS))
            op = op.lower()
        _check(op in _OPS and (index or op == "combine"),
               "First subpath must combine; subsequent operations must be explicit")
        knots = sub["knots"]
        _check(isinstance(knots, list) and 3 <= len(knots) <= 128,
               "Expected 3..128 knots per subpath")
        total += len(knots)
        _check(total <= 256, "Expected at most 256 knots in the mask")
        components.append((op, _ring([_knot(k, state, stored) for k in knots])))
    return rule, inverted, tuple(components)


def _simple(path):
    rule, inverted, components = path
    return (not inverted and rule == "nonzero" and len(components) == 1
            and all(a == i == o and not smooth for a, i, o, smooth in components[0][1]))


def _current(snapshot, state, active):
    # Editor has already checked document identity, single selection and
    # revision. The archive format itself carries no session revision.
    _check(isinstance(snapshot, Path) and snapshot.name == state.get("path")
           and snapshot.name.endswith(f"-v{state['revision']}.pcraft"),
           "Inspect the current document before editing a vector mask")
    with zipfile.ZipFile(snapshot) as z:
        doc, _ = _document(z, state)
    # Compare layer sets and live mask flags. No tile decoding or engine call.
    for _ in _records(doc, state):
        pass
    rows = layer_tree.hierarchy(doc["layers"], stored=True)
    row, parents, index = rows[active["id"]]
    _check((parents,index) == layer_tree.hierarchy(state["layers"])[active["id"]][1:])
    layer_tree.unlocked_path(rows, parents)
    kinds = {"Pixel":"raster","Group":"group","Adjustment":"adjustment"}
    _check(row["content"]["kind"] == kinds[active["kind"]] and row["name"] == active["name"]
           and row["locks"]["all"] is False and row["locks"]["pixels"] is False,
           "Expected an unlocked layer")
    mask = row.get("vector_mask")
    if mask is None:
        return None
    _check(type(mask["enabled"]) is bool and type(mask["linked"]) is bool
           and type(mask["density"]) in (int, float) and 0 <= mask["density"] <= 1
           and type(mask["feather"]) in (int, float) and 0 <= mask["feather"] <= 1000)
    path = _path(mask["path"], state, stored=True)
    return dict(path=path, inverted=path[1], enabled=mask["enabled"],
                linked=mask["linked"], density=mask["density"], feather=mask["feather"])


def parameters(command, p, state, active, snapshot=None):
    """Return native arguments only. Snapshot is a trusted internal Path, not a tool argument."""
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict))
    _check(active.get("kind") in ("Pixel","Group","Adjustment") and state["selectedLayers"] == [active["id"]]
           and active["id"] == state["activeLayer"] and not state.get("quickMask"),
           "Select one supported layer outside Quick Mask")
    _check(active.get("hasVectorMask") is (command == EDIT),
           "Add requires no vector mask; edit requires an existing vector mask")
    if command == ADD:
        _check(p.keys() == {"path"}, "Add requires an explicit vector path only")
    else:
        _check(p and p.keys() <= {"path", "enabled", "linked", "density", "feather", "inverted"})
        _check(not ("path" in p and "inverted" in p), "Set path.inverted when providing a path")
    normalized = dict(p)
    native = {**p, "layer": active["id"]}
    if "path" in p:
        normalized["path"] = _path(p["path"], state)
    for key in ("enabled", "linked", "inverted"):
        _check(key not in p or type(p[key]) is bool)
    for key, maximum in (("density", 100), ("feather", 1000)):
        if key in p:
            _check(type(p[key]) in (int, float) and 0 <= p[key] <= maximum)
            normalized[key] = p[key]/100 if key == "density" else p[key]
    try:
        current = _current(snapshot, state, active)
        _check((current is not None) == (command == EDIT), "Snapshot mask state changed")
        if command == EDIT:
            if "path" in p and not _simple(current["path"]):
                _check("inverted" in p["path"], "Replacing complex geometry requires explicit path.inverted")
            if "inverted" in p:
                # Native invert is an unconditional toggle, not a desired state.
                # Compute the delta only under the editor's verified revision.
                if native.pop("inverted") != current["inverted"]:
                    native["invert"] = True
            # Stored unit density and feather are native f32, serialized as decimals.
            def differs(key, value):
                old = current[key]
                if key in ("density", "feather"):
                    return pack("f", old) != pack("f", value + 0.0)
                return value != old
            _check(any(differs(k, v) for k, v in normalized.items()), "Vector mask already matches")
    except Rejected:
        raise
    except (OSError, zipfile.BadZipFile, ValueError, TypeError, KeyError,
            IndexError, AttributeError, OverflowError, RecursionError) as exc:
        raise Rejected("Could not verify the current vector mask snapshot") from exc
    return native
