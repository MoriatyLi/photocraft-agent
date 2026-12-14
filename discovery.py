"""Read-only PhotoCraft command discovery. Runtime metadata never grants edit access."""
import json
import re
from collections.abc import Mapping

from stdio import Rejected

NAMES = ("search_commands", "describe_command")
_SEARCH = {
    "query": {"type": "string", "maxLength": 160, "description": "Words, command id or parameter."},
    "enabled": {"type": "boolean", "description": "Filter by current engine state only."},
    "wrapped": {"type": "boolean", "description": "Filter by this adapter's edit allowlist."},
    "offset": {"type": "integer", "minimum": 0, "maximum": 1000000},
    "limit": {"type": "integer", "minimum": 1, "maximum": 40, "default": 12},
}
_ALIASES = {
    "蒙版": "mask", "选区": "select", "图层": "layer", "滤镜": "filter", "曲线": "curves",
    "高斯": "gaussian", "模糊": "blur", "画笔": "brush", "笔触": "stroke", "智能对象": "smartobject",
    "智能滤镜": "smartfilter", "曝光": "exposure", "锐化": "sharpen", "降噪": "noise",
    "羽化": "feather", "色阶": "levels", "撤销": "undo", "导出": "export",
}
_NOTE = ("Engine metadata describes the current state, not execution evidence. "
         "Only wrapped commands may be sent to edit_and_observe, subject to its stricter checks.")


def definitions():
    def spec(name, description, fields, required):
        return {"name": name, "description": description,
                "inputSchema": {"type": "object", "properties": dict(fields), "required": list(required),
                                "additionalProperties": False},
                "annotations": {"readOnlyHint": True, "openWorldHint": False}}
    return [
        spec(NAMES[0], "Search live PhotoCraft commands; conjunction of case-insensitive terms. "
             "Results are sorted by id. " + _NOTE, _SEARCH, []),
        spec(NAMES[1], "Read a single engine command's raw parameter notation, current availability "
             "and supported adapter subset. " + _NOTE,
             {"command": {"type": "string", "minLength": 1, "maxLength": 256}}, ["command"]),
    ]


def _check(condition, message="Invalid discovery arguments"):
    if not condition:
        raise Rejected(message)


def _terms(query):
    query = query.strip().casefold()
    for name in sorted(_ALIASES, key=len, reverse=True):
        query = query.replace(name, " " + _ALIASES[name] + " ")
    return query.split()


def _matches(row, terms):
    fields = (row["id"], row.get("label"), row.get("keywords"), row.get("shortcut"),
              " ".join(row.get("menu") or []), row.get("params"))
    text = " ".join(t for t in fields if t).casefold()
    return all(t in text for t in terms)


def _summary(row, allowed):
    return {"command": row["id"], "label": row.get("label"), "menu": row.get("menu", []),
            "enabled": row["enabled"], "disabled_reason": row.get("disabledReason"),
            "wrapped": row["id"] in allowed,
            "adapter_status": "limited" if row["id"] in allowed else "unsupported"}


def call(engine, name, args, allowed):
    """Read engine.commands once per request, never cache state flags or call an edit."""
    _check(isinstance(args, dict) and name in NAMES)
    if name == NAMES[0]:
        query, offset, limit = args.get("query", ""), args.get("offset", 0), args.get("limit", 12)
        _check(args.keys() <= _SEARCH.keys() and isinstance(query, str) and len(query) <= 160
               and type(offset) is int and 0 <= offset <= 1000000
               and type(limit) is int and 1 <= limit <= 40
               and all(type(args[k]) is bool for k in ("enabled", "wrapped") if k in args))
        terms = _terms(query)
    else:
        _check(args.keys() == {"command"} and isinstance(args["command"], str)
               and 1 <= len(args["command"]) <= 256)
    records = engine.call("engine.commands")
    _check(isinstance(records, list) and all(isinstance(r, dict)
           and isinstance(r.get("id"), str) and type(r.get("enabled")) is bool for r in records),
           "Invalid engine registry")
    _check(len({r["id"] for r in records}) == len(records), "Duplicate engine command id")
    if name == NAMES[0]:
        rows = [_summary(r, allowed) for r in records
                if ("enabled" not in args or r["enabled"] == args["enabled"])
                and ("wrapped" not in args or (r["id"] in allowed) == args["wrapped"])
                and _matches(r, terms)]
        rows.sort(key=lambda r: r["command"])
        body = {"total": len(rows), "offset": offset,
                "next_offset": offset+limit if offset+limit < len(rows) else None,
                "results": rows[offset:offset+limit]}
    else:
        row = next((r for r in records if r["id"] == args["command"]), None)
        _check(row is not None, "Unknown PhotoCraft command")
        body = _summary(row, allowed)
        body.update(shortcut=row.get("shortcut"), keywords=row.get("keywords"),
                    needs_document_now=row.get("needsDocument"),
                    engine_parameter_notation=row.get("params"),
                    wrapper_parameters=allowed.get(row["id"]) if isinstance(allowed, Mapping) else None)
    body.update(engine_version=engine.version, note=_NOTE)
    return {"content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}]}
