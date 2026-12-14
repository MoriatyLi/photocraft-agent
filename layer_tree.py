"""Native layer hierarchy subset with explicit destination and parent locks."""
import zipfile
import re
from pathlib import Path

from masks import _document
from stdio import Rejected

SELECT = "layer.select"
GROUP = "layer.new.group"
MOVE = "layer.moveTo"
LOCK = "layer.lockLayers"
CLIP = "layer.createClippingMask"
RELEASE = "layer.releaseClippingMask"
OVERLAY = "layer.layerStyle.colorOverlay"
FX = "layer.setEffectsVisible"
ADVANCED = {
    LOCK: "Explicit boolean all OR a subset of pixels, position, transparency. No toggles.",
    CLIP: "Clip to the immediately lower pixel sibling. No parameters.",
    RELEASE: "Release this clipping mask. No parameters.",
    OVERLAY: "Add a first color overlay to a pixel layer: color #rrggbb, opacity 1..100%.",
    FX: "Set whole layer effects visible: boolean.",
}
ACTIONS = {
    **ADVANCED,
    SELECT: "Select a different existing layer id, including a nested child; replace selection only.",
    GROUP: "Create a named empty top-level group. Requires a top-level active layer.",
    MOVE: "Move active pixel layer or layers: 2..16 sibling IDs including active (one undo) to explicit target id: above, below or into. No copy.",
}
NESTED_EDITS = frozenset((*ADVANCED, SELECT, MOVE, "layer.renameLayer", "edit.undo"))


def _need(ok, reason):
    if not ok:
        raise Rejected(reason)


def hierarchy(rows, *, stored=False):
    """id -> (row, tuple of ancestor ids, index in siblings)."""
    result = {}
    pending = [(rows, ())]
    while pending:
        siblings, parents = pending.pop()
        _need(isinstance(siblings, list) and len(parents) < 128, "Unverifiable layer tree")
        # Native snapshots are bottom-first; doc.inspect is UI top-first.
        for i, row in enumerate(reversed(siblings) if stored else siblings):
            key = row["id"]
            _need(type(key) is int and key not in result, "Unverifiable layer identity")
            result[key] = row, parents, i
            data = row["content"] if stored else row
            if "children" in data:
                pending.append((data["children"], (*parents,key)))
    return result


def _movement_snapshot(state, snapshot, live):
    _need(isinstance(snapshot, Path) and snapshot.name == state.get("path")
          and snapshot.name.endswith(f"-v{state['revision']}.pcraft"),
          "Inspect the current project before moving layers")
    try:
        with zipfile.ZipFile(snapshot) as z:
            doc,_ = _document(z,state)
        rows = hierarchy(doc["layers"],stored=True)
        _need(rows.keys()==live.keys(), "Layer snapshot does not match the live tree")
        _need(all(rows[k][1:]==live[k][1:] and rows[k][0].get("name")==live[k][0].get("name")
                  and rows[k][0].get("clipped")==live[k][0].get("clipped") for k in live),
              "Layer hierarchy changed since observation")
    except Rejected:
        raise
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        raise Rejected("Could not verify the current layer snapshot") from exc
    return rows


def _unlocked(rows, keys):
    for key in keys:
        locks=rows[key][0].get("locks",{})
        _need(locks.get("all") is False and locks.get("position") is False,
              "Layer or parent is locked against moves")


def unlocked_path(rows, ids, flags=("all","pixels")):
    for key in ids:
        locks = rows[key][0].get("locks", {})
        _need(all(locks.get(k) is False for k in flags), "Layer or ancestor locked")


