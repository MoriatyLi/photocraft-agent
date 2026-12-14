"""Build an offline capability index from audit.py's synthetic seven-state catalog.

This is discovery evidence, not a validator. The engine describes parameters in
human-readable notation. Preserve it verbatim; parse only unambiguous subsets.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

from engine import PIN

STATES = ("empty", "pixel", "selection", "adjustment_mask", "pixel_mask", "smart", "smart_filter")
NUMBER = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
RANGE = re.compile(rf"({NUMBER})\.\.({NUMBER})(?:\s*(px|deg|%|ms))?")
KEY = re.compile(r'"([a-zA-Z_][a-zA-Z0-9_-]*)"\s*:')
ID = re.compile(r'"([a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z0-9_]+)+)"')
MENU = "crates/ui-egui/src/menu_catalog.rs"
SHELL = "crates/engine/src/shell_commands.rs"
# Fallback for ids generated at runtime or macro expansion, not a proof of execution.
GENERATORS = {
    "filter.gallery.": "gallery_cmds.rs:156",
    "layer.newAdjustmentLayer.": "commands.rs:1326",
    "image.adjustments.": "commands.rs:1327",
    "layer.layerStyle.": "layer_style.rs:967",
    "layer.smartObjects.stackMode.": "layer_menu_cmds.rs:351",
    "type.characterStyle.": "type_styles_cmds.rs:693",
    "type.paragraphStyle.": "type_styles_cmds.rs:693",
}


def fields(spec):
    """First top-level object only; do not mistake return values and nested keys for inputs."""
    if not spec.startswith("{"):
        return [], spec
    stack, start, out, quoted = ["}"], 1, [], False
    for i, ch in enumerate(spec[1:], 1):
        if ch == '"' and spec[i-1] != "\\":
            quoted = not quoted
        if quoted:
            continue
        if ch in "{[(":
            stack.append({"{": "}", "[": "]", "(": ")"}[ch])
        elif ch == stack[-1]:
            stack.pop()
            if not stack:
                if spec[start:i].strip():
                    out.append(spec[start:i].strip())
                return out, spec[i+1:].strip()
        elif ch == "," and len(stack) == 1:
            out.append(spec[start:i].strip())
            start = i + 1
    return [], spec


def parameter_hints(spec):
    tags, tail = fields(spec)
    hints, unresolved = [], []
    for tag in tags:
        key = KEY.match(tag)
        if key is None:
            unresolved.append(tag)
            continue
        raw = tag[key.end():].strip()
        hint = {"name": key[1], "notation": raw}
        # Reject complex expressions before interpreting '?', '=' or '|'.
        scalar = re.fullmatch(r'([^=?\[\]{}()]+)(\??)(?:=([^=?\[\]{}()]+))?', raw)
        if scalar:
            value, optional, default = scalar.groups()
            value = value.strip()
            numeric = RANGE.fullmatch(value)
            if numeric:
                hint.update(type="number", minimum=float(numeric[1]), maximum=float(numeric[2]))
                if numeric[3]:
                    hint["unit"] = numeric[3]
            elif value in ("i32", "u32", "u64", "i64", "f32", "f64", "number", "bool", "str", "id"):
                hint["type"] = value
            elif value in ("px", "deg", "ms", "%"):
                hint.update(type="number", unit=value)
            elif re.fullmatch(r'"[a-zA-Z0-9_-]+(?:\|[a-zA-Z0-9_-]+)+"', value):
                hint.update(type="enum", choices=value.strip('"').split("|"))
            if optional:
                hint["optional_hint"] = True
            if default is not None:
                hint["default_notation"] = default
        hints.append(hint)
    return {"fields": hints, "unparsed": unresolved, "tail": tail}


def rust_sources(upstream, command_ids):
    """Index pinned, tracked Rust text only. Literal references are not route proofs."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(upstream), *args], encoding="utf8")
    if git("rev-parse", "HEAD").strip() != PIN:
        raise ValueError("Upstream source must be pinned at " + PIN)
    roots = ["crates/engine/src", "crates/ui-egui/src"]
    if git("diff", "--name-only", "HEAD", "--", *roots).strip():
        raise ValueError("Use a clean upstream source checkout")
    names = git("ls-files", "--", *roots).splitlines()
    refs = defaultdict(lambda: {"engine": [], "ui": []})
    menu, shell, tools = [], [], []
    for name in sorted(n for n in names if n.endswith(".rs")):
        if name.endswith("tests.rs") or "/tests/" in name:
            continue
        source = (upstream / name).read_text(encoding="utf8")
        section = None
        for number, line in enumerate(source.splitlines(), 1):
            if re.match(r"^mod tests?\s*\{", line):
                break
            if not line.strip() or line.lstrip().startswith("//"):
                continue
            location = f"{name}:{number}"
            if name == MENU and line.strip().startswith("(&["):
                parts = re.findall(r'"((?:[^"\\]|\\.)*)"', line)
                if not parts or parts[-1] == "---":
                    continue
                shortcut = "Some(" in line
                menu.append({"id": parts[-1], "label": parts[-3 if shortcut else -2],
                             "menu": parts[:-3 if shortcut else -2],
                             "shortcut": parts[-2] if shortcut else None, "source": location})
            if name == SHELL:
                if line.startswith("pub const SHELL_COMMANDS:"):
                    section = shell
                elif line.startswith("pub const TOOLS:"):
                    section = tools
                elif line.startswith("];"):
                    section = None
                elif section is not None and line.strip().startswith('("'):
                    words = re.findall(r'"((?:[^"\\]|\\.)*)"', line)
                    section.append({"id": words[0], "label": words[1], "source": location,
                                    "shortcut": words[-1] if "Some(" in line else None})
            for key in set(ID.findall(line)).intersection(command_ids):
                side = "engine" if name.startswith("crates/engine/") else "ui"
                refs[key][side].append(location)
    if not all((menu, shell, tools)):
        raise ValueError("Incomplete pinned source catalog")
    for key in sorted(command_ids):
        entry = refs[key]
        if not entry["engine"]:
            for prefix, source in GENERATORS.items():
                if key.startswith(prefix):
                    entry["generator"] = "crates/engine/src/" + source
                    break
    shell_ids = {s["id"] for s in shell}
    for item in menu:
        item["match"] = ("engine" if item["id"] in command_ids else
                         "shell" if item["id"] in shell_ids else "review")
    return refs, {"menu": menu, "shell": shell, "toolbar": tools}


