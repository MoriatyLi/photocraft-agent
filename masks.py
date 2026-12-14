"""Inspect PhotoCraft 0.10.0 snapshots, never paint or infer a missing mask.

The Pcraft format stores raw coverage, not the compositor's combined mask.
Gray/overlay pairs below visualize that raw U8 plane only. The caller supplies
the engine's composite and is responsible for checking the revision under lock.
See crates/format/src/{manifest,store}.rs and crates/compose/src/masks.rs.
"""
import base64
import io
import json
import math
import re
import subprocess
import zipfile

from PIL import Image

try:
    from compression import zstd
except ImportError:
    zstd = None
try:
    import zstandard
except ImportError:
    zstandard = None
try:
    import blake3
except ImportError:
    blake3 = None

SIDE = 256
TILE_BYTES = SIDE * SIDE
GRAY = {"mode": "Grayscale", "sample": "U8", "alpha": False}


def tile(blob, digest=None):
    """Decode a single bounded 256x256 U8 tile; no silent padding or truncation."""
    if zstd is not None:
        decoder = zstd.ZstdDecompressor()
        raw = decoder.decompress(blob, max_length=TILE_BYTES + 1)
        if not decoder.eof or decoder.unused_data:
            raise ValueError("Invalid mask frame")
    elif zstandard is not None:
        declared = zstandard.frame_content_size(blob)
        if declared > TILE_BYTES:
            raise ValueError("Oversized mask frame")
        raw = zstandard.ZstdDecompressor(max_window_size=8192).decompress(
            blob, max_output_size=TILE_BYTES + 1, allow_extra_data=False)
    else:
        # Node 24+ fallback for Python < 3.14 without the zstandard package.
        js = ("process.stdout.write(require('node:zlib').zstdDecompressSync("
              "require('node:fs').readFileSync(0),{maxOutputLength:65536}))")
        raw = subprocess.check_output(["node", "-e", js], input=blob, timeout=10,
                                      stderr=subprocess.DEVNULL)
    return _tile_image(raw, digest)


def _tile_image(raw, digest):
    if len(raw) != TILE_BYTES:
        raise ValueError("Unexpected mask tile size")
    if digest and blake3 is not None and blake3.blake3(raw).hexdigest() != digest:
        raise ValueError("Mask tile BLAKE3 mismatch")
    return Image.frombytes("L", (SIDE, SIDE), raw)


def _read(z, path, limit):
    if z.getinfo(path).file_size > limit:
        raise ValueError("Oversized project member")
    return z.read(path)


def surface(z, spec, size, *, region=None):
    """Read the stored default and only tiles intersecting the requested canvas."""
    if spec["format"] != GRAY or not re.fullmatch(r"[0-9a-fA-F]{2}", spec["default"]):
        raise ValueError("Unsupported mask format")
    left, top, width, height = region or (0, 0, *size)
    if (any(type(v) is not int for v in (left, top, width, height))
            or not 0 <= left < left + width <= size[0]
            or not 0 <= top < top + height <= size[1]
            or width * height > 64_000_000):
        raise ValueError("Invalid mask bounds or over 64 MP")
    result = Image.new("L", (width, height), int(spec["default"], 16))
    seen = set()
    positions = {}
    for t in spec["tiles"]:
        tx, ty, digest = t["tx"], t["ty"], t["hash"]
        if (type(tx) is not int or type(ty) is not int or (tx, ty) in seen
                or not re.fullmatch("[a-f0-9]{64}", digest)):
            raise ValueError("Invalid or duplicate mask tile reference")
        seen.add((tx, ty))
        x, y = tx * SIDE - left, ty * SIDE - top
        if x < width and x + SIDE > 0 and y < height and y + SIDE > 0:
            positions.setdefault(digest, []).append((x, y))
    digests = list(positions)
    for start in range(0, len(digests), 64):
        batch = digests[start:start+64]
        blobs = [_read(z, "tiles/" + key + ".zst", 2 * TILE_BYTES) for key in batch]
        if zstd is None and zstandard is None and len(blobs) > 1:
            # Avoid one Node startup per tile on Python 3.13. Limit each batch
            # to 4 MiB decoded, with a separate 64 KiB limit per zstd frame.
            js = ("const z=require('node:zlib'),b=require('node:fs').readFileSync(0);"
                  "for(let i=0;i<b.length;){const l=b.readUInt32LE(i);i+=4;"
                  "const raw=z.zstdDecompressSync(b.subarray(i,i+l),{maxOutputLength:65536});"
                  "if(raw.length!==65536)process.exit(2);process.stdout.write(raw);i+=l}")
            packed = b"".join(len(b).to_bytes(4, "little") + b for b in blobs)
            raw = subprocess.check_output(["node", "-e", js], input=packed, timeout=30,
                                          stderr=subprocess.DEVNULL)
            if len(raw) != len(batch) * TILE_BYTES:
                raise ValueError("Invalid mask batch output")
            decoded = (_tile_image(raw[i*TILE_BYTES:(i+1)*TILE_BYTES], digest)
                       for i, digest in enumerate(batch))
        else:
            decoded = (tile(blob, key) for blob, key in zip(blobs, batch))
        for digest, image in zip(batch, decoded, strict=True):
            for xy in positions[digest]:
                result.paste(image, xy)
    return result


