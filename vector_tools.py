"""One native, closed polygon mask on an active top-level pixel layer.

PhotoCraft 0.10.0 vector_cmds.rs silently replaces an existing vector mask
on add, defaults malformed path fields and interprets invert as a toggle.
Avoid those forms; use only an editor-owned observation for lock and path
metadata unavailable in doc.inspect. Never rasterize, infer, or flatten.
"""
import zipfile
from pathlib import Path
from struct import pack

from masks import _document, _records
from stdio import Rejected

ADD = "layer.vectorMask.add"
EDIT = "layer.vectorMask.edit"
_PATH = 'path={"subpaths":[{"knots":[[x,y],...]}]}: one simple polygon, 3..128 distinct ' \
        'integer document points inside canvas incl. edges, no collinear turns or repeated closure.'
ACTIONS = {
    ADD: "Active pixel layer without a vector mask. Required " + _PATH,
    EDIT: "Active pixel layer with a simple polygon mask. Set enabled/linked bool, density 0..100%, "
          "feather 0..1000 px or replace entire " + _PATH,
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


def _polygon(points, state):
    _check(isinstance(points, list) and 3 <= len(points) <= 128, "Expected 3..128 polygon vertices")
    for p in points:
        _check(isinstance(p, list) and len(p) == 2 and all(type(n) is int for n in p)
               and 0 <= p[0] <= state["width"] and 0 <= p[1] <= state["height"],
               "Expected integer document [x,y] pairs inside the canvas")
    _check(len(set(map(tuple, points))) == len(points), "Repeated polygon vertex")
    edges = list(zip(points, points[1:]+points[:1]))
    for i, (a, b) in enumerate(edges):
        _check(_turn(points[i-1], a, b), "Collinear polygon turn")
        for j in range(i+2, len(edges)):
            if i == 0 and j == len(edges)-1:
                continue
            _check(not _cross(a, b, *edges[j]), "Self-intersecting polygon")
    # One nonzero-fill contour is unchanged by cycling or reversing the knots.
    k = points.index(min(points))
    ring = points[k:]+points[:k]
    return min(ring, ring[:1]+ring[:0:-1])


def _stored_polygon(path, state):
    reason = "Only simple, non-inverted integer polygon masks are editable"
    _check(path["inverted"] is False and path["fill_rule"] == "NonZero"
           and len(path["subpaths"]) == 1, reason)
    sub = path["subpaths"][0]
    _check(sub["closed"] is True and sub["op"] == "Combine" and 3 <= len(sub["knots"]) <= 128, reason)
    points = []
    for knot in sub["knots"]:
        anchor = knot["anchor"]
        _check(anchor == knot["in_ctrl"] == knot["out_ctrl"] and knot["smooth"] is False, reason)
        xy = [anchor["x"], anchor["y"]]
        _check(all(type(v) in (float, int) and int(v) == v for v in xy), reason)
        points.append(list(map(int, xy)))
    return _polygon(points, state)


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
    row, = (item for item in doc["layers"] if item["id"] == active["id"])
    _check(row["content"]["kind"] == "raster" and row["name"] == active["name"]
           and row["locks"]["all"] is False and row["locks"]["pixels"] is False,
           "Expected an unlocked top-level pixel layer")
    mask = row.get("vector_mask")
    if mask is None:
        return None
    return dict(path=_stored_polygon(mask["path"], state), enabled=mask["enabled"],
                linked=mask["linked"], density=mask["density"], feather=mask["feather"])


def parameters(command, p, state, active, snapshot=None):
    """Return native arguments only. Snapshot is a trusted internal Path, not a tool argument."""
    _check(isinstance(command, str) and command in ACTIONS and isinstance(p, dict))
    _check(active.get("kind") == "Pixel" and state["selectedLayers"] == [active["id"]]
           and active["id"] == state["activeLayer"] and not state.get("quickMask"),
           "Select one pixel layer outside Quick Mask")
    _check(active.get("hasVectorMask") is (command == EDIT),
           "Add requires no vector mask; edit requires an existing vector mask")
    if command == ADD:
        _check(p.keys() == {"path"}, "Add requires an explicit polygon path only")
    else:
        _check(p and p.keys() <= {"path", "enabled", "linked", "density", "feather"})
    normalized = dict(p)
    if "path" in p:
        path = p["path"]
        _check(isinstance(path, dict) and path.keys() == {"subpaths"})
        subs = path["subpaths"]
        _check(isinstance(subs, list) and len(subs) == 1 and isinstance(subs[0], dict)
               and subs[0].keys() == {"knots"}, "Expected one explicit polygon")
        normalized["path"] = _polygon(subs[0]["knots"], state)
    for key in ("enabled", "linked"):
        _check(key not in p or type(p[key]) is bool)
    for key, maximum in (("density", 100), ("feather", 1000)):
        if key in p:
            _check(type(p[key]) in (int, float) and 0 <= p[key] <= maximum)
            normalized[key] = p[key]/100 if key == "density" else p[key]
    try:
        current = _current(snapshot, state, active)
        if command == EDIT:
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
    return {**p, "layer": active["id"]}
