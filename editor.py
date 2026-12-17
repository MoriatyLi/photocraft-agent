"""Small, single-document MCP editor backed by one PhotoCraft serve process."""
import hashlib
import json
import re
import secrets
import shutil
import sys
import tempfile
from pathlib import Path

from PIL import Image

from engine import Session, pixels, EngineError, TransportError
from masks import planes, mask_native_region
from probe import sample
from stdio import Rejected, serve

import auto_exposure
import interchange
import camera_raw
import effective_masks
import discovery
import geometry_tools
import masked_geometry
import layer_tree
import tonal
import vision
import monitor
import selection_tools
import retouch
import vector_tools
import workflow

CURVES = "layer.newAdjustmentLayer.curves"
SMART = "layer.smartObjects.convertToSmartObject"
BLUR = "filter.blur.gaussianBlur"
RAW = "filter.cameraRaw"
UPDATE = "layer.smartFilter.setParams"
TOGGLE = "layer.smartFilter.setVisible"
MOVE_FILTER = "layer.smartFilter.move"
FILTER_MASK_STATE = "layer.smartFilter.disableFilterMask"
FILTER_MASK_REMOVE = "layer.smartFilter.deleteFilterMask"
RECT = "select.rect"
LASSO = "select.lasso"
SKY = "select.sky"
DUPLICATE = "layer.duplicate"
RENAME = "layer.renameLayer"
BRUSH = "paint.stroke"
SELECTION_MODES = {"replace", "add", "subtract", "intersect"}
MASK_PROPERTIES = "layer.layerMask.edit"
MASK_FROM_SELECTION = {"layer.layerMask.revealSelection", "layer.layerMask.hideSelection"}
MASK_CREATE = {"layer.layerMask.revealAll", "layer.layerMask.hideAll"} | MASK_FROM_SELECTION
MASK_EXISTING = {"layer.layerMask.enabled", "layer.layerMask.delete"}
SELECTION_SHAPE = {"select.modify.expand", "select.modify.contract", "select.modify.feather"}
ACTIONS = {
    **tonal.ACTIONS,
    **geometry_tools.ACTIONS,
    masked_geometry.WARP: "Full-canvas unmasked duplicate, four interior cubic offsets [[dx,dy],...] in row order, max short side/16, interpolation nearest or bilinear.",
    geometry_tools.AFFINE: geometry_tools.ACTIONS[geometry_tools.AFFINE] + " " + masked_geometry.HELP,
    **layer_tree.ACTIONS,
    **selection_tools.ACTIONS,
    **retouch.ACTIONS,
    geometry_tools.NEW: "New blank pixel layer: name, optional mode/opacity. Use {} for a Normal top retouch layer.",
    **vector_tools.ACTIONS,
    LASSO: "3..256 document-coordinate pairs; optional mode, feather 0..64 px, antiAlias boolean",
    SKY: "native sky selection; optional threshold and softness 0..100, mode and sampleAllLayers",
    DUPLICATE: "optional name; duplicate selected layer inside the same document",
    RENAME: "name: short printable layer name",
    BRUSH: "target pixels or mask; 2..1024 [x,y,pressure] triples, size 0.5..512 px, hardness and flow 0..1, color #rrggbb; normal pressure-size and opacity controls",
    "select.deselect": "no parameters",
    "select.inverse": "no parameters; requires a selection",
    **{cmd: "radius in pixels: 0.1..1000 feather or 1..500 expand/contract; optional applyAtCanvasBounds boolean"
       for cmd in sorted(SELECTION_SHAPE)},
    **{cmd: "no parameters; selected layer only; creates a pixel mask" for cmd in sorted(MASK_CREATE)},
    "layer.layerMask.enabled": "no parameters; toggles the selected layer pixel mask",
    "layer.layerMask.delete": "no parameters; deletes the selected layer pixel mask without applying it",
    MASK_PROPERTIES: "density 0..100 percent and/or feather 0..1000 pixels on existing pixel mask",
    CURVES: "points/red/green/blue: independent lists of 2..19 [x,y] integer pairs 0..255, ascending x",
    SMART: "no parameters, pixel layer without selection",
    BLUR: "radius: 0.1..1000 px, smart object only",
    RAW: "Smart object only. Supported Camera Raw parameters: " + camera_raw.FORM,
    UPDATE: "index and radius (Gaussian) or Camera Raw parameters; nested Camera Raw groups replace that complete group",
    TOGGLE: "index and visible boolean",
    MOVE_FILTER: "index and to, zero-based existing filter slots; index and to must differ",
    FILTER_MASK_STATE: "enabled: boolean, explicitly changes the existing smart-filter mask on the current Smart Object",
    FILTER_MASK_REMOVE: "no parameters; remove current Smart Object's smart-filter mask, with native undo",
    "edit.undo": "no parameters",
}


