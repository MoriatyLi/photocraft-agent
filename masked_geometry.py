"""Opt-in linked-mask route for PhotoCraft 0.10.0 edit.transform.

engine/src/transform_cmds.rs::apply_transform warps layer pixels and linked
pixel masks separately; linked vector anchors AND handles are mapped natively.
Use integer axis maps only, so nearest texels and transformed vector boundaries
stay on a common grid. No path rewriting, relinking or targeted-mask fallback.
"""
import hashlib
from pathlib import Path
import subprocess
import zipfile

from PIL import ImageOps

import geometry_tools as geometry
from masks import SIDE, _document, _records, surface
from stdio import Rejected
from vector_tools import _path
from vision import MAX_EXPORT_PIXELS

AFFINE = geometry.AFFINE
HELP = (" Masked alternative: maskPolicy='moveLinked', interpolation='nearest', integer matrix "
        "[a,b,c,d,e,f]. Translate, reflect, quarter-turn or enlarge 1..4x per axis "
        "(one nonzero per row/column). Every mask must be enabled and linked. Keep mask "
        "support, vector controls and content centre on canvas. Feather stays in px. No selection, layer links, "
        "clipping or effects. Background converts to normal; off-canvas layer pixels retained.")


def _need(ok, why="Cannot verify linked-mask transform"):
    if not ok:
        raise Rejected(why)


def _matrix(p):
    _need(isinstance(p, dict) and p.keys() == {"maskPolicy", "matrix", "interpolation"}
          and p["maskPolicy"] == "moveLinked" and p["interpolation"] == "nearest",
          "Require explicit maskPolicy=moveLinked, nearest interpolation and matrix")
    m = p["matrix"]
    _need(isinstance(m, list) and len(m) == 6
          and all(type(n) is int and abs(n) <= geometry.MAX_SIDE for n in m),
          "Expected six bounded integer matrix entries")
    a, b, c, d, _, _ = m
    _need(((a and d and b == c == 0) or (b and c and a == d == 0))
          and max(map(abs, m[:4])) <= 4 and m != [1, 0, 0, 1, 0, 0],
          "Use a non-identity integer axis transform at 1..4x; no shear or perspective")
    return m


def _inside(x, y, size, m):
    a, b, c, d, e, f = m
    _need(0 <= a*x+c*y+e <= size[0] and 0 <= b*x+d*y+f <= size[1],
          "Keep linked mask content and vector controls inside the canvas")


def _tile_envelope(spec):
    # Native content_bounds counts values different from the default, even
    # under fully transparent pixels. Budget the whole tile hull, not merely
    # the visible composite or viewport; this also catches remote sparse tiles.
    tiles = spec["tiles"]
    _need(isinstance(tiles, list) and 0 < len(tiles) <= 4096, "Expected a bounded nonempty surface")
    xs, ys = zip(*((t["tx"], t["ty"]) for t in tiles))
    _need(all(type(i) is int and abs(i)*SIDE <= geometry.MAX_SIDE for i in (*xs, *ys)))
    x, y = min(xs)*SIDE, min(ys)*SIDE
    w, h = (max(xs)+1)*SIDE-x, (max(ys)+1)*SIDE-y
    _need(max(w, h) <= geometry.MAX_SIDE and w*h <= MAX_EXPORT_PIXELS,
          "Source tile envelope exceeds budget")
    return x, y, w, h


def _check_mask(archive, mask, size, m):
    spec = mask["surface"]
    _need(spec["default"] in ("00", "ff"), "Unsupported mask default")
    x, y, w, h = box = _tile_envelope(spec)
    _need(x >= 0 and y >= 0 and x+w-SIDE < size[0] and y+h-SIDE < size[1],
          "Off-canvas pixel mask tiles are not supported")
    # Include partial edge tiles in the read, so hidden pixels beyond the
    # canvas cannot evade the mask bounds check. The default itself is fixed.
    raw = surface(archive, spec, (x+w, y+h), region=box)
    if spec["default"] == "ff":
        raw = ImageOps.invert(raw)
    bounds = raw.getbbox()
    _need(bounds and x+bounds[2] <= size[0] and y+bounds[3] <= size[1],
          "Expected nonempty in-canvas pixel mask content")
    left, top, right, bottom = bounds
    for i in (left, right):
        for j in (top, bottom):
            _inside(x+i, y+j, size, m)
    return box


