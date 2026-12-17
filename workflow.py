"""Verified native snapshots and named forks for a single, serialized Editor.

Caller owns the document lock (the stdio server dispatches one call at a time).
No project paths come from MCP requests.  A restore opens a *second* headless
engine and stages its complete observation before swapping the live session.
PhotoCraft reloads a project with a fresh undo stack; the adapter's revision
stays monotonic. The local index is an advisory recovery aid, not an input:
new processes never silently trust a previous branch head or replay requests.
"""
import copy
import hashlib
import json
import os
import re
import secrets
import shutil
from dataclasses import dataclass
from pathlib import Path

from engine import Session, pixels
from stdio import Rejected
import vision


_TOOLS = {
    "pause": "Freeze editing at a verified native snapshot. Waits for earlier requests.",
    "handoff": "While paused, write an editable .pcraft copy for human editing. Save and close it before resume.",
    "resume": "Reopen the frozen snapshot or saved handoff as a new observed revision.",
    "cancel_handoff": "Return to the frozen snapshot without loading or deleting the handoff file.",
    "list_checkpoints": "List verified native snapshots, active branch, and named fork heads.",
    "compare_checkpoint": "Read-only comparison of the current observed document against any verified checkpoint; rejects dimension changes and supports 1:1 before/after crops and protected-region drift checks.",
    "create_checkpoint": "Save and independently reopen the current observed native project.",
    "restore_checkpoint": "Restore a verified snapshot as a new revision; save outgoing work first.",
    "create_branch": "Fork the current observed state without changing the active branch.",
    "switch_branch": "Save outgoing work, then reopen a named fork in a new revision.",
}
NAMES = tuple(_TOOLS)
READ_ONLY = frozenset(("list_checkpoints", "compare_checkpoint"))
_BRANCH = re.compile(r"[\w-]{1,40}")
_ID = re.compile(r"[a-f0-9]{32}")
# The native undo stack, path, name and revision are intentionally not persisted.
_STATE = ("width", "height", "mode", "depth", "layers", "selectedLayers", "activeLayer",
          "channels", "hasSelection", "selectionBounds", "quickMask", "resolution")


def definitions():
    region = {k: {"type": "integer", "minimum": 0 if k in ("x", "y") else 1}
              for k in ("x", "y", "width", "height")}
    region_obj = {"type": "object", "properties": region,
                  "required": ["x", "y", "width", "height"], "additionalProperties": False}
    protected_item = {"type": "object",
                      "properties": region | {"label": {"type": "string", "minLength": 1, "maxLength": 64}},
                      "required": ["x", "y", "width", "height"], "additionalProperties": False}
    tools = []
    for name, description in _TOOLS.items():
        properties = {"document": {"type": "string"}, "revision": {"type": "integer"}}
        required = ["document", "revision"]
        if name not in READ_ONLY:
            properties["request"] = {"type": "string", "minLength": 1, "maxLength": 128}
            required.append("request")
        if name in ("restore_checkpoint", "compare_checkpoint"):
            properties["checkpoint"] = {"type": "string", "pattern": "^[a-f0-9]{32}$"}
            required.append("checkpoint")
        if name == "compare_checkpoint":
            properties["region"] = region_obj
            properties["protected_regions"] = {
                "type": "array", "minItems": 1, "maxItems": vision.MAX_ANALYZE_REGIONS,
                "items": protected_item,
            }
        if name in ("create_branch", "switch_branch"):
            properties["branch"] = {"type": "string", "minLength": 1, "maxLength": 40}
            required.append("branch")
        tools.append({"name": name, "description": description,
                      "inputSchema": {"type": "object", "properties": properties,
                                      "required": required, "additionalProperties": False}})
    return tools


def _check(condition, message):
    if not condition:
        raise Rejected(message)


def _sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _copy(source, target):
    # Exclusive create: never overwrite a previous snapshot or follow its link.
    _check(source.is_file() and source.resolve() == source, "Project unavailable or linked")
    _check(target.parent.resolve() == target.parent, "Linked destination directory")
    with source.open("rb") as infile, target.open("xb") as outfile:
        try:
            shutil.copyfileobj(infile, outfile)
            outfile.flush()
        except BaseException:
            outfile.close()
            target.unlink(missing_ok=True)
            raise