def definitions():
    fields = {"document": {"type": "string"}, "revision": {"type": "integer"},
              "layer": {"type": "integer"}, "request": {"type": "string", "minLength": 1},
              "command": {"type": "string", "enum": list(ACTIONS)},
              "params": {"type": "object"}}
    view = {"document": {"type": "string"}, "revision": {"type": "integer"}}
    region = {k: {"type": "integer", "minimum": 0 if k in ("x","y") else 1}
              for k in ("x", "y", "width", "height")}
    region_item = {"type": "object", "properties": region | {"label": {"type": "string", "minLength": 1, "maxLength": 64}},
                   "required": ["x", "y", "width", "height"], "additionalProperties": False}
    def observe_tool(name, description, props):
        return {"name": name, "description": description,
                "inputSchema": {"type": "object", "properties": props,
                                "required": list(props), "additionalProperties": False}}
    return [
        observe_tool("inspect_region", "Return a native-resolution PNG crop from the current rendered revision.", view | region),
        observe_tool("inspect_mask", "Return a native-resolution raw U8 mask crop, not effective render coverage.", view | region | {"label": {"type": "string"}}),
        observe_tool("inspect_effective_mask", "Return layer mask coverage rendered by a separate native engine; excludes ancestors, filters, opacity and layer pixels.", view | region | {"layer": {"type": "integer"}}),
        observe_tool("inspect_effective_filter_mask", "Return 8-bit smart-filter-mask blend coverage, not the rendered filter result. This engine uses density but ignores the mask feather flag.", view | region | {"layer": {"type": "integer"}}),
        observe_tool("analyze_image", "Compute per-channel histograms and clipping on decoded current PNG pixels.", view),
        observe_tool("analyze_region", "Compute RGB and luma statistics (mean, std, P05/P50/P95, near-endpoint clipping, local contrast) for 1..8 ROIs at native resolution; shares one export if preview is a proxy.", view | {"regions": {"type": "array", "minItems": 1, "maxItems": vision.MAX_ANALYZE_REGIONS, "items": region_item}}),
        observe_tool("compare_last_edit", "Compare actual pixels of the current render to its last observed predecessor.", view),
        observe_tool("list_history", "Return engine history for the current revision.", view),
        observe_tool("export_document", "Write a new PNG, pilot PSD or native Pcraft inside the private output folder; never overwrite.", view | {"name": {"type": "string"}}),
        {"name": "inspect_document", "description": "Read current state and actual PNGs; large renders may be labeled proxies. "
         "Raw mask overlays mark low coverage in red; not an effective-render mask.",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "edit_and_observe", "description": "One edit. Use document, revision and layer "
         "from the last observation and a fresh request id. " + json.dumps(ACTIONS),
         "inputSchema": {"type": "object", "properties": fields, "required": list(fields),
                         "additionalProperties": False}},
    ] + [auto_exposure.definition()] + discovery.definitions() + workflow.definitions()


def require(ok, msg="Invalid command parameters"):
    if not ok:
        raise Rejected(msg)