def _verify(archive, state, active, m, *, resample=False, quad=None):
    doc, size = _document(archive, state)
    _need(state["mode"] == doc["mode"] == "Rgb" and state["depth"] == 8 and doc["depth"] == "U8"
          and max(size) <= geometry.MAX_SIDE and size[0]*size[1] <= MAX_EXPORT_PIXELS)
    _need(state["selectedLayers"] == [active["id"]] and state["activeLayer"] == active["id"]
          and active["selected"] and not state["hasSelection"] and not state["quickMask"]
          and state["channels"]["target"] == {"kind": "composite"} and not state["layerMaskView"]
          and doc.get("timeline") is None, "Select one pixel layer without a selection or channel target")
    # _records checks matching layer ids, pixel/vector flags and selection.
    for _ in _records(doc, state):
        pass
    rows = doc["layers"]
    _need(active in state["layers"] and [r["id"] for r in rows] ==
          [r["id"] for r in reversed(state["layers"])], "Require a matching top-level layer")
    i, = (i for i, row in enumerate(rows) if row["id"] == active["id"])
    row = rows[i]
    locks = row["locks"]
    background = i == 0 and locks["transparency"] is True and locks["position"] is True
    _need(active["kind"] == "Pixel" and row["content"]["kind"] == "raster"
          and active["name"] == row["name"] and active["visible"] and row["visible"]
          and not row["clipped"] and not active["clipped"]
          and (i+1 == len(rows) or not rows[i+1]["clipped"])
          and active["linkGroup"] is None and row["link_group"] is None
          and not row["effects"]["items"] and row.get("video") is None
          and all(locks[k] is False for k in ("all", "pixels", "artboard"))
          and (background or (locks["position"] is False and locks["transparency"] is False)),
          "Expected visible unlocked top-level pixels without layer links, effects or clipping")
    pixel, vector = row["mask"], row.get("vector_mask")
    _need(pixel is not None or vector is not None, "Expected a linked mask")
    for mask in (pixel, vector):
        if mask is not None:
            _need(mask["linked"] is True and mask["enabled"] is True,
                  "Every mask must be enabled and linked")
    if vector is not None:
        _, _, components = _path(vector["path"], state, stored=True)
        for _, ring in components:
            for anchor, incoming, outgoing, _ in ring:
                for x, y in (anchor, incoming, outgoing):
                    _inside(x, y, size, m)
    box = active["bounds"]
    _need(isinstance(box, list) and len(box) == 4 and min(box[2:]) > 0
          and all(type(n) is int and abs(n) <= geometry.MAX_SIDE for n in box))
    if resample:
        _need(pixel is not None and vector is None and box == [0,0,*size],
              "Resampling requires full-canvas pixels and only a linked pixel mask")
        if quad is not None:
            geometry._quad_rect(quad, box, size)
    geometry._warp_budget([box], m, "bilinear" if resample else "nearest", size, layer=True)
    boxes = [_tile_envelope(row["content"]["surface"])]
    if pixel is not None:
        boxes.append(_check_mask(archive, pixel, size, m))
    geometry._warp_budget(boxes, m, "nearest", size, layer=False)


