"""Evaluate exposure alternatives on isolated native copies. No live trial writes."""
import copy
import json
import re
import secrets
from contextlib import ExitStack

from PIL import Image, ImageStat
from stdio import Rejected
from workflow import _check, _sha

TOOL = "auto_exposure"
FIELDS = {"document":{"type":"string"},"revision":{"type":"integer"},
          "request":{"type":"string"},"layer":{"type":"integer"},
          "target":{"type":"integer","minimum":1,"maximum":254},
          "protect":{"type":"array","items":{"type":"integer"},"maxItems":4},
          "candidates":{"type":"array","minItems":1,"maxItems":5,"items":{"type":"number"}}}


def definition():
    return dict(name=TOOL,description="Choose the closest mean luma (1..254) from baseline and 1..5 EV candidates (-2..2). protect=[] or one [x,y,width,height] in document pixels. Saves a recovery checkpoint on success. Up to 8MP.",
                inputSchema=dict(type="object",properties=FIELDS,required=list(FIELDS),additionalProperties=False))


def full(engine, size):
    path = engine.dst / ("score-"+secrets.token_hex(16)+".png")
    try:
        out = engine.call("doc.save",path=path.name)
        # This export is only a scoring composite. Flattening is expected here.
        _check(out["path"]==path.name and all(re.fullmatch(
            r"[1-9]\d* layer\(s\) flattened; layers, masks and blend modes are not kept", warning)
            for warning in out["warnings"]), "Unverified candidate export")
        with Image.open(path,formats=["PNG"]) as im:
            _check(im.size==size,"Expected a full-resolution export")
            return im.convert("RGBA")
    finally:
        path.unlink(missing_ok=True)


def run(editor,args):
    _check(isinstance(args,dict) and args.keys()==FIELDS.keys(),"Invalid exposure request")
    state = editor.state()
    rev = state["revision"]
    req = args["request"]
    wf = editor.workflow
    _check(not editor.blocked and not wf.paused and editor.document==args["document"]
           and type(args["revision"]) is int and args["revision"]==editor.observed_revision==rev
           and type(args["layer"]) is int and state["selectedLayers"]==[args["layer"]]
           and args["layer"]==state["layers"][0]["id"]==state["activeLayer"]
           and not state["hasSelection"] and not state["quickMask"] and not state["layerMaskView"]
           and not state["isolatedLayers"] and state["channels"]["target"]=={"kind":"composite"}
           and state["layers"][0]["kind"]=="Pixel" and state["layers"][0]["visible"]
           and not state["layers"][0]["clipped"],"Inspect current top pixels without a selection")
    _check(isinstance(req,str) and 1<=len(req)<=128 and req not in editor.seen,"Use a fresh request")
    target, values, rect = (args[k] for k in ("target","candidates","protect"))
    w,h = size = state["width"],state["height"]
    _check(w*h<=8_000_000 and type(target) is int and 1<=target<=254
           and isinstance(values,list) and 1<=len(values)<=5
           and all(type(v) in (int,float) and -2<=v<=2 and v!=0 for v in values)
           and len(set(values))==len(values),"Invalid target, candidate budget or document size")
    _check(isinstance(rect,list) and len(rect) in (0,4) and all(type(v) is int for v in rect),
           "Use [] or one protection rectangle")
    box = None
    if rect:
        x,y,rw,rh = rect
        _check(0<=x<x+rw<=w and 0<=y<y+rh<=h and rw*rh<w*h,"Invalid protected area")
        box = (x,y,x+rw,y+rh)
    _check(_sha(editor.engine.dst/editor.engine_path)==editor.observed_snapshot_sha,"Snapshot changed")
    base = full(editor.engine,size)
    _check(base.getchannel("A").getextrema()==(255,255),"Use an opaque composite")
    protected = base.crop(box).tobytes() if box else None
    def score(im):
        if box and im.crop(box).tobytes()!=protected:
            raise Rejected("Protected pixels changed")
        return abs(ImageStat.Stat(im.convert("L")).mean[0]-target)

    baseline = score(base)
    scores = []
    snap = wf._capture(editor,state)
    wf.snapshots[snap.token] = snap
    editor.seen[req] = copy.deepcopy(args)
    editor.last = None
    with ExitStack() as stack:
        best, winner, chosen = baseline, None, 0
        for value in values:
            candidate,_ = wf._candidate(editor,snap)
            stack.callback(candidate.close)
            if rect:
                candidate.execute("select.rect",x=x,y=y,width=rw,height=rh,antiAlias=False)
                candidate.execute("select.inverse")
            candidate.execute("layer.newAdjustmentLayer.exposure",exposure=value)
            current = candidate.call("doc.inspect")
            _check(current["layers"][0].get("adjustment",{}).get("kind")=="exposure"
                   and len(current["layers"])==len(state["layers"])+1,"Expected one exposure layer")
            error = score(full(candidate,size))
            scores.append({"ev":value,"error":error})
            if error < best:
                if winner is not None:
                    winner.close()
                best,winner,chosen = error,candidate,value
            else:
                candidate.close()
        _check(editor.state()==state,"Document changed during comparison")
        if winner is None:
            result = editor.observe()
        else:
            staged = copy.copy(editor)
            staged.engine = winner
            native = winner.call("doc.inspect")
            staged.engine_path = native["path"]
            staged.revision_offset = rev+1-native["revision"]
            result = staged.observe()
            _check(score(full(winner,size))==best and editor.state()==state,"Winner changed")
            old = editor.engine
            editor.__dict__.update(staged.__dict__)
            stack.pop_all()
            old.close()
            wf.branches[wf.current] = snap.token
    note = result["content"][0]
    info = json.loads(note["text"])
    info["exposure_search"] = dict(baseline_error=baseline, candidates=scores, chosen_ev=chosen,
                                   final_error=best, protected_xywh=rect, checkpoint=snap.token,
                                   undo_history_reset=winner is not None)
    note["text"] = json.dumps(info)
    return wf._record(editor,req,args,result)
