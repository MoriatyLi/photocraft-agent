"""Native, isolated layer-mask coverage probe for PhotoCraft 0.10.0.

At 8407d9ccb, crates/compose/src/lib.rs::mask_vals and render_content
multiply pixel and vector masks into layer alpha; feathering is computed
canvas-wide by crates/compose/src/masks.rs::combined_mask. To measure that
operation at PNG precision, put only the saved mask descriptors and their
unchanged native tiles on an opaque neutral layer, never on the source image.
PhotoCraft, not Python, does all rasterization, feathering and composition.
Smart-filter coverage uses a separate mask and LayerMask::values_into only,
not the pixel/vector product. Neither result measures the final composite.
"""
import json
import re
import tempfile
import zipfile

from PIL import Image

from engine import EngineError, Session, TransportError, pixels
from masks import GRAY, TILE_BYTES, _document, _flatten, _read, _records, encode

_MAX_PIXELS = 36_000_000
_MAX_SIDE = 16384
_MAX_TILES = 4096


def _prepare(engine, archive, source, size):
    """Build a minimal disposable probe; don't import source content or links."""
    width, height = size
    engine.call("doc.new", width=width, height=height, background="white")
    if engine.call("doc.save", path="white.pcraft")["warnings"]:
        raise ValueError("Engine could not create a clean mask probe")
    with zipfile.ZipFile(engine.dst / "white.pcraft") as bare, \
            zipfile.ZipFile(engine.src / "probe.pcraft", "x") as probe:
        manifest = json.loads(_read(bare, "manifest.json", 32 << 20))
        target, = manifest["document"]["layers"]
        if (manifest["format_version"] != 1 or target["content"]["kind"] != "raster"
                or target["opacity"] != 1 or target["fill_opacity"] != 1
                or target["blend"] != "Normal" or not target["visible"]):
            raise ValueError("Unexpected mask probe base")
        target["mask"] = source["mask"]
        target["vector_mask"] = source.get("vector_mask")
        # Native masks live on ordinary layers, not a locked background.
        target["name"] = "Coverage"
        target["locks"] = {key: False for key in target["locks"]}
        manifest["thumbnail"] = manifest["composite"] = None
        probe.writestr("manifest.json", json.dumps(manifest, allow_nan=False))
        for member in bare.namelist():
            if member.startswith("tiles/"):
                probe.writestr(member, _read(bare, member, 8 * TILE_BYTES))
        if target["mask"] is not None:
            spec = target["mask"]["surface"]
            if spec["format"] != GRAY or len(spec["tiles"]) > _MAX_TILES:
                raise ValueError("Expected a bounded U8 layer mask")
            seen = set()
            copied = set()
            for tile in spec["tiles"]:
                digest = tile["hash"]
                key = (tile["tx"], tile["ty"])
                if (not re.fullmatch("[0-9a-f]{64}", digest) or key in seen
                        or any(type(n) is not int for n in key)):
                    raise ValueError("Invalid mask tile reference")
                seen.add(key)
                if digest not in copied:
                    name = "tiles/" + digest + ".zst"
                    probe.writestr(name, _read(archive, name, 2 * TILE_BYTES))
                    copied.add(digest)


def _render_alpha(engine, source, size, box):
    opened = engine.call("doc.open", path="probe.pcraft")
    inspected = engine.call("doc.inspect")
    layer, = inspected["layers"]
    if (opened["warnings"] or (inspected["width"], inspected["height"]) != size
            or layer["kind"] != "Pixel" or not layer["visible"]
            or layer["hasMask"] != (source["mask"] is not None)
            or layer["hasVectorMask"] != (source.get("vector_mask") is not None)):
        raise ValueError("Engine could not open an intact mask probe")
    if max(size) <= 2048:
        try:
            im = pixels(engine.render())
        except TransportError:
            raise
        except EngineError as error:
            # crates/automation/src/budgets.rs::check_png, pinned CLI serve.
            if str(error) != "automation PNG exceeds 5242880 bytes":
                raise
        else:
            if im.size != size:
                raise ValueError("Unexpected engine mask proxy")
            return im.crop(box).getchannel("A"), "doc.render"
    # Known preview edge / PNG budgets: export at native resolution before
    # taking a crop; never enlarge a preview. All other engine failures surface.
    result = engine.call("doc.save", path="coverage.png")
    if any(not re.fullmatch(r"1 layer\(s\) flattened; layers, masks and blend modes are not kept", w)
           for w in result["warnings"]):
        raise ValueError("Unexpected warning from mask probe export")
    output = engine.dst / "coverage.png"
    if output.stat().st_size > size[0]*size[1]*5 + 1024*1024:
        raise ValueError("Unexpectedly large mask probe PNG")
    with Image.open(output, formats=["PNG"]) as im:
        if im.size != size or im.mode not in ("RGB", "RGBA") or im.n_frames != 1:
            raise ValueError("Unexpected mask probe export format")
        # Opaque PNGs may not carry an explicit alpha channel.
        return im.crop(box).convert("RGBA").getchannel("A"), "doc.save PNG"


