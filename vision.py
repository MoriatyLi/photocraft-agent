"""Pixel evidence for PhotoCraft observations; never a replacement edit backend.

Inputs are decoded RGBA8 PNGs (engine.pixels). Bind each response to a checked
session/document/revision in the caller's write lock. Numbers describe rendered
samples, not unrendered document channels or scene-linear light.
"""
import base64
import io
import re
import secrets

from PIL import Image, ImageChops

# Keep each PNG/JSON response bounded even if compression is ineffective.
MAX_ROI_PIXELS = 1536 * 1536
MAX_ROI_BYTES = 4 * 1024 * 1024
MAX_EXPORT_PIXELS = 36_000_000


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


def inspect_engine_region(engine, state, x, y, width, height):
    """Lossless temporary export for a single locked document beyond render limits."""
    size = state["width"], state["height"]
    rect = _box(size, x, y, width, height)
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
            info, block = _region(image.crop(rect), size, x, y)
        check()
        info.update(revision=state["revision"], source="PhotoCraft doc.save PNG (1:1 crop)",
                    export_warnings=warnings)
        return info, block
    finally:
        path.unlink(missing_ok=True)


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
