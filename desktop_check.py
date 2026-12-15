"""Record synthetic probe results locally and exercise a manual handoff separately."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import tempfile

from engine import Session, pixels
from masks import mask_native_region
from editor import DUPLICATE, SMART, BLUR, RECT
from probe import Probe, definitions, tool, sample
from stdio import serve, Rejected
from workspace import Workspace

ROOT = Path(__file__).resolve().parent/"local"/"desktop"


def record(cli):
    """Do not infer the host from a configured display name or save image blocks."""
    with tempfile.TemporaryDirectory() as tmp, Session(cli,tmp) as engine:
        probe = Probe(engine)
        receipt = ROOT/(secrets.token_hex(12)+".json")
        def call(name,args):
            result = tool(probe,name,args)
            if name=="answer" and len(probe.results)==3:
                with receipt.open("x",encoding="utf8") as f:
                    json.dump({"version":engine.version,"answers":probe.results,
                               "restored":True,"host":"requires separate desktop confirmation"},f)
            return result
        serve(call,definitions,"photocraft-probe")


def mask_bytes(app):
    state = app.state()
    layer = state["layers"][0]
    label = next(m["label"] for m in app.observed_masks
                 if m["kind"]=="pixel" and m["layer"]==layer["id"])
    block = mask_native_region(app.engine.dst/app.engine_path,state,label,0,0,256,256)
    return pixels(block).getchannel("R").tobytes()


def action(cli,phase,masked=False):
    desk = ROOT/("masked" if masked else "handoff")
    if phase=="prepare":
        if (desk/"session.sqlite").exists():
            raise Rejected("A demonstration already exists, use status or resume")
        image = ROOT/(secrets.token_hex(12)+".png")
        sample(image)
        w = Workspace(cli,desk,[image])
    else:
        if not (desk/"session.sqlite").is_file():
            raise Rejected("Prepare the demonstration first")
        w = Workspace(cli,desk)
    try:
        item = json.loads(w.call("list_documents",{})["content"][0]["text"])[0]
        _,app = w.apps[item["document"]]
        def run(name,**params):
            return w.call(name,dict(document=app.document,revision=app.observed_revision,
                                    request=secrets.token_hex(12),**params))
        def edit(command,**params):
            return run("edit_and_observe",layer=app.state()["activeLayer"],command=command,params=params)
        if phase=="prepare":
            if masked:
                edit(DUPLICATE)
                edit(SMART)
                edit(BLUR,radius=12)
                edit(RECT,x=0,y=0,width=128,height=256,antiAlias=False)
                edit("layer.layerMask.revealSelection")
            run("pause")
            run("handoff")
        if phase in ("prepare","status"):
            if not app.workflow.paused or not app.workflow.handoff:
                raise Rejected("No handoff to display")
            print(app.engine.dst/app.workflow.handoff)
            return
        old = hashlib.sha256(app.previous.tobytes()).digest()
        revision = app.observed_revision
        if masked and phase=="resume":
            original = mask_bytes(app)
            layer = app.state()["activeLayer"]
        output = run(phase)
        info = json.loads(output["content"][0]["text"])
        different = old != hashlib.sha256(app.previous.tobytes()).digest()
        if phase=="resume" and not (info["handoff_loaded"] and different):
            raise Rejected("No verified visible change in returned project")
        if masked and phase=="resume":
            top = app.state()["layers"][0]
            if (top["name"]!="DesktopMask" or top["smartFilters"][0]["params"]["radius"]!=12
                    or mask_bytes(app)!=bytes(255-v for v in original)):
                raise Rejected("Expected renamed layer, inverted pixel mask and preserved filter")
            try:
                w.call("edit_and_observe",dict(document=app.document,revision=revision,
                       request=secrets.token_hex(12),command="layer.renameLayer",
                       layer=layer,params={"name":"stale"}))
            except Rejected as exc:
                if "Stale revision" not in str(exc):
                    raise
            else:
                raise RuntimeError("Stale write was accepted")
        if phase=="cancel_handoff" and different:
            raise Rejected("Cancellation changed baseline")
        print(json.dumps(dict(action=phase,changed=different,revision=app.observed_revision)))
    finally:
        w.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli")
    parser.add_argument("phase",choices=("probe","prepare","status","resume","cancel_handoff"))
    parser.add_argument("--masked",action="store_true",
                        help="Use a separate handoff. Rename the top layer DesktopMask and invert its pixel mask.")
    args = parser.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True)
    if args.phase=="probe":
        record(args.cli)
    else:
        action(args.cli,args.phase,args.masked)