def parameters(command, p, state, active, snapshot, expected_sha256):
    """Return native args under the editor lock. Never take path/hash from a client."""
    _need(command == AFFINE, "Only edit.transform supports linked masks")
    resample = p.get("maskPolicy") == "resampleLinked"
    quad = None
    if resample:
        _need(p["maskPolicy"] == "resampleLinked" and p.get("interpolation") == "bilinear"
              and p.keys() == {"maskPolicy","interpolation","quad" if "quad" in p else "matrix"})
        if "quad" in p:
            quad = p["quad"]
            _need(isinstance(quad,list))
            m = [1,0,0,1,0,0]
        else:
            m = p["matrix"]
            _need(isinstance(m,list) and len(m)==6
                  and all(type(v) in (int,float) and abs(v)<=geometry.MAX_SIDE for v in m)
                  and m[0]==m[3]==1 and (m[1]==0 or m[2]==0)
                  and max(abs(m[1]),abs(m[2])) <= .25
                  and max(map(abs,(m[1],m[2],m[4],m[5]))) >= .001,
                  "Use a translation or one-axis shear up to 0.25")
    else:
        m = _matrix(p)
    try:
        _need(isinstance(snapshot, Path) and snapshot.name == state["path"]
              and snapshot.name.endswith(f"-v{state['revision']}.pcraft")
              and snapshot.is_file() and snapshot.resolve() == snapshot and snapshot.stat().st_nlink == 1,
              "Inspect the current native project first")
        with snapshot.open("rb") as handle:
            _need(hashlib.file_digest(handle, "sha256").hexdigest() == expected_sha256,
                  "Observed project digest mismatch")
            handle.seek(0)
            with zipfile.ZipFile(handle) as archive:
                _verify(archive, state, active, m, resample=resample, quad=quad)
    except Rejected:
        raise
    except (OSError, zipfile.BadZipFile, ValueError, TypeError, KeyError, IndexError,
            AttributeError, OverflowError, RecursionError, subprocess.SubprocessError) as exc:
        raise Rejected("Could not verify linked-mask geometry snapshot") from exc
    data = {"layer": active["id"], "target":"pixels","interpolation":p["interpolation"]}
    if quad is not None:
        return dict(data,quad=quad,rect=[0,0,state["width"],state["height"]])
    return dict(data,matrix=m)


WARP = "edit.transform.warp"
HELP += (" Or maskPolicy=resampleLinked, bilinear and quad or translation/shear matrix for a "
         "full-canvas pixel layer with linked pixel mask only. Or selectionPolicy=movePixels, "
         "integer dx,dy on an unmasked duplicate to move selected pixels and the selection.")


def extra(command,p,state,active,snapshot):
    """Bound selected-pixel cuts and 1x1 cubic mesh deformation separately."""
    w,h = state["width"],state["height"]
    _need(active in state["layers"][:-1] and active["visible"] and active["bounds"] == [0,0,w,h]
          and max(w,h)<=4096 and w*h<=8_000_000 and not state.get("layerMaskView"),
          "Use a visible full-canvas working copy up to 8 MP")
    if command == WARP:
        geometry._warp_targets(AFFINE,state,active,snapshot)
        _need(p.keys()=={"offsets","interpolation"} and p["interpolation"] in ("nearest","bilinear"))
        offsets = p["offsets"]
        _need(isinstance(offsets,list) and len(offsets)==4 and
              all(isinstance(pair,list) and len(pair)==2 and
                  all(type(n) in (int,float) and abs(n)<=min(w,h)/16 for n in pair)
                  for pair in offsets) and any(abs(n)>=2 for pair in offsets for n in pair),
              "Use four interior handle offsets <= min(width,height)/16, at least one >=2 px")
        points = []
        for j in range(4):
            for i in range(4):
                dx,dy = offsets[(j-1)*2+i-1] if 0<i<3 and 0<j<3 else (0,0)
                points.append([w*i/3+dx,h*j/3+dy])
        return dict(layer=active["id"],style="custom",rect=[0,0,w,h],
                    mesh=dict(us=[0,1],vs=[0,1],points=points), interpolation=p["interpolation"])
    _need(p.keys()=={"selectionPolicy","dx","dy"} and p["selectionPolicy"]=="movePixels"
          and state["hasSelection"] and not state["quickMask"]
          and state["channels"]["target"]=={"kind":"composite"})
    dx,dy = p["dx"],p["dy"]
    x,y,bw,bh = state["selectionBounds"]
    _need(type(dx) is int and type(dy) is int and (dx or dy) and 0<=x+dx<=w-bw and 0<=y+dy<=h-bh,
          "Keep translated selection inside the canvas")
    import layer_tree
    live = layer_tree.hierarchy(state["layers"])
    rows = layer_tree._movement_snapshot(state,snapshot,live)
    key = active["id"]
    row = rows[key][0]
    layer_tree.unlocked_path(rows,(key,),("all","position","pixels","transparency","artboard"))
    _need(row["content"]["kind"]=="raster" and not row["effects"]["items"]
          and not any(active.get(k) for k in ("linkGroup","clipped","hasMask","hasVectorMask"))
          and not state.get("timeline") and not any(r["clipped"] for r in state["layers"]))
    return dict(layer=key,target="pixels",matrix=[1,0,0,1,dx,dy],interpolation="nearest")
