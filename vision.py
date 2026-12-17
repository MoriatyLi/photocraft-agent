"""Pixel evidence for PhotoCraft observations; never a replacement edit backend.

Inputs are decoded RGBA8 PNGs (engine.pixels). Bind each response to a checked
session/document/revision in the caller's write lock. Numbers describe rendered
samples, not unrendered document channels or scene-linear light.
"""
from contextlib import contextmanager
import base64
import io
import math
import re
import secrets

from PIL import Image, ImageChops

# Keep each PNG/JSON response bounded even if compression is ineffective.
MAX_ROI_PIXELS = 1536 * 1536
MAX_ROI_BYTES = 4 * 1024 * 1024
MAX_EXPORT_PIXELS = 36_000_000
MAX_ANALYZE_REGIONS = 8


def _metadata(image, document_size):
    if not isinstance(image, Image.Image) or image.mode != "RGBA" or min(image.size) <= 0:
        raise ValueError("Expected a decoded RGBA8 engine frame")
    if document_size is None:
        document_size = image.size
    if (not isinstance(document_size, (tuple, list)) or len(document_size) != 2
            or any(type(v) is not int or v <= 0 for v in document_size)):
        raise ValueError("Expected positive integer document dimensions")
    w, h = document_size
    if image.width > w or image.height > h:
        raise ValueError("Rendered frame exceeds document dimensions")
    return {"width": image.width, "height": image.height, "document_size": [w, h],
            "proxy": (w, h) != image.size, "mode": "RGBA", "sample_bits": 8,
            "color_space": "rendered RGB code values; no profile conversion",
            "scale_xy": [image.width / w, image.height / h]}


def _box(size, x, y, width, height):
    if (any(type(n) is not int for n in (x, y, width, height))
            or not (0 <= x < x + width <= size[0] and 0 <= y < y + height <= size[1])):
        raise ValueError("Region must be an in-bounds, nonempty integer xywh rectangle")
    if width * height > MAX_ROI_PIXELS:
        raise ValueError("Region too large; request smaller tiles")
    return x, y, x + width, y + height


def _region(tile, size, x, y):
    tile = tile.convert("RGBA")
    # Do not propagate EXIF, local filenames, or text chunks to a client.
    tile.info.clear()
    buffer = io.BytesIO()
    tile.save(buffer, format="PNG")
    if buffer.tell() > MAX_ROI_BYTES:
        raise ValueError("PNG exceeds response budget; request smaller tiles")
    meta = _metadata(tile, None)
    meta.update(document_size=list(size), xywh=[x, y, tile.width, tile.height],
                source="full-resolution rendered PNG", origin="top-left")
    block = {"type": "image", "mimeType": "image/png",
             "data": base64.b64encode(buffer.getvalue()).decode("ascii")}
    return meta, block


def inspect_region(image, x, y, width, height, *, document_size=None):
    """Return a 1:1 crop. Pass document_size for every potentially scaled frame."""
    if _metadata(image, document_size)["proxy"]:
        raise ValueError("Cannot inspect original pixels from a proxy; use a full-size export")
    rect = _box(image.size, x, y, width, height)
    return _region(image.crop(rect), image.size, x, y)


@contextmanager
def _full_size_frame(engine, state):
    """Losslessly export a single locked RGB8 document once and verify state before/after."""
    size = state["width"], state["height"]
    if state["mode"] != "Rgb" or state["depth"] != 8:
        raise ValueError("Full-resolution export is verified only for RGB 8-bit documents")
    if size[0] * size[1] > MAX_EXPORT_PIXELS:
        raise ValueError("Document exceeds full-size PNG decode budget")
    keys = ("revision", "width", "height", "mode", "depth", "activeLayer", "layers", "path")

    def check():
        session = engine.call("session.list")
        if len(session["documents"]) != 1 or session["active"] != 0:
            raise ValueError("Expected one active document")
        current = engine.call("doc.inspect")
        if any(current.get(k) != state.get(k) for k in keys):
            raise ValueError("Document changed during observation")

    check()
    path = engine.dst / ("roi-" + secrets.token_hex(16) + ".png")
    if path.exists() or path.is_symlink():
        raise ValueError("Temporary export path not available")
    try:
        result = engine.call("doc.save", path=path.name)
        warnings = result.get("warnings", [])
        # A pixel crop is intentionally flattened; other warnings may affect fidelity.
        if any(not isinstance(w, str) or not re.fullmatch(
                r"\d+ layer\(s\) flattened; layers, masks and blend modes are not kept", w)
               for w in warnings):
            raise ValueError("Full-size export produced unexpected warnings; fidelity unverified")
        with Image.open(path, formats=["PNG"]) as image:
            if image.size != size or image.mode not in ("RGB", "RGBA") or image.n_frames != 1:
                raise ValueError("Unexpected full-size export format or dimensions")
            yield image, warnings
        check()
    finally:
        path.unlink(missing_ok=True)


