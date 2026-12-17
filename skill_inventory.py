"""Generate and verify the PhotoCraft Skill capability index against live code."""
from pathlib import Path
import json
import re

import camera_raw
import editor
from engine import PIN
import geometry_tools
import workspace

SKILL_ROOT = Path(__file__).parent / ".agents" / "skills" / "photocraft-photo-editing"
INDEX_PATH = SKILL_ROOT / "generated" / "capability-index.json"
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
CARD_FENCE_RE = re.compile(r"(?:^|\n)---\r?\n(.*?)\r?\n---(?:\r?\n|$)", re.DOTALL)


def _camera_raw_spec(name):
    if name in camera_raw.SCALARS:
        lo, hi = camera_raw.SCALARS[name]
        return {"kind": "scalar", "min": lo, "max": hi}
    if name in camera_raw.CURVES:
        return {"kind": "curve", "points": "[] or 2..19 [x,y] pairs in 0..255"}
    if name in camera_raw.MIXER:
        return {"kind": "hsl_mixer", "bands": 8, "min": -100, "max": 100}
    if name in camera_raw.WHEELS:
        return {"kind": "color_wheel", "keys": {"hue": [0, 360], "sat": [0, 100], "lum": [-100, 100]}}
    if name == "curveSplits":
        return {"kind": "curve_splits", "count": 3, "min": 5, "max": 95}
    if name == "vignetteStyle":
        return {"kind": "enum", "values": ["highlightPriority", "colorPriority", "paintOverlay"]}
    if name == "seed":
        return {"kind": "uint32", "min": 0, "max": 0xFFFFFFFF}
    raise ValueError(f"Unknown Camera Raw field: {name}")


def build_index():
    """Build the canonical capability index directly from repo source modules."""
    single_tools = {t["name"]: t["description"] for t in editor.definitions()}
    multi_tools = {t["name"]: t["description"] for t in workspace.definitions()}
    actions = {k: editor.ACTIONS[k] for k in sorted(editor.ACTIONS)}
    cr_fields = {k: _camera_raw_spec(k) for k in sorted(camera_raw.FIELDS)}
    return {
        "schema_version": 1,
        "upstream_pin": PIN,
        "pipeline_constraints": {
            "color_space": "RGB",
            "bit_depth": 8,
            "raw_import": "rawpy -> sRGB 8-bit PNG (no 16-bit/Lab/CMYK editing or ICC soft proofing)",
            "blend_modes": list(geometry_tools.MODES),
            "filters": ["filter.cameraRaw", "filter.blur.gaussianBlur"],
            "unsupported_notable": [
                "blend:LinearLight",
                "colorspace:Lab",
                "colorspace:CMYK",
                "bitdepth:16bit",
                "filter:highPass",
                "filter:applyImage",
                "filter:frequencySeparation",
                "filter:liquify",
            ],
        },
        "counts": {
            "actions": len(actions),
            "single_doc_mcp_tools": len(single_tools),
            "multi_doc_mcp_tools": len(multi_tools),
            "camera_raw_fields": len(cr_fields),
        },
        "actions": actions,
        "mcp_tools": {
            "single_document": single_tools,
            "multi_document": multi_tools,
        },
        "camera_raw_fields": cr_fields,
    }


def valid_capability_ids(index=None):
    """Return the exact set of valid capability_refs identifiers."""
    data = build_index() if index is None else index
    ids = set(data["actions"])
    ids.update(data["mcp_tools"]["single_document"])
    ids.update(data["mcp_tools"]["multi_document"])
    for field in data["camera_raw_fields"]:
        ids.add(f"cameraRaw.{field}")
    return ids


def iter_yaml_blocks(markdown_text):
    """Yield YAML frontmatter/card-header blocks delimited by `---` lines.

    Handles standalone horizontal rules (`---`) between cards cleanly by only
    opening a block when the next line looks like a YAML `key:` mapping entry.
    """
    lines = markdown_text.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        if lines[i].strip() == "---":
            j = i + 1
            if j < n and re.match(r"^[a-zA-Z_][a-zA-Z0-9_-]*\s*:", lines[j]):
                end = j
                while end < n and lines[end].strip() != "---":
                    end += 1
                if end < n:
                    yield "\n".join(lines[j:end])
                    i = end + 1
                    continue
        i += 1


def extract_capability_refs(markdown_text):
    """Parse `capability_refs:` YAML list blocks from frontmatter or card headers."""
    refs = []
    for block in iter_yaml_blocks(markdown_text):
        in_refs = False
        for raw_line in block.splitlines():
            line = raw_line.rstrip()
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.startswith("capability_refs:"):
                rest = stripped[len("capability_refs:"):].strip()
                if rest.startswith("[") and rest.endswith("]"):
                    inner = rest[1:-1].strip()
                    if inner:
                        for item in inner.split(","):
                            val = item.strip().strip("'\"")
                            if val:
                                refs.append(val)
                    in_refs = False
                else:
                    in_refs = True
                continue
            if in_refs:
                if stripped.startswith("- "):
                    val = stripped[2:].strip().strip("'\"")
                    if val:
                        refs.append(val)
                elif not line.startswith((" ", "\t")):
                    in_refs = False
    return refs


def validate_skill_directory(skill_root=SKILL_ROOT, index=None):
    """Check every markdown file under skill_root for stale/invalid capability_refs."""
    valid = valid_capability_ids(index)
    stale = {}
    referenced = set()
    for path in sorted(Path(skill_root).rglob("*.md")):
        refs = extract_capability_refs(path.read_text(encoding="utf8"))
        referenced.update(refs)
        bad = sorted({r for r in refs if r not in valid})
        if bad:
            stale[str(path.relative_to(skill_root)).replace("\\", "/")] = bad
    return {"referenced": sorted(referenced), "stale": stale}


def write_index(path=INDEX_PATH):
    data = build_index()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return data


if __name__ == "__main__":
    data = write_index()
    print(json.dumps(data["counts"], ensure_ascii=False))
