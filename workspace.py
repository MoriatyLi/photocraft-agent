"""Optional multi-document stdio entry point. Operator-owned workspace; no MCP path arguments."""
import argparse
from contextlib import ExitStack
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading

import editor
import discovery
import workflow
from engine import Session
from stdio import Rejected, serve

WRITES = (set(workflow.NAMES) - set(workflow.READ_ONLY)) | {"edit_and_observe","auto_exposure"}
LIMIT = 4


def definitions():
    out = editor.definitions()
    for tool in out:
        schema = tool["inputSchema"]
        if "document" not in schema["properties"]:
            schema["properties"] = dict(schema["properties"])
            schema["properties"]["document"] = {"type":"string"}
            schema["required"] = [*schema.get("required",[]),"document"]
    out.append(dict(name="list_documents",description="List live document identities and paused state. Reinspect after restart.",
                    inputSchema={"type":"object","properties":{},"additionalProperties":False}))
    return out


def message(data):
    return {"content":[{"type":"text","text":json.dumps(data)}]}


class Workspace:
    """One writer per workspace and a durable, at-most-once request ledger per slot."""
    def __init__(self,cli,root,sources=()):
        self.guard = threading.RLock()
        self.stack = ExitStack()
        self.apps = {}
        self.failed = False
        root = Path(root).absolute()
        root.mkdir(parents=True,exist_ok=True)
        db = root/"session.sqlite"
        editor.require(root.resolve()==root and not db.is_symlink() and
                       (not db.exists() or db.stat().st_nlink==1),"Use a private workspace")
        try:
            self.db = sqlite3.connect(db,timeout=0,check_same_thread=False)
            self.stack.callback(self.db.close)
            self.db.execute("PRAGMA locking_mode=EXCLUSIVE")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("BEGIN EXCLUSIVE")
            self.db.execute("CREATE TABLE IF NOT EXISTS docs (slot INTEGER PRIMARY KEY, data TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS writes (slot INTEGER, request TEXT, status TEXT, PRIMARY KEY(slot,request))")
            saved = self.db.execute("SELECT slot,data FROM docs ORDER BY slot").fetchall()
            editor.require(1<=len(saved or sources)<=LIMIT and not (saved and sources),
                           "Supply 1..4 sources to a new workspace, none to recover")
            records = saved or list(enumerate([None]*len(sources)))
            for index,(slot,data) in enumerate(records):
                editor.require(slot==index,"Invalid document slot")
                folder = root/f"doc-{slot}"
                editor.require(folder.resolve()==folder,"Linked workspace directory")
                engine = self.stack.enter_context(Session(cli,folder,"serve"))
                if data:
                    app = self.restore(engine,json.loads(data))
                else:
                    app = editor.Editor(engine,sources[slot])
                    app.observe()
                    self.persist(slot,app)
                self.stack.callback(lambda a=app:a.engine.close())
                self.apps[app.document] = slot,app
            self.db.commit()
        except BaseException:
            self.stack.close()
            raise

    def close(self):
        with self.guard:
            self.stack.close()
            self.failed = True

    def persist(self,slot,app):
        wf = app.workflow
        state = app.state()
        path = app.engine.dst/app.engine_path
        editor.require(not app.blocked and state["revision"]==app.observed_revision and
                       workflow._sha(path)==app.observed_snapshot_sha,"Unverified commit")
        record = dict(file=path.name,sha=app.observed_snapshot_sha,structure=workflow._structure(state),
                      revision=app.observed_revision,render=hashlib.sha256(app.previous.tobytes()).hexdigest(),
                      size=app.previous.size,raw=app.raw_development,branches=wf.branches,current=wf.current,
                      snapshots=[asdict(s) for s in wf.snapshots.values()],paused=wf.paused,
                      frozen=wf.frozen,handoff=wf.handoff)
        self.db.execute("INSERT OR REPLACE INTO docs VALUES (?,?)",(slot,json.dumps(record,allow_nan=False)))

    def restore(self,engine,record):
        filename = record["file"]
        editor.require(re.fullmatch(r"[a-f0-9]{24}-v[0-9]+\.pcraft",filename),"Invalid project name")
        project = engine.dst/filename
        editor.require(project.is_file() and project.resolve()==project and project.stat().st_nlink==1
                       and workflow._sha(project)==record["sha"],"Committed project integrity mismatch")
        app = editor.Editor(engine,project)
        editor.require(workflow._sha(engine.src/app.engine_path)==record["sha"],"Project changed during reopen")
        state = engine.call("doc.inspect")
        if workflow._structure(state)!=record["structure"]:
            state = workflow._recover_child_focus(engine,state,record["structure"])
        editor.require(workflow._structure(state)==record["structure"],"Reopen changed layer or selection state")
        app.revision_offset = record["revision"]+1-state["revision"]
        app.raw_development = record["raw"]
        app.observe()
        editor.require(list(app.previous.size)==record["size"] and
                       hashlib.sha256(app.previous.tobytes()).hexdigest()==record["render"],
                       "Committed observation changed on reopen")
        wf = app.workflow
        for item in record["snapshots"]:
            item["size"] = tuple(item["size"])
            snap = workflow.Snapshot(**item)
            wf._path(snap.token)
            wf.snapshots[snap.token] = snap
        for k in ("current","branches","paused","frozen","handoff"):
            setattr(wf,k,record[k])
        editor.require(wf.current in wf.branches and all(t is None or t in wf.snapshots for t in wf.branches.values())
                       and (not wf.paused or wf.frozen in wf.snapshots)
                       and (wf.handoff is None or wf.paused and
                            re.fullmatch(r"handoff-[a-f0-9]{32}\.pcraft",wf.handoff)),"Invalid workflow record")
        return app

    def call(self,name,args):
        with self.guard:
            editor.require(not self.failed and isinstance(args,dict),"Restart workspace before continuing")
            if name=="list_documents" and args=={}:
                return message([dict(slot=slot,document=doc,revision=a.observed_revision,
                                     paused=a.workflow.paused,branch=a.workflow.current,
                                     unresolved=self.db.execute("SELECT COUNT(*) FROM writes WHERE slot=? AND status='pending'",
                                                                (slot,)).fetchone()[0])
                                for doc,(slot,a) in self.apps.items()])
            doc = args.get("document")
            editor.require(isinstance(doc,str) and doc in self.apps,"Unknown or expired document")
            slot,app = self.apps[doc]
            if name=="inspect_document" or name in discovery.NAMES:
                args = {k:v for k,v in args.items() if k!="document"}
            if name not in WRITES:
                return app.call(name,args)
            req = args.get("request")
            editor.require(type(args.get("revision")) is int and args["revision"]==app.observed_revision
                           and isinstance(req,str) and 1<=len(req)<=128,"Stale revision or invalid request")
            try:
                with self.db:
                    self.db.execute("INSERT INTO writes VALUES (?,?,'pending')",(slot,req))
            except sqlite3.IntegrityError as exc:
                raise Rejected("Request consumed. Inspect state, never replay.") from exc
            try:
                result = app.call(name,args)
                with self.db:
                    self.persist(slot,app)
                    self.db.execute("UPDATE writes SET status='done' WHERE slot=? AND request=?",(slot,req))
                return result
            except Rejected:
                if app.blocked or req in app.seen:
                    self.failed = True
                else:
                    with self.db:
                        self.db.execute("UPDATE writes SET status='rejected' WHERE slot=? AND request=?",(slot,req))
                raise
            except BaseException:
                self.failed = True
                raise


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli")
    parser.add_argument("workspace",type=Path)
    parser.add_argument("sources",nargs="*",type=Path)
    opt = parser.parse_args()
    workspace = Workspace(opt.cli,opt.workspace,opt.sources)
    try:
        serve(workspace.call,definitions,"photocraft-workspace")
    finally:
        workspace.close()