def inspect_engine_region(engine, state, x, y, width, height):
    """Lossless temporary export for a single locked document beyond render limits."""
    size = state["width"], state["height"]
    rect = _box(size, x, y, width, height)
    with _full_size_frame(engine, state) as (image, warnings):
        info, block = _region(image.crop(rect), size, x, y)
    info.update(revision=state["revision"], source="PhotoCraft doc.save PNG (1:1 crop)",
                export_warnings=warnings)
    return info, block


def _validate_regions(size, regions):
    if not isinstance(regions, list) or not (1 <= len(regions) <= MAX_ANALYZE_REGIONS):
        raise ValueError(f"Expected 1..{MAX_ANALYZE_REGIONS} region entries")
    parsed = []
    for entry in regions:
        if not isinstance(entry, dict):
            raise ValueError("Each region must be an object with x, y, width, height")
        keys = set(entry)
        if not ({"x", "y", "width", "height"} <= keys <= {"x", "y", "width", "height", "label"}):
            raise ValueError("Region keys must be x, y, width, height and optional label")
        label = entry.get("label")
        if label is not None:
            if not isinstance(label, str) or not (1 <= len(label.strip()) <= 64) or not label.isprintable():
                raise ValueError("Region label must be 1..64 printable characters")
        rect = _box(size, entry["x"], entry["y"], entry["width"], entry["height"])
        parsed.append((label, rect, [entry["x"], entry["y"], entry["width"], entry["height"]]))
    return parsed


def _hist_percentile(hist, total, frac):
    target = max(1, math.ceil(total * frac))
    acc = 0
    for value, count in enumerate(hist):
        acc += count
        if acc >= target:
            return value
    return 255


def _hist_summary(hist, total):
    if not total:
        return {
            "mean": None,
            "std": None,
            "p05": None,
            "p50": None,
            "p95": None,
            "shadow_0": 0,
            "near_shadow_le5": 0,
            "highlight_255": 0,
            "near_highlight_ge250": 0,
            "shadow_0_ratio": None,
            "near_shadow_le5_ratio": None,
            "highlight_255_ratio": None,
            "near_highlight_ge250_ratio": None,
        }
    mean = sum(i * c for i, c in enumerate(hist)) / total
    var = sum(((i - mean) ** 2) * c for i, c in enumerate(hist)) / total
    p05 = _hist_percentile(hist, total, 0.05)
    p50 = _hist_percentile(hist, total, 0.50)
    p95 = _hist_percentile(hist, total, 0.95)
    s0 = hist[0]
    s5 = sum(hist[:6])
    h255 = hist[255]
    h250 = sum(hist[250:])
    return {
        "mean": round(mean, 4),
        "std": round(math.sqrt(var), 4),
        "p05": p05,
        "p50": p50,
        "p95": p95,
        "shadow_0": s0,
        "near_shadow_le5": s5,
        "highlight_255": h255,
        "near_highlight_ge250": h250,
        "shadow_0_ratio": round(s0 / total, 6),
        "near_shadow_le5_ratio": round(s5 / total, 6),
        "highlight_255_ratio": round(h255 / total, 6),
        "near_highlight_ge250_ratio": round(h250 / total, 6),
    }