def effective_mask_region(cli, path, state, layer, x, y, width, height):
    """Return (metadata, MCP gray PNG) for one isolated layer at native scale.

    Pass a session-owned saved project matching the locked inspection. The
    caller must verify the same revision before delivering the result.
    """
    return _coverage(cli, path, state, layer, x, y, width, height, smart=False)


def effective_filter_mask_region(cli, path, state, layer, x, y, width, height):
    """Isolated mask weight for the whole filter stack, NOT a pixel delta.

    Caller provides a revision-locked snapshot, as for effective_mask_region.
    White means the mask does not attenuate the stack (also when disabled).
    The returned weight is independent of whether the stack is currently on.
    """
    return _coverage(cli, path, state, layer, x, y, width, height, smart=True)


def _filter_probe(content, live):
    # Both engine/src/smart_cmds.rs::apply_smart_filters -> filter_mask::mix
    # and compose/src/lib.rs::mask_vals on an unfeathered pixel-only layer use
    # doc/src/lib.rs::LayerMask::values_into. Filter mixing never calls
    # combined_mask; carrying feather here would add a blur absent in 0.10.0.
    # Inverted/soft selections are already represented by their stored samples.
    filters = content["smart_filters"]
    if (content["kind"] != "smart" or live["kind"] != "Smart Object"
            or live["smartFiltersEnabled"] != content["filters_enabled"]
            or [(f["command"], f["visible"]) for f in live["smartFilters"]]
            != [(f["command"], f["visible"]) for f in filters]):
        raise ValueError("Smart-filter stack and snapshot disagree")
    enabled = content["filters_enabled"]
    visible = sum(f["visible"] for f in filters)
    mask = content["filter_mask"]
    return {"mask": dict(mask, feather=0.0)}, {
        "stack_enabled": enabled, "visible_filter_count": visible,
        "mask_enabled": mask["enabled"], "feather_applied": False,
        "semantics": ("Isolated filter-stack mask weight. White = unattenuated, including "
                      "when mask disabled. An off or entirely hidden stack bypasses mixing. "
                      "PhotoCraft 0.10.0 ignores filter-mask feather metadata."),
    }


def _coverage(cli, path, state, layer, x, y, width, height, *, smart):
    if type(layer) is not int or any(type(d) is not int for d in (x, y, width, height)):
        raise ValueError("Expected integer layer and region")
    if not (1 <= width <= 2048 and 1 <= height <= 2048
            and 0 <= x <= state["width"] - width and 0 <= y <= state["height"] - height):
        raise ValueError("Mask region must be inside the document and at most 2048 px per side")
    if (state["mode"] != "Rgb" or state["depth"] != 8
            or max(state["width"], state["height"]) > _MAX_SIDE
            or state["width"] * state["height"] > _MAX_PIXELS):
        raise ValueError("Effective mask probe supports RGB8 up to 36 MP and 16384 px per side")
    with zipfile.ZipFile(path) as archive:
        doc, size = _document(archive, state)
        kinds = ("smart_filter",) if smart else ("pixel", "vector")
        descriptors = [r for r, _ in _records(doc, state)
                       if r.get("layer") == layer and r["kind"] in kinds]
        if not descriptors:
            if smart:
                raise ValueError("Layer has no smart-filter mask")
            raise ValueError("Layer has no pixel or vector mask; smart-filter masks are separate")
        source = _flatten(doc["layers"], stored=True)[layer]
        extra = {}
        if smart:
            source, extra = _filter_probe(source["content"], _flatten(state["layers"], stored=False)[layer])
        with tempfile.TemporaryDirectory(prefix="pc-mask-") as root, Session(cli, root, "serve") as probe:
            _prepare(probe, archive, source, size)
            alpha, method = _render_alpha(probe, source, size, (x, y, x + width, y + height))
    frame = encode(alpha)
    if len(frame["data"]) > ((4*1024*1024+2)//3)*4:
        raise ValueError("Effective mask PNG exceeds 4 MiB; select a smaller region")
    return {
        "layer": layer, "revision": state["revision"], "document_size": list(size),
        "xywh": [x, y, width, height], "proxy": False,
        "representation": ("isolated_smart_filter_mask_coverage_u8" if smart
                           else "isolated_layer_mask_coverage_u8"),
        "source": (f"PhotoCraft {method}: opaque neutral layer, saved filter mask via "
                   "LayerMask::values_into, alpha channel" if smart else
                   f"PhotoCraft {method}: opaque neutral layer, saved masks, alpha channel"),
        "includes": [{k: v for k, v in item.items() if k != "path"} for item in descriptors],
        "excludes": ["original content alpha", "opacity and blending", "ancestors and clipping",
                     "effects and smart filters", "selection", "final document composite"]
                    + (["pixel and vector layer masks", "filter stack visibility and output"] if smart else []),
        "precision": "8-bit PNG, not internal floating-point coverage",
        **extra,
    }, frame
