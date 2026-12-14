"""Native layer hierarchy subset with explicit destination and parent locks."""
import zipfile
from pathlib import Path

from masks import _document
from stdio import Rejected

SELECT = "layer.select"
GROUP = "layer.new.group"
MOVE = "layer.moveTo"
ACTIONS = {
    SELECT: "Select a different existing layer id, including a nested child; replace selection only.",
    GROUP: "Create a named empty top-level group. Requires a top-level active layer.",
    MOVE: "Move the active non-group, unclipped pixel layer to explicit target id: above, below or into. No copy.",
}
NESTED_EDITS = frozenset((SELECT, MOVE, "layer.renameLayer", "edit.undo"))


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


def parameters(command,p,state,active,snapshot=None):
    _need(isinstance(p,dict), "Supply a layer action object")
    live=hierarchy(state["layers"])
    key=active["id"]
    old,old_path,old_index=live[key]
    if command==SELECT:
        _need(p.keys()=={"layer"} and type(p["layer"]) is int and
              p["layer"] in live and p["layer"]!=key, "Select a different layer id in this document")
        return {"layer":p["layer"],"mode":"replace"}
    if command==GROUP:
        _need(p.keys()=={"name"} and isinstance(p["name"],str) and 1<=len(p["name"].strip())<=96
              and p["name"].isprintable() and not old_path, "Name the group and select a top-level layer")
        return dict(p)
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
    if old_path==dest_path:
        _need(pos!="into","Layer is already in this group; use a sibling for reordering")
        _need(old_index!=target_index+(-1 if pos=="above" else 1),"Layer is already at the destination")
    _need(not any(row.get("clipped") and path in (old_path,dest_path)
                  for row,path,_ in live.values()), "Clipped siblings could change the clipping stack")
    rows=_movement_snapshot(state,snapshot,live)
    _unlocked(rows,(key,*old_path,*dest_path))
    if pos=="below":
        _need(rows[p["target"]][0]["locks"]["position"] is False,"Cannot move below a position-locked target")
    return {"layer":key,"target":p["target"],"position":pos,"copy":False}