def _analyze_crop(crop, xywh, label=None):
    tile = crop if crop.mode == "RGBA" else crop.convert("RGBA")
    alpha = tile.getchannel("A")
    visible = alpha.point([0] + [255] * 255)
    ah = alpha.histogram()
    count = tile.width * tile.height
    visible_count = count - ah[0]
    rgb = {}
    for channel in "RGB":
        hist = tile.getchannel(channel).histogram(mask=visible)
        rgb[channel] = _hist_summary(hist, visible_count)
    luma_hist = tile.convert("RGB").convert("L").histogram(mask=visible)
    luma = _hist_summary(luma_hist, visible_count)
    luma["p95_p05_span"] = (luma["p95"] - luma["p05"]) if visible_count else None
    entry = {
        "xywh": xywh,
        "sampled_pixels": count,
        "visible_pixels": visible_count,
        "transparent_pixels": ah[0],
        "opaque_pixels": ah[255],
        "rgb": rgb,
        "luma": luma,
    }
    if label is not None:
        entry["label"] = label
    return entry


def analyze_region(image, regions, *, document_size=None):
    """Compute per-ROI RGB and luma statistics on a full-resolution RGBA8 frame."""
    meta = _metadata(image, document_size)
    if meta["proxy"]:
        raise ValueError("Cannot analyze original region pixels from a proxy; use a full-size export")
    parsed = _validate_regions(image.size, regions)
    stats = [_analyze_crop(image.crop(rect), xywh, label) for label, rect, xywh in parsed]
    meta.update(
        source="full-resolution rendered PNG",
        origin="top-left",
        sampling="RGB and luma: alpha > 0, unweighted",
        luma_definition="ITU-R BT.601 encoded luma (PIL RGB->L) on rendered RGB8 code values",
        regions=stats,
    )
    return meta


def analyze_engine_regions(engine, state, regions):
    """Share one lossless full-size export across 1..8 ROIs when the preview is a proxy."""
    size = state["width"], state["height"]
    parsed = _validate_regions(size, regions)
    with _full_size_frame(engine, state) as (image, warnings):
        stats = [_analyze_crop(image.crop(rect), xywh, label) for label, rect, xywh in parsed]
    return {
        "width": size[0],
        "height": size[1],
        "document_size": list(size),
        "proxy": False,
        "mode": "RGBA",
        "sample_bits": 8,
        "color_space": "rendered RGB code values; no profile conversion",
        "scale_xy": [1.0, 1.0],
        "origin": "top-left",
        "revision": state["revision"],
        "source": "PhotoCraft doc.save PNG (1:1 shared multi-ROI export)",
        "sampling": "RGB and luma: alpha > 0, unweighted",
        "luma_definition": "ITU-R BT.601 encoded luma (PIL RGB->L) on rendered RGB8 code values",
        "export_warnings": warnings,
        "regions": stats,
    }


def analyze_image(image, *, document_size=None):
    """Histogram and exact code-value endpoint counts, excluding hidden RGB."""
    result = _metadata(image, document_size)
    alpha = image.getchannel("A")
    visible = alpha.point([0] + [255] * 255)
    ah = alpha.histogram()
    count = image.width * image.height
    visible_count = count - ah[0]
    hist = {"A": ah}
    means = {"A": sum(i * v for i, v in enumerate(ah)) / count}
    for channel in "RGB":
        data = image.getchannel(channel).histogram(mask=visible)
        hist[channel] = data
        means[channel] = (sum(i * v for i, v in enumerate(data)) / visible_count
                          if visible_count else None)
    result.update(sampled_pixels=count, visible_pixels=visible_count,
                  transparent_pixels=ah[0], opaque_pixels=ah[255],
                  sampling="RGB: alpha > 0, unweighted; A: all pixels",
                  histogram=hist, mean=means, clipping={
                      "definition": "Exact 0/255 endpoints by visible RGB channel, not proof of lost detail",
                      "shadow_0": {k: hist[k][0] for k in "RGB"},
                      "highlight_255": {k: hist[k][255] for k in "RGB"}})
    return result


