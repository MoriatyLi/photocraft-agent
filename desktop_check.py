"""Record synthetic probe results locally and exercise a manual handoff separately."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import tempfile

from engine import Session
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


def action(cli,phase):
    desk = ROOT/"handoff"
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
        def run(name):
            return w.call(name,dict(document=app.document,revision=app.observed_revision,
                                    request=secrets.token_hex(12)))
        if phase=="prepare":
            run("pause")
            run("handoff")
        if phase in ("prepare","status"):
            if not app.workflow.paused or not app.workflow.handoff:
                raise Rejected("No handoff to display")
            print(app.engine.dst/app.workflow.handoff)
            return
        old = hashlib.sha256(app.previous.tobytes()).digest()
        output = run(phase)
        info = json.loads(output["content"][0]["text"])
        different = old != hashlib.sha256(app.previous.tobytes()).digest()
        if phase=="resume" and not (info["handoff_loaded"] and different):
            raise Rejected("No verified visible change in returned project")
        if phase=="cancel_handoff" and different:
            raise Rejected("Cancellation changed baseline")
        print(json.dumps(dict(action=phase,changed=different,revision=app.observed_revision)))
    finally:
        w.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli")
    parser.add_argument("phase",choices=("probe","prepare","status","resume","cancel_handoff"))
    args = parser.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True)
    if args.phase=="probe":
        record(args.cli)
    else:
        action(args.cli,args.phase)