def parameters(command, p, state, active, snapshot=None, expected_sha256=None):
    require(isinstance(p, dict) and command in ACTIONS)
    if command in tonal.ACTIONS:
        return tonal.parameters(command, p, state, active)
    if command in layer_tree.ACTIONS:
        return layer_tree.parameters(command, p, state, active, snapshot)
    if command == masked_geometry.WARP or (command == geometry_tools.AFFINE and "selectionPolicy" in p):
        return masked_geometry.extra(command,p,state,active,snapshot)
    if command == geometry_tools.AFFINE and "maskPolicy" in p:
        return masked_geometry.parameters(command, p, state, active, snapshot, expected_sha256)
    if command == geometry_tools.NEW and not p:
        return retouch.parameters(command,p,state,active,snapshot)
    if command in geometry_tools.ACTIONS:
        return geometry_tools.parameters(command, p, state, active, snapshot)
    if command in vector_tools.ACTIONS:
        return vector_tools.parameters(command, p, state, active, snapshot)
    if command in retouch.ACTIONS:
        return retouch.parameters(command, p, state, active, snapshot)
    if command in selection_tools.ACTIONS:
        return selection_tools.parameters(command, p, state)
    if command == LASSO:
        require({"points"} <= p.keys() <= {"points", "mode", "feather", "antiAlias"})
        pts, feather = p["points"], p.get("feather", 0)
        require(isinstance(pts, list) and 3 <= len(pts) <= 256)
        for pair in pts:
            require(isinstance(pair, list) and len(pair) == 2 and
                    all(type(v) in (float, int) for v in pair) and
                    0 <= pair[0] <= state["width"] and 0 <= pair[1] <= state["height"])
        require(len({tuple(pair) for pair in pts}) >= 3 and type(feather) in (float, int)
                and 0 <= feather <= 64 and type(p.get("antiAlias", True)) is bool)
        require(isinstance(p.get("mode", "replace"), str) and p.get("mode", "replace") in SELECTION_MODES)
    elif command == SKY:
        require(p.keys() <= {"mode", "sampleAllLayers", "threshold", "softness"})
        require(isinstance(p.get("mode", "replace"), str) and p.get("mode", "replace") in SELECTION_MODES)
        require(type(p.get("sampleAllLayers", True)) is bool and
                all(type(p[k]) in (int, float) and 0 <= p[k] <= 100
                    for k in ("threshold", "softness") if k in p))
    elif command in (DUPLICATE, RENAME):
        require(p.keys() <= {"name"} and (command != RENAME or "name" in p))
        if "name" in p:
            require(isinstance(p["name"], str) and 0 < len(p["name"].strip()) <= 96
                    and p["name"].isprintable(), "Invalid layer name")
    elif command == BRUSH:
        required = {"target", "points", "size", "hardness", "flow", "color"}
        require(required <= p.keys() <= required | {"opacity","pressureOpacity"})
        target = p["target"]
        require(isinstance(target, str) and target in ("pixels", "mask") and
                ((target == "pixels" and active["kind"] == "Pixel") or
                 (target == "mask" and active["hasMask"])), "Incompatible explicit brush target")
        require(isinstance(p["color"], str) and re.fullmatch(r"#[0-9a-fA-F]{6}",p["color"]),
                "Brush needs a hex RGB color")
        ranges = {"size": (.5,512), "hardness": (0,1), "flow": (0,1), "opacity": (0,1)}
        require(all(type(p[k]) in (int,float) and ranges[k][0] <= p[k] <= ranges[k][1]
                    for k in ranges if k in p))
        require(type(p.get("pressureOpacity",False)) is bool)
        pts=p["points"]
        require(isinstance(pts,list) and 2 <= len(pts) <= 1024)
        for pt in pts:
            require(isinstance(pt,list) and len(pt)==3 and
                    all(type(v) in (int,float) for v in pt) and
                    0 <= pt[0] < state["width"] and 0 <= pt[1] < state["height"] and 0 <= pt[2] <= 1)
        require(sum(((b[0]-a[0])**2+(b[1]-a[1])**2)**.5 for a,b in zip(pts,pts[1:])) <= 24_000,
                "Brush path too long; split it into shorter strokes")
        result=dict(p)
        result["brush"]={"pressureSize":True,"pressureOpacity":result.pop("pressureOpacity",False)}
        result.update(mode="normal",spacing=.16,seed=0)
        return result
    elif command in SELECTION_SHAPE:
        require(state["hasSelection"], "Make a selection first")
        low, high = (.1, 1000) if command.endswith(".feather") else (1, 500)
        require({"radius"} <= p.keys() <= {"radius", "applyAtCanvasBounds"} and
                type(p["radius"]) in (int, float) and low <= p["radius"] <= high)
        require(type(p.get("applyAtCanvasBounds", False)) is bool)
    elif command == MASK_PROPERTIES:
        require(active["hasMask"], "Selected layer has no pixel mask")
        ranges = {"density": 100, "feather": 1000}
        require(p and p.keys() <= ranges.keys() and
                all(type(value) in (int, float) and 0 <= value <= ranges[k] for k, value in p.items()))
    elif command in MASK_CREATE | MASK_EXISTING:
        require(not p, "This mask command accepts no parameters")
        require(active["hasMask"] == (command in MASK_EXISTING),
                "Mask creation requires no existing mask; other mask operations require one")
        if command in MASK_FROM_SELECTION:
            require(state["hasSelection"], "Make a selection first")
    elif command == CURVES:
        require(p and p.keys() <= {"points", "red", "green", "blue"})
        for points in p.values():
            require(isinstance(points, list) and 2 <= len(points) <= 19)
            last = -1
            for pair in points:
                require(isinstance(pair, list) and len(pair) == 2 and
                        all(type(v) is int and 0 <= v <= 255 for v in pair) and pair[0] > last)
                last = pair[0]
    elif command in (BLUR, RAW, UPDATE, TOGGLE, MOVE_FILTER):
        require(active["kind"] == "Smart Object", "Convert a pixel layer to a smart object first")
        target = command
        if command in (UPDATE, TOGGLE, MOVE_FILTER):
            index = p.get("index")
            require(type(index) is int and 0 <= index < len(active["smartFilters"]))
            if command == MOVE_FILTER:
                require(p.keys() == {"index", "to"} and type(p["to"]) is int and
                        0 <= p["to"] < len(active["smartFilters"]) and p["to"] != index)
                return p
            if command == TOGGLE:
                require(p.keys() == {"index", "visible"} and type(p["visible"]) is bool)
                return p
            target = active["smartFilters"][index]["command"]
            p = {k: v for k, v in p.items() if k != "index"}
        require(target in (BLUR, RAW))
        if target == BLUR:
            require(p.keys() == {"radius"} and type(p["radius"]) in (int, float)
                    and 0.1 <= p["radius"] <= 1000)
        else:
            camera_raw.validate(p)
        if command == UPDATE:
            return {"index": index, "params": p}
    else:
        require(not p)
        if command == SMART:
            require(active["kind"] == "Pixel" and not state["hasSelection"])
    return p