def _structure(state):
    return {key: state[key] for key in _STATE}


def _recover_child_focus(candidate, state, expected):
    """Native reopen can choose a group instead of its one selected child.

    Never normalize content or document selection. Only re-select the one
    verified descendant, in the isolated candidate, and recheck everything.
    """
    wanted = expected["activeLayer"]
    if type(wanted) is not int or expected["selectedLayers"] != [wanted]:
        return state
    actual = _structure(state)
    reopened = actual["activeLayer"]
    if type(reopened) is not int or actual["selectedLayers"] != [reopened]:
        return state

    def unfocused(rows, ancestors=()):
        out, path = [], None
        for row in rows:
            clone = {k: v for k,v in row.items() if k not in ("selected","children")}
            if row["id"] == wanted:
                path = ancestors
            if "children" in row:
                children, nested = unfocused(row["children"], (*ancestors,row["id"]))
                clone["children"] = children
                if nested is not None:
                    path = nested
            out.append(clone)
        return out,path

    prior,path=unfocused(expected["layers"])
    layers,_=unfocused(actual["layers"])
    ignore={"activeLayer","selectedLayers","layers"}
    if (not path or reopened not in path or prior!=layers or
            any(actual[k]!=expected[k] for k in _STATE if k not in ignore)):
        return state
    candidate.execute("layer.select", layer=wanted, mode="replace")
    return candidate.call("doc.inspect")


def _reply(**data):
    return {"content": [{"type": "text", "text": json.dumps(data)}]}


@dataclass(frozen=True)
class Snapshot:
    token: str
    revision: int
    parent: str | None
    branch: str
    sha256: str
    structure: dict
    size: tuple
    pixel_sha256: str

    def describe(self):
        full = self.size == (self.structure["width"], self.structure["height"])
        return {"checkpoint": self.token, "source_revision": self.revision,
                "parent": self.parent, "branch": self.branch, "sha256": self.sha256,
                "pixel_verification": "full RGBA8" if full else "proxy RGBA8 only",
                "verified_size": list(self.size)}