def compare_versions(before, after, *, document_size=None, protected=None):
    """Compare matching decoded RGBA grids, including changes to alpha/hidden RGB.

    Optional L protection plane: nonzero = protected. A mask in which white
    means editable must be inverted by the caller before using it here.
    """
    result = _metadata(before, document_size)
    _metadata(after, document_size)
    if before.size != after.size:
        raise ValueError("Comparison requires equal frame dimensions")
    if protected is not None and (not isinstance(protected, Image.Image)
                                  or protected.mode != "L" or protected.size != before.size):
        raise ValueError("Protection plane must be L and match the frame")
    delta = ImageChops.difference(before, after)
    maximum = delta.getchannel("A")
    for channel in "RGB":
        maximum = ImageChops.lighter(maximum, delta.getchannel(channel))
    hist = maximum.histogram()
    count = before.width * before.height
    box = maximum.getbbox()
    bbox = None
    if box:
        x, y, right, bottom = box
        bbox = [x, y, right - x, bottom - y]
    result.update(changed_xywh=bbox, changed_pixels=count - hist[0],
                  coordinates="rendered frame, top-left", compared_channels="RGBA including hidden RGB",
                  max_abs_delta=max(i for i, n in enumerate(hist) if n),
                  mean_max_abs_delta=sum(i * n for i, n in enumerate(hist)) / count)
    if protected is not None:
        protected_count = count - protected.histogram()[0]
        result.update(protected_pixels=protected_count,
                      protected_changed_pixels=protected_count - maximum.histogram(mask=protected)[0])
    return result


def compare_regions(before, after, *, document_size=None, region=None, protected_regions=None):
    """Compare matched full-resolution RGBA frames on optional 1:1 crop and protected ROIs."""
    if before.mode != "RGBA":
        before = before.convert("RGBA")
    if after.mode != "RGBA":
        after = after.convert("RGBA")
    meta = _metadata(before, document_size)
    _metadata(after, document_size)
    if before.size != after.size:
        raise ValueError("Comparison requires equal frame dimensions")
    if meta["proxy"]:
        raise ValueError("Cannot compare 1:1 regions from a proxy; use a full-size export")
    size = before.size
    out = {}
    frames = []
    if region is not None:
        if not isinstance(region, dict) or set(region) != {"x", "y", "width", "height"}:
            raise ValueError("region must be an object with exact keys x, y, width, height")
        rect = _box(size, region["x"], region["y"], region["width"], region["height"])
        crop_before = before.crop(rect)
        crop_after = after.crop(rect)
        b_meta, b_block = _region(crop_before, size, region["x"], region["y"])
        _, a_block = _region(crop_after, size, region["x"], region["y"])
        diff = compare_versions(crop_before, crop_after, document_size=crop_before.size)
        out["region"] = {
            "xywh": b_meta["xywh"],
            "document_size": list(size),
            "proxy": False,
            "changed_pixels": diff["changed_pixels"],
            "changed_xywh_local": diff["changed_xywh"],
            "max_abs_delta": diff["max_abs_delta"],
            "mean_max_abs_delta": round(diff["mean_max_abs_delta"], 4),
            "unchanged": diff["changed_pixels"] == 0,
        }
        frames = [b_block, a_block]
    if protected_regions is not None:
        parsed = _validate_regions(size, protected_regions)
        reports = []
        for label, rect, xywh in parsed:
            crop_before = before.crop(rect)
            crop_after = after.crop(rect)
            diff = compare_versions(crop_before, crop_after, document_size=crop_before.size)
            total = xywh[2] * xywh[3]
            changed = diff["changed_pixels"]
            item = {
                "xywh": xywh,
                "total_pixels": total,
                "changed_pixels": changed,
                "changed_ratio": round(changed / total, 6),
                "max_abs_delta": diff["max_abs_delta"],
                "mean_max_abs_delta": round(diff["mean_max_abs_delta"], 4),
                "unchanged": changed == 0,
            }
            if label is not None:
                item["label"] = label
            reports.append(item)
        out["protected_regions"] = reports
    return out, frames