class Editor:
    def __init__(self, engine, source=None):
        self.engine = engine
        self.monitor_root = engine.root
        self.workflow = workflow.Workflow(engine.root)
        self.revision_offset = 0
        self.document = secrets.token_hex(12)
        self.seen = {}
        self.previous = self.last = self.observed_revision = self.last_diff = None
        self.observed_document_size = None
        self.observed_snapshot_sha = None
        self.observed_masks = []
        self.blocked = True
        self.raw_development = None
        if source is None:
            dest = engine.src / f"source-{self.document}.png"
            sample(dest)
        else:
            source = Path(source)
            require(source.is_file() and source.stat().st_size <= 180_000_000,
                    "Use a local PNG, JPEG, PSD, supported RAW or native Pcraft file no larger than 180 MB")
            if source.suffix.casefold() in interchange.RAW:
                decoded = engine.src / f"decoded-{self.document}.png"
                self.raw_development = interchange.develop(source,decoded)
                source = decoded
            if source.suffix.casefold() in (".pcraft",".psd"):
                # Only explicit operator CLI startup accepts files, never MCP request paths.
                ext = source.suffix.casefold()[1:]
            else:
                with Image.open(source, formats=["PNG", "JPEG"]) as im:
                    require(im.mode == "RGB" and im.width * im.height <= vision.MAX_EXPORT_PIXELS
                            and getattr(im, "n_frames", 1) == 1, "Use one RGB8 frame at up to 36 MP")
                    if im.format == "PNG":
                        with source.open("rb") as data:
                            require(data.read(26)[24:26] == b"\x08\x02", "Use 8-bit RGB PNG")
                    im.load()
                    ext = "png" if im.format == "PNG" else "jpg"
            dest = engine.src / f"source-{self.document}.{ext}"
            shutil.copyfile(source, dest)
        self.engine_path = dest.name
        opened = engine.call("doc.open", path=dest.name)
        require(opened["index"] == 0 and not opened["warnings"], "Unverified document open")
        initial = self.state()
        require(initial["mode"] == "Rgb" and initial["depth"] == 8
                and 0 < initial["width"] * initial["height"] <= vision.MAX_EXPORT_PIXELS,
                "Use RGB8 projects up to 36 MP")

    def state(self):
        session = self.engine.call("session.list")
        require(len(session["documents"]) == 1 and session["active"] == 0, "Unexpected document")
        summary = session["documents"][0]
        state = self.engine.call("doc.inspect")
        require(summary.get("path") == state.get("path") == self.engine_path
                and summary.get("revision") == state.get("revision"), "Document identity changed")
        state["native_revision"] = state["revision"]
        state["revision"] += self.revision_offset
        return state

    def render(self, *, engine=None, state=None):
        engine = engine or self.engine
        state = state or self.state()
        limit = max(state["width"], state["height"])
        sides = (0, 1536, 1024, 768) if limit <= 1536 else (1536, 1024, 768)
        last = None
        for side in sides:
            try:
                return engine.render(side) if side else engine.render()
            except TransportError:
                raise
            except EngineError as exc:
                if not any(x in str(exc).casefold() for x in ("exceeds", "too large", "preview png")):
                    raise
                last = exc
        raise EngineError("Render exceeded preview budget at all sizes") from last

    def observe(self):
        self.blocked = True
        state = self.state()
        frame = self.render(state=state)
        current = pixels(frame)
        size = (state["width"], state["height"])
        require(current.width <= size[0] and current.height <= size[1],
                "Unexpected preview size")
        changed = None
        diff = self.last_diff
        if self.observed_revision != state["revision"]:
            diff = None
            if (self.previous is not None and self.previous.size == current.size
                    and self.observed_document_size == size):
                diff = vision.compare_versions(self.previous, current, document_size=size)
                changed = diff["changed_xywh"]
        elif self.previous is not None:
            require(self.previous.tobytes() == current.tobytes(),
                    "Pixels changed without a revision change")
        name = f"{self.document}-v{state['revision']}.pcraft"
        save = self.engine.call("doc.save", path=name)
        require(save.get("path") == name, "Unexpected save path")
        self.engine_path = name
        labels, frames, mask_info = ["composite"], [frame], []
        for label, gray, overlay in planes(self.engine.dst / name, state, current,
                                          metadata=mask_info, allow_proxy=True):
            labels.extend([label, label+"-overlay"])
            frames.extend([gray, overlay])
        with (self.engine.dst / name).open("rb") as checkpoint:
            snapshot_sha = hashlib.file_digest(checkpoint, "sha256").hexdigest()
        require(self.state()["revision"] == state["revision"], "Revision changed during render")
        info = {"document": self.document, "revision": state["revision"], "layer": state["activeLayer"], "selectedLayers": state["selectedLayers"],
                "frames": labels, "changed_xywh": changed, "project": name, "warnings": save["warnings"],
                "mask_info": mask_info, "render_size": list(current.size), "proxy": current.size != size,
                "change_coordinates": "rendered frame, top-left"}
        for key in ("width", "height", "mode", "depth", "layers", "selectionBounds", "history"):
            info[key] = state[key]
        if self.raw_development is not None:
            info["raw_development"] = self.raw_development
        self.previous = current
        self.observed_revision = state["revision"]
        self.observed_document_size = size
        self.observed_snapshot_sha = snapshot_sha
        self.observed_masks = mask_info
        self.last_diff = diff
        self.blocked = False
        return {"content": [{"type": "text", "text": json.dumps(info)}, *frames]}

    def view(self, name, args):
        region = ("x", "y", "width", "height") if name in ("inspect_region","inspect_mask","inspect_effective_mask","inspect_effective_filter_mask") else ()
        extra = ({"label"} if name == "inspect_mask"
                 else {"layer"} if name in ("inspect_effective_mask","inspect_effective_filter_mask")
                 else {"regions"} if name == "analyze_region"
                 else set())
        require(isinstance(args, dict) and args.keys() == {"document", "revision", *region} | extra)
        require(args["document"] == self.document, "Wrong document")
        state = self.state()
        rev = state["revision"]
        require(type(args["revision"]) is int and args["revision"] == rev, "Stale revision")
        require(not self.blocked and self.observed_revision == rev, "Inspect document first")
        size = (state["width"], state["height"])
        frames = []
        try:
            if name == "inspect_region":
                if self.previous.size == size:
                    data, frame = vision.inspect_region(self.previous, *(args[k] for k in region),
                                                        document_size=size)
                else:
                    native = {**state, "revision": state["native_revision"]}
                    data, frame = vision.inspect_engine_region(self.engine, native, *(args[k] for k in region))
                    data["revision"] = rev
                frames.append(frame)
            elif name == "inspect_mask":
                label = args["label"]
                require(isinstance(label, str) and 1 <= len(label) <= 80, "Invalid mask label")
                frames.append(mask_native_region(self.engine.dst / self.engine_path, state, label,
                                                 *(args[k] for k in region)))
                data = {"label": label, "xywh": [args[k] for k in region],
                        "representation": "raw_u8", "effective_mask": "not_observed"}
            elif name in ("inspect_effective_mask","inspect_effective_filter_mask"):
                require(type(args["layer"]) is int and args["layer"] > 0, "Invalid mask layer")
                read_mask = (effective_masks.effective_filter_mask_region
                             if name == "inspect_effective_filter_mask" else effective_masks.effective_mask_region)
                data, frame = read_mask(
                    self.engine.cli, self.engine.dst / self.engine_path, state, args["layer"],
                    *(args[k] for k in region))
                require(self.state() == state, "Document changed while inspecting mask")
                frames.append(frame)
            elif name == "analyze_image":
                data = vision.analyze_image(self.previous, document_size=size)
            elif name == "analyze_region":
                if self.previous.size == size:
                    data = vision.analyze_region(self.previous, args["regions"], document_size=size)
                    data["revision"] = rev
                else:
                    native = {**state, "revision": state["native_revision"]}
                    data = vision.analyze_engine_regions(self.engine, native, args["regions"])
                    data["revision"] = rev
            elif name == "compare_last_edit":
                require(self.last_diff is not None, "No preceding same-size revision")
                data = self.last_diff
            else:
                data = {k: state[k] for k in ("history", "canUndo") if k in state}
        except ValueError as exc:
            raise Rejected(str(exc)) from exc
        note = {"document": self.document, "revision": rev, "observation": data}
        return {"content": [{"type": "text", "text": json.dumps(note)}, *frames]}

    def export(self, args):
        require(isinstance(args, dict) and args.keys() == {"document", "revision", "name"})
        require(args["document"] == self.document, "Wrong document")
        require(not self.workflow.paused and not self.blocked, "Inspect an active session before export")
        state = self.state()
        require(type(args["revision"]) is int and args["revision"] == state["revision"]
                == self.observed_revision, "Stale revision")
        name = args["name"]
        require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\.(png|pcraft|psd)", name),
                "Use a short filename ending in .png, .psd or .pcraft; no directories")
        dest = self.engine.dst / name
        require(not dest.exists() and not dest.is_symlink(), "Export already exists")
        tmp = self.engine.dst / f"export-{secrets.token_hex(12)}{dest.suffix}"
        try:
            warnings = []
            if dest.suffix == ".psd":
                warnings = [interchange.export_psd(self,tmp,state)]
                src = tmp
            elif dest.suffix == ".png":
                out = self.engine.call("doc.save",path=tmp.name)
                warnings = out["warnings"]
                src = tmp
            else:
                src = self.engine.dst / self.engine_path
                require(src.suffix == ".pcraft" and src.is_file(), "No observed project snapshot")
            require(self.state()["revision"] == state["revision"], "Revision changed during export")
            digest = hashlib.sha256()
            with src.open("rb") as f, dest.open("xb") as target:
                try:
                    while chunk := f.read(1024 * 1024):
                        target.write(chunk)
                        digest.update(chunk)
                except BaseException:
                    target.close()
                    dest.unlink(missing_ok=True)
                    raise
        finally:
            tmp.unlink(missing_ok=True)
        body = {"name": name, "sha256": digest.hexdigest(), "warnings": warnings,
                "document": self.document, "revision": state["revision"]}
        return {"content": [{"type": "text", "text": json.dumps(body)}]}

    def call(self, name, args):
        previous, prior_revision = self.previous, self.observed_revision
        result = self._call(name, args)
        if self.observed_revision != prior_revision and self.previous is not None:
            data = json.loads(result["content"][0]["text"])
            if "frames" in data:
                monitor.publish(self.monitor_root, data, self.previous, previous)
        return result

    def _call(self, name, args):
        if name == auto_exposure.TOOL:
            return auto_exposure.run(self,args)
        if name == "export_document":
            return self.export(args)
        if name in workflow.NAMES:
            return self.workflow.call(self, name, args)
        if name in discovery.NAMES:
            return discovery.call(self.engine, name, args, ACTIONS)
        if name in ("inspect_region", "inspect_mask", "inspect_effective_mask", "inspect_effective_filter_mask", "analyze_image", "analyze_region", "compare_last_edit", "list_history"):
            return self.view(name, args)
        if name == "inspect_document" and args == {}:
            require(not self.workflow.paused, "Editor paused; resume the session before observing")
            return self.observe()
        require(name == "edit_and_observe" and isinstance(args, dict)
                and args.keys() == {"document", "layer", "revision", "request", "command", "params"})
        require(args["document"] == self.document, "Wrong document")
        request = args["request"]
        require(isinstance(request, str) and 0 < len(request) <= 128)
        require(not self.workflow.paused, "Editor paused; resume the session before writing")
        require(not self.blocked, "Inspect document before writing")
        state = self.state()
        if request in self.seen:
            require(args == self.seen[request], "Request id conflict")
            require(self.last and self.last[:2] == (request, state["revision"]),
                    "Already attempted. Inspect document")
            return self.last[2]
        require(type(args["revision"]) is int and args["revision"] == state["revision"],
                "Stale revision")
        require(type(args["layer"]) is int and (state["selectedLayers"] == [args["layer"]]
                or args["command"] in (layer_tree.SELECT, "edit.undo"))
                and args["layer"] == state["activeLayer"], "Wrong target layer")
        command = args["command"]
        require(isinstance(command, str) and command in ACTIONS, "Unknown editor command")
        tree = layer_tree.hierarchy(state["layers"])
        require(args["layer"] in tree, "Layer missing from live tree")
        layer, parents, _ = tree[args["layer"]]
        mask_edit = command in (MASK_CREATE | MASK_EXISTING | {MASK_PROPERTIES} | vector_tools.ACTIONS.keys())
        if command not in (layer_tree.SELECT, "edit.undo"):
            snapshot = self.engine.dst / self.engine_path
            with snapshot.open("rb") as f:
                require(hashlib.file_digest(f,"sha256").hexdigest() == self.observed_snapshot_sha,
                        "Observed project digest mismatch")
            if parents or mask_edit or command in (BRUSH, RENAME, geometry_tools.PROPS) or command in retouch.NESTED_EDITS:
                rows = layer_tree._movement_snapshot(state, snapshot, tree)
                layer_tree.unlocked_path(rows, parents)
                if command != layer_tree.LOCK:
                    layer_tree.unlocked_path(rows, (args["layer"],))
        require(not parents or mask_edit or command in layer_tree.NESTED_EDITS or command in retouch.NESTED_EDITS,
                "Nested layer command is not allowlisted")
        if command in (FILTER_MASK_STATE, FILTER_MASK_REMOVE):
            entry = next((m for m in self.observed_masks if m["kind"] == "smart_filter"
                          and m.get("layer") == args["layer"]), None)
            require(layer["kind"] == "Smart Object" and self.observed_revision == state["revision"]
                    and entry is not None, "Active Smart Object has no observed filter mask")
            p = args["params"]
            require(isinstance(p, dict))
            if command == FILTER_MASK_STATE:
                require(p.keys() == {"enabled"} and type(p["enabled"]) is bool
                        and p["enabled"] != entry["enabled"], "Supply a different explicit enabled state")
            else:
                require(not p, "Remove takes no parameters")
            params = dict(p)
        else:
            params = parameters(command, args["params"], state, layer,
                                snapshot=self.engine.dst / self.engine_path, expected_sha256=self.observed_snapshot_sha)
        catalog = {row["id"]: row for row in self.engine.call("engine.commands")}
        require(command in catalog and catalog[command]["enabled"], "Command disabled in current state")
        self.seen[request] = args
        self.last = None
        self.blocked = True
        self.engine.execute(command, **params)
        after = self.state()
        require(after["revision"] > state["revision"], "No revision advance. Inspect state")
        result = self.observe()
        self.last = request, after["revision"], result
        return result


if __name__ == "__main__":
    local = Path(__file__).resolve().parent / "local"
    local.mkdir(exist_ok=True)
    directory = tempfile.mkdtemp(prefix="session-", dir=local)
    with Session(sys.argv[1], directory, "serve") as session:
        editor = Editor(session, *sys.argv[2:])
        try:
            serve(editor.call, definitions, "photocraft-agent")
        finally:
            editor.engine.close()