class Workflow:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.store = self.root / "checkpoints"
        self.store.mkdir(exist_ok=True)
        _check(self.store.resolve() == self.store, "Linked checkpoint directory")
        self.current = "main"
        self.branches = {"main": None}
        self.snapshots = {}
        self.paused = False
        self.handoff = None
        self.frozen = None

    def _path(self, token):
        _check(isinstance(token, str) and _ID.fullmatch(token) and self.store.resolve() == self.store,
               "Invalid checkpoint identity")
        return self.store / (token + ".pcraft")

    def _open(self, editor, path, digest):
        """Open a private copy in a new process. Never overwrite the source or human handoff."""
        _check(editor.engine.root == self.root, "Unexpected live session root")
        candidate = Session(editor.engine.cli, self.root, "serve", timeout=editor.engine.timeout)
        alias = candidate.src / ("reopen-" + secrets.token_hex(16) + ".pcraft")
        copied = False
        try:
            _copy(path, alias)
            copied = True
            _check(_sha(alias) == digest, "Checkpoint integrity mismatch")
            result = candidate.call("doc.open", path=alias.name)
            _check(result["index"] == 0 and not result["warnings"], "Unverified native reopen")
            state = candidate.call("doc.inspect")
            _check(state["path"] == alias.name, "Unexpected candidate path")
            _check(state["mode"] == "Rgb" and state["depth"] == 8
                   and 0 < state["height"] * state["width"] <= 36_000_000,
                   "Unsupported project dimensions or bit depth")
            alias.unlink()
            return candidate, state
        except BaseException:
            candidate.close()
            if copied:
                alias.unlink(missing_ok=True)
            raise

    def _candidate_with_frame(self, editor, snap):
        candidate, state = self._open(editor, self._path(snap.token), snap.sha256)
        try:
            if _structure(state) != snap.structure:
                state = _recover_child_focus(candidate, state, snap.structure)
            _check(_structure(state) == snap.structure,
                   "Reopened layers, mask or selection state differs")
            actual = pixels(editor.render(engine=candidate, state=state))
            _check(actual.size == snap.size and
                   hashlib.sha256(actual.tobytes()).hexdigest() == snap.pixel_sha256,
                   "Reopened pixels differ")
            _check(candidate.call("doc.inspect") == state, "Candidate changed while rendering")
            return candidate, state, actual
        except BaseException:
            candidate.close()
            raise

    def _candidate(self, editor, snap):
        candidate, state, _ = self._candidate_with_frame(editor, snap)
        return candidate, state

    def _compare(self, editor, state, args):
        snap = self.snapshots[args["checkpoint"]]
        size = (state["width"], state["height"])
        snap_size = (snap.structure["width"], snap.structure["height"])
        _check(snap_size == size,
               "Cannot compare pixels across dimension changes; checkpoint and current canvas sizes differ")
        _check(snap.structure["mode"] == state["mode"] and snap.structure["depth"] == state["depth"],
               "Cannot compare pixels across color mode or bit depth changes")
        region = args.get("region")
        protected = args.get("protected_regions")
        # Validate optional ROI geometry before spawning a secondary engine process.
        try:
            if region is not None:
                if not isinstance(region, dict) or set(region) != {"x", "y", "width", "height"}:
                    raise ValueError("region must be an object with exact keys x, y, width, height")
                vision._box(size, region["x"], region["y"], region["width"], region["height"])
            if protected is not None:
                vision._validate_regions(size, protected)
        except ValueError as exc:
            raise Rejected(str(exc)) from exc
        candidate, cand_state, snap_frame = self._candidate_with_frame(editor, snap)
        frames = []
        try:
            current_frame = editor.previous
            overall = (vision.compare_versions(snap_frame, current_frame, document_size=size)
                       if snap_frame.size == current_frame.size else None)
            detail = {}
            full_source = "full-resolution rendered PNG"
            if region is not None or protected is not None:
                if snap_frame.size == size and current_frame.size == size:
                    detail, frames = vision.compare_regions(
                        snap_frame, current_frame, document_size=size,
                        region=region, protected_regions=protected)
                else:
                    full_source = "PhotoCraft doc.save PNG (1:1 checkpoint comparison)"
                    native_cur = {**state, "revision": state["native_revision"]}
                    with vision._full_size_frame(candidate, cand_state) as (before_full, _), \
                            vision._full_size_frame(editor.engine, native_cur) as (after_full, _):
                        detail, frames = vision.compare_regions(
                            before_full, after_full, document_size=size,
                            region=region, protected_regions=protected)
                        if overall is None:
                            overall = vision.compare_versions(
                                before_full.convert("RGBA"), after_full.convert("RGBA"),
                                document_size=size)
            _check(editor.state() == state, "Live document changed during checkpoint comparison")
        except ValueError as exc:
            raise Rejected(str(exc)) from exc
        finally:
            candidate.close()
        body = {
            "document": editor.document,
            "revision": state["revision"],
            "checkpoint": snap.describe(),
            "document_size": list(size),
            "overall": overall,
            "frames": ["checkpoint-before-1to1", "current-after-1to1"] if frames else [],
        }
        if "region" in detail:
            detail["region"]["source"] = full_source
            body["region"] = detail["region"]
        if "protected_regions" in detail:
            body["protected_regions"] = detail["protected_regions"]
            body["protected_source"] = full_source
        return {"content": [{"type": "text", "text": json.dumps(body)}, *frames]}

    def _capture(self, editor, state):
        source = editor.engine.dst / editor.engine_path
        _check(source.parent == editor.engine.dst and source.suffix == ".pcraft",
               "Inspect and save a native project first")
        token = secrets.token_hex(16)
        path = self._path(token)
        _copy(source, path)
        try:
            image = editor.previous
            snap = Snapshot(token, state["revision"], self.branches[self.current], self.current,
                            _sha(path), _structure(state), image.size,
                            hashlib.sha256(image.tobytes()).hexdigest())
            candidate, _ = self._candidate(editor, snap)
            candidate.close()
            _check(editor.state() == state, "Live document changed during snapshot")
            return snap
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def _stage(self, editor, state, snap):
        candidate, native = self._candidate(editor, snap)
        try:
            staged = copy.copy(editor)
            staged.engine = candidate
            staged.engine_path = native["path"]
            staged.revision_offset = state["revision"] + 1 - native["revision"]
            staged.last = None
            output = staged.observe()
            _check(staged.observed_revision == state["revision"] + 1 and not staged.blocked,
                   "Invalid restored revision")
            _check(_structure(staged.state()) == snap.structure and
                   staged.previous.size == snap.size and
                   hashlib.sha256(staged.previous.tobytes()).hexdigest() == snap.pixel_sha256,
                   "Staged observation no longer matches checkpoint")
            _check(editor.state() == state, "Live document changed during restore")
            return staged, output
        except BaseException:
            candidate.close()
            raise

    def _import_handoff(self, editor, rev):
        """Trust only the exact handoff leaf issued by this paused session."""
        source = editor.engine.dst / self.handoff
        _check(source.is_file() and source.resolve() == source and source.stat().st_nlink == 1
               and 0 < source.stat().st_size <= 180_000_000, "Unavailable or unsupported handoff")
        token = secrets.token_hex(16)
        path = self._path(token)
        _copy(source, path)
        try:
            digest = _sha(path)
            session, native = self._open(editor, path, digest)
            with session:
                image = pixels(editor.render(engine=session, state=native))
            _check(_sha(source) == digest, "Handoff changed while reopening; finish saving first")
            return Snapshot(token, rev + 1, self.frozen, self.current, digest, _structure(native),
                            image.size, hashlib.sha256(image.tobytes()).hexdigest())
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def _control(self, editor, state, name):
        rev = state["revision"]
        summary = dict(document=editor.document, revision=rev, active_branch=self.current)
        if name == "pause":
            _check(not self.paused, "Already paused")
            snap = self._capture(editor, state)
            self.snapshots[snap.token] = snap
            self.branches[self.current] = self.frozen = snap.token
            self.paused = True
            return _reply(**summary, paused=True, **snap.describe())
        _check(self.paused and self.frozen, "Pause the editor first")
        frozen = self.snapshots[self.frozen]
        if name == "handoff":
            _check(self.handoff is None, "A handoff already exists; save and close it before resuming")
            path = editor.engine.dst / ("handoff-" + secrets.token_hex(16) + ".pcraft")
            _copy(self._path(self.frozen), path)
            if _sha(path) != frozen.sha256:
                path.unlink(missing_ok=True)
                raise Rejected("Checkpoint integrity mismatch")
            self.handoff = path.name
            return _reply(**summary, paused=True, handoff=self.handoff, checkpoint=self.frozen,
                          instruction="Save and close this exact handoff copy before calling resume")
        if name == "cancel_handoff":
            _check(self.handoff, "No outstanding handoff")
        imported = bool(self.handoff) and name == "resume"
        snap = self._import_handoff(editor, rev) if imported else frozen
        staged = None
        try:
            staged, output = self._stage(editor, state, snap)
            if imported:
                path = editor.engine.dst / self.handoff
                _check(path.resolve() == path and _sha(path) == snap.sha256,
                       "Handoff changed during staging; finish saving first")
        except BaseException:
            if imported:
                self._path(snap.token).unlink(missing_ok=True)
            if staged is not None:
                staged.engine.close()
            raise
        old = editor.engine
        editor.__dict__.update(staged.__dict__)
        self.snapshots[snap.token] = snap
        self.branches[self.current] = snap.token
        self.paused = False
        old.close()
        note = output["content"][0]
        data = json.loads(note["text"])
        data.update(paused=False, active_branch=self.current, handoff_loaded=imported,
                    handoff_cancelled=name == "cancel_handoff",
                    resumed_from=snap.describe(), undo_history_reset=True)
        note["text"] = json.dumps(data)
        self.handoff = self.frozen = None
        return output

    def _validate(self, editor, name, args):
        schema = next((t["inputSchema"] for t in definitions() if t["name"] == name), None)
        _check(schema and isinstance(args, dict)
               and set(schema["required"]) <= set(args) <= set(schema["properties"]),
               "Invalid workflow arguments")
        _check(args["document"] == editor.document, "Wrong document")
        _check(type(args["revision"]) is int, "Invalid revision")
        if "request" in args:
            _check(isinstance(args["request"], str) and 1 <= len(args["request"]) <= 128,
                   "Invalid request id")
        if "branch" in args:
            _check(isinstance(args["branch"], str) and _BRANCH.fullmatch(args["branch"]),
                   "Use a branch name with 1..40 letters, digits, - or _")
        if "checkpoint" in args:
            _check(isinstance(args["checkpoint"], str) and args["checkpoint"] in self.snapshots,
                   "Unknown checkpoint")
        _check(not editor.blocked, "Inspect document first")
        state = editor.state()
        _check(editor.observed_revision == state["revision"], "Inspect document first")
        return state

    def _record(self, editor, request, fingerprint, output):
        # The accepted edit must never be replayed due to an index I/O failure.
        editor.seen[request] = copy.deepcopy(fingerprint)
        editor.last = request, editor.observed_revision, output
        index = {"version": 1, "active_branch": self.current, "branch_heads": self.branches,
                 "paused": self.paused, "frozen": self.frozen, "handoff": self.handoff,
                 "checkpoints": [s.describe() for s in self.snapshots.values()]}
        temp = self.store / ("index-" + secrets.token_hex(16) + ".tmp")
        try:
            if self.store.resolve() != self.store:
                raise OSError("Checkpoint directory changed")
            with temp.open("x", encoding="utf-8") as stream:
                json.dump(index, stream, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            temp.replace(self.store / "index.json")
        except OSError:
            note = output["content"][0]
            data = json.loads(note["text"])
            data.setdefault("warnings", []).append(
                "Operation accepted but recovery index could not be updated. Do not retry this write.")
            note["text"] = json.dumps(data)
        return output

    def call(self, editor, name, args):
        state = self._validate(editor, name, args)
        rev = state["revision"]
        if name == "list_checkpoints":
            _check(args["revision"] == rev, "Stale revision")
            return _reply(document=editor.document, revision=rev, active_branch=self.current,
                          paused=self.paused, handoff=self.handoff, branch_heads=self.branches,
                          checkpoints=[s.describe() for s in self.snapshots.values()])
        if name == "compare_checkpoint":
            _check(args["revision"] == rev, "Stale revision")
            return self._compare(editor, state, args)
        request = args["request"]
        fingerprint = {"workflow_tool": name, **args}
        if request in editor.seen:
            _check(fingerprint == editor.seen[request], "Request id conflict")
            _check(editor.last and editor.last[:2] == (request, rev), "Already attempted. Inspect document")
            return editor.last[2]
        _check(args["revision"] == rev, "Stale revision")
        if name in ("pause", "handoff", "resume", "cancel_handoff"):
            output = self._control(editor, state, name)
            return self._record(editor, request, fingerprint, output)
        _check(not self.paused, "Resume before modifying checkpoints or branches")
        branch = args.get("branch", self.current)
        if name == "create_branch":
            _check(branch not in self.branches, "Branch already exists")
        if name == "switch_branch":
            _check(branch != self.current and branch in self.branches, "Expected a different existing branch")

        outgoing = self._capture(editor, state)
        if name in ("restore_checkpoint", "switch_branch"):
            target = args.get("checkpoint") or self.branches[branch]
            snap = self.snapshots[target]
            try:
                staged, output = self._stage(editor, state, snap)
            except BaseException:
                self._path(outgoing.token).unlink(missing_ok=True)
                raise
            old = editor.engine
            editor.__dict__.update(staged.__dict__)
            self.branches[self.current] = outgoing.token
            self.current = branch
            self.branches[branch] = target
            old.close()
            rev = editor.observed_revision
            note = output["content"][0]
            data = json.loads(note["text"])
            data.update(active_branch=branch, restored_from=snap.describe(),
                        outgoing_checkpoint=outgoing.token, undo_history_reset=True)
            note["text"] = json.dumps(data)
        else:
            self.branches[self.current] = outgoing.token
            self.branches[branch] = outgoing.token
            output = _reply(document=editor.document, revision=rev, active_branch=self.current,
                            branch_heads=self.branches, **outgoing.describe())
        self.snapshots[outgoing.token] = outgoing
        return self._record(editor, request, fingerprint, output)