def encode(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    if buf.tell() > (4 << 20):
        raise ValueError("Mask image exceeds 4 MiB; request a smaller region or preview")
    return {"type": "image", "mimeType": "image/png",
            "data": base64.b64encode(buf.getvalue()).decode("ascii")}


def _flatten(layers, *, stored):
    records = {}
    stack = list(reversed(layers))
    while stack:
        layer = stack.pop()
        key = layer["id"]
        if type(key) is not int or key in records:
            raise ValueError("Invalid or duplicate layer id")
        records[key] = layer
        source = layer["content"] if stored else layer
        stack.extend(reversed(source.get("children", [])))
    return records


def _properties(mask):
    density, feather = mask["density"], mask["feather"]
    if (not math.isfinite(density) or not 0 <= density <= 1
            or not math.isfinite(feather) or feather < 0):
        raise ValueError("Invalid mask properties")
    return {"enabled": mask["enabled"], "linked": mask["linked"],
            "density_0_1": density, "feather_px": feather}


def _records(doc, state):
    if (state["hasSelection"] != (doc["selection"] is not None)
            or state.get("quickMask", False) != (doc.get("quick_mask") is not None)):
        raise ValueError("Selection state and snapshot disagree")
    stored = _flatten(doc["layers"], stored=True)
    live = _flatten(state["layers"], stored=False)
    if stored.keys() != live.keys():
        raise ValueError("Snapshot layer ids do not match live document")
    if doc["selection"] is not None:
        yield {"label": "selection", "kind": "selection"}, doc["selection"]
    if doc.get("quick_mask") is not None:
        yield {"label": "quick-mask", "kind": "quick_mask",
               "entered_unselected": doc.get("quick_mask_unselected", False)}, doc["quick_mask"]["surface"]
    for key, layer in live.items():
        row = stored[key]
        mask, vector = row["mask"], row.get("vector_mask")
        if (layer["hasMask"] != (mask is not None)
                or layer.get("hasVectorMask", False) != (vector is not None)):
            raise ValueError("Mask state and snapshot disagree")
        if mask is not None:
            yield {"label": f"mask-{key}", "kind": "pixel", "layer": key,
                   **_properties(mask)}, mask["surface"]
        filt = row["content"].get("filter_mask")
        if filt is not None:
            yield {"label": f"filter-mask-{key}", "kind": "smart_filter", "layer": key,
                   **_properties(filt)}, filt["surface"]
        if vector is not None:
            if vector["enabled"] != layer["vectorMaskEnabled"]:
                raise ValueError("Vector mask state and snapshot disagree")
            # Keep Bezier controls and fill/invert flags. Never substitute a
            # guessed polygon, a composited alpha plane or a rasterized copy.
            yield {"label": f"vector-mask-{key}", "kind": "vector", "layer": key,
                   "path": vector["path"], **_properties(vector)}, None


def _document(z, state):
    names = z.namelist()
    if len(set(names)) != len(names):
        raise ValueError("Ambiguous project archive")
    manifest = json.loads(_read(z, "manifest.json", 32 << 20))
    doc = manifest["document"]
    size = (doc["size"]["width"], doc["size"]["height"])
    if (manifest["format_version"] != 1 or size != (state["width"], state["height"])
            or any(type(d) is not int or d < 1 for d in size)):
        raise ValueError("Invalid project snapshot or stale document geometry")
    return doc, size


def _bounds(gray):
    bounds = gray.getbbox()
    if bounds:
        x, y, right, bottom = bounds
        return [x, y, right-x, bottom-y]
    return [0, 0, 0, 0]


def mask_native_region(path, state, label, x, y, width, height):
    """Return a 1:1 grayscale MCP PNG. Coordinates are document pixels."""
    if any(type(d) is not int or d < 1 or d > 2048 for d in (width, height)):
        raise ValueError("Mask region must be 1..2048 pixels per side")
    with zipfile.ZipFile(path) as z:
        doc, size = _document(z, state)
        for item, spec in _records(doc, state):
            if label != item["label"]:
                continue
            if spec is None:
                raise ValueError("Vector path has no stored grayscale mask")
            return encode(surface(z, spec, size, region=(x, y, width, height)))
    raise ValueError("Mask label not present in this snapshot")


def planes(path, state, composite, metadata=None, *, allow_proxy=False):
    """Yield (label, gray PNG, overlay PNG); append descriptors if requested.

    metadata includes vector paths even when no raster plane exists. Presence
    of a disabled mask is intentional; it is NOT proof of a visible effect.
    Proxy previews require opt-in and metadata. Bounds remain document pixels.
    """
    with zipfile.ZipFile(path) as z:
        doc, size = _document(z, state)
        w, h = composite.size
        proxy = composite.size != size
        if composite.mode != "RGBA":
            raise ValueError("Expected RGBA composite")
        if proxy and (not allow_proxy or metadata is None or w > size[0] or h > size[1]
                      or max(w, h) > 1536 or abs(w * size[1] - h * size[0]) > max(size)):
            raise ValueError("Invalid mask proxy geometry or missing metadata")
        for item, spec in _records(doc, state):
            item.update(document_size=list(size), render_size=[w, h], proxy=proxy,
                        effective_mask="not_observed")
            if spec is None:
                if metadata is not None:
                    metadata.append({**item, "representation": "native_vector_path"})
                continue
            gray = surface(z, spec, size)
            bounds = _bounds(gray)
            if item["kind"] == "selection" and state["selectionBounds"] != bounds:
                raise ValueError("Selection bounds and stored coverage disagree")
            if proxy:
                gray = gray.resize(composite.size, Image.Resampling.NEAREST)
            if metadata is not None:
                metadata.append({**item, "representation": "raw_u8", "bounds_xywh": bounds,
                                 "resampling": "nearest" if proxy else "none",
                                 "tile_hash_check": "blake3" if blake3 else "not_installed"})
            overlay = Image.new("RGBA", composite.size, "red")
            overlay.putalpha(gray.point(lambda v: (255 - v) // 2))
            yield item["label"], encode(gray), encode(Image.alpha_composite(composite, overlay))