def advanced(command, p, key, live, rows):
    active, parents, index = live[key]
    unlocked_path(rows, parents, ("all", "pixels", "position", "transparency"))
    row = rows[key][0]
    if command == LOCK:
        _need(p and (p.keys() == {"all"} or p.keys() <= {"pixels", "position", "transparency"})
              and all(type(v) is bool for v in p.values()), "Use explicit boolean locks")
        _need(not row["locks"]["all"] or p == {"all": False}, "Unlock all first")
        _need(any(row["locks"][k] != v for k, v in p.items()), "Lock state unchanged")
        return dict(p)
    unlocked_path(rows, (key,))
    _need(active["kind"] == "Pixel", "Select a pixel layer")
    if command in (CLIP, RELEASE):
        siblings = {i:r for r,path,i in live.values() if path == parents}
        below = siblings.get(index+1, {})
        _need(not p and active["clipped"] == (command == RELEASE)
              and below.get("kind") == "Pixel" and not below["clipped"]
              and not siblings.get(index-1, {}).get("clipped"), "Use an isolated clipping pair")
        unlocked_path(rows, (below["id"],))
        return {"layer":key}
    effects = row["effects"]["items"]
    if command == OVERLAY:
        _need(not effects and p.keys() == {"color","opacity"}
              and isinstance(p["color"], str) and re.fullmatch("#[0-9a-fA-F]{6}",p["color"])
              and type(p["opacity"]) in (int,float) and 1 <= p["opacity"] <= 100,
              "Use a first #rrggbb overlay with opacity 1..100")
        return dict(p, layer=key, add=True, blend="normal")
    _need(effects and p.keys() == {"visible"} and type(p["visible"]) is bool,
          "Set visibility of existing effects")
    return dict(p, layer=key)


def parameters(command,p,state,active,snapshot=None):
    _need(isinstance(p,dict), "Supply a layer action object")
    live=hierarchy(state["layers"])
    key=active["id"]
    old,old_path,old_index=live[key]
    if command==SELECT:
        _need(p.keys()=={"layer"} and type(p["layer"]) is int and
              p["layer"] in live and (p["layer"]!=key or len(state["selectedLayers"])>1), "Select a different layer id in this document")
        return {"layer":p["layer"],"mode":"replace"}
    if command==GROUP:
        _need(p.keys()=={"name"} and isinstance(p["name"],str) and 1<=len(p["name"].strip())<=96
              and p["name"].isprintable() and not old_path, "Name the group and select a top-level layer")
        return dict(p)
    if command in ADVANCED:
        return advanced(command, p, key, live, _movement_snapshot(state,snapshot,live))
    many = p.get("layers")
    if "layers" in p:
        _need(isinstance(many,list) and 2 <= len(many) <= 16 and
              all(type(i) is int and i in live and live[i][1] == old_path
                  and live[i][0]["kind"] == "Pixel" and not live[i][0]["clipped"]
                  for i in many) and key in many and len(set(many)) == len(many)
              and p.get("target") not in many, "Use distinct sibling pixels including active")
        p = {k:v for k,v in p.items() if k != "layers"}
    _need(command==MOVE and p.keys()=={"target","position"} and type(p["target"]) is int
          and p["target"] in live and p["target"]!=key and p["position"] in ("above","below","into"),
          "Supply a different layer target and explicit above, below or into")
    _need(old["kind"]=="Pixel" and not old["clipped"] and not state["hasSelection"],
          "Move an unclipped pixel layer without an active selection")
    target,target_path,target_index=live[p["target"]]
    pos=p["position"]
    _need(not target["clipped"],"Cannot move across a clipping stack")
    _need(pos!="into" or target["kind"]=="Group","Destination must be a group")
    dest_path=(*target_path,p["target"]) if pos=="into" else target_path
    if many:
        _need(old_path != dest_path, "Move sibling sets between groups or levels")
    if old_path==dest_path:
        _need(pos!="into","Layer is already in this group; use a sibling for reordering")
        _need(old_index!=target_index+(-1 if pos=="above" else 1),"Layer is already at the destination")
    _need(not any(row.get("clipped") and path in (old_path,dest_path)
                  for row,path,_ in live.values()), "Clipped siblings could change the clipping stack")
    rows=_movement_snapshot(state,snapshot,live)
    _unlocked(rows,(key,*old_path,*dest_path))
    if pos=="below":
        _need(rows[p["target"]][0]["locks"]["position"] is False,"Cannot move below a position-locked target")
    if many:
        _unlocked(rows, many)
        return dict(p, layers=many, copy=False)
    return {"layer":key,"target":p["target"],"position":pos,"copy":False}