def build(audit, upstream=None):
    if audit["upstream"] != PIN or not audit["version"].startswith(f"photocraft-cli 0.10.0 ({PIN[:9]},"):
        raise ValueError("Wrong engine snapshot")
    commands = audit["commands"]
    if len(commands) != 918:
        raise ValueError("Incomplete or changed 0.10.0 inventory")
    refs, ui = (rust_sources(upstream, set(commands)) if upstream else ({}, None))
    rows = {}
    counts = dict.fromkeys(STATES, 0)
    never = 0
    for key, record in sorted(commands.items()):
        snapshots = record["states"]
        if set(snapshots) != set(STATES):
            raise ValueError("Unexpected snapshot states: " + key)
        first = snapshots["pixel"]
        item = {k: first[k] for k in ("label", "menu", "shortcut", "params")}
        states = {}
        for state in STATES:
            row = snapshots[state]
            if row["id"] != key or type(row["enabled"]) is not bool:
                raise ValueError("Malformed state: " + key)
            if any(row[k] != v for k, v in item.items()):
                raise ValueError("Static fields changed between states: " + key)
            states[state] = {k: row[k] for k in ("enabled", "disabledReason", "needsDocument")}
            counts[state] += int(row["enabled"])
        never += int(not any(s["enabled"] for s in states.values()))
        rows[key] = {**item, "keywords": first.get("keywords"), "states": states,
                     "sources": refs.get(key), "hints": parameter_hints(item["params"]),
                     "execution": "unverified"}
    hints = [field for item in rows.values() for field in item["hints"]["fields"]]
    summary = {"command_ids": len(rows), "enabled": counts, "never_enabled_in_sample": never,
               "top_level_field_hints": len(hints), "typed_hints": sum("type" in f for f in hints)}
    if ui is not None:
        summary.update(menu_rows=len(ui["menu"]), menu_unique=len({m["id"] for m in ui["menu"]}),
                       menu_matches={k: sum(m["match"] == k for m in ui["menu"])
                                     for k in ("engine", "shell", "review")},
                       shell_ids=len(ui["shell"]), toolbar_ids=len(ui["toolbar"]),
                       missing_engine_locations=sum(not (r["engine"] or r.get("generator"))
                                                    for r in refs.values()))
    return {"schema": 1, "upstream": PIN, "version": audit["version"], "summary": summary,
            "warning": "Index only. Fields, units, defaults, aliases, UI parity and side effects "
                       "are incomplete. State flags describe default targets. No coverage percentage.",
            "commands": rows, "ui_catalog": ui}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, default=Path("local/catalog.json"))
    parser.add_argument("--upstream", type=Path, help="Clean pinned Rust checkout for cross-reference")
    parser.add_argument("--out", type=Path, default=Path("local/capabilities.json"))
    args = parser.parse_args()
    if args.audit.resolve() == args.out.resolve():
        parser.error("Input and output must differ")
    result = build(json.loads(args.audit.read_text(encoding="utf8")), args.upstream)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True), encoding="utf8")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
