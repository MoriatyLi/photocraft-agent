"""MCP tools-only stdio server, with one ordered execution lane per document."""
import json
import math
import queue
import sys
import threading

PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
MAX_REQUEST = 4 * 1024 * 1024
MAX_PENDING = 16


class Rejected(ValueError):
    """Safe, user-facing validation failure."""


def _number(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("Invalid number")
    return parsed


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key")
    return obj


def _lines(stream):
    while line := stream.readline(MAX_REQUEST + 1):
        if len(line) > MAX_REQUEST:
            # Drain the entire bad frame before accepting the next request.
            while line and not line.endswith(b"\n"):
                line = stream.readline(MAX_REQUEST + 1)
            yield None
        else:
            yield line


def _failure(message):
    return {"isError": True, "content": [{"type": "text", "text": message}]}


def _id(value):
    return type(value) in (str, int)


def serve(handler, definitions, name):
    """Serialize whole tool calls, including validation, rendering and persistence.

    Ping and cancellation are serviced while a command runs. Queued work is
    cancellable. Once dispatched, a synchronous edit must finish and be observed;
    a late cancellation cannot imply rollback or trigger a retry.
    """
    jobs = queue.Queue(MAX_PENDING)
    pending = {}
    guard, output = threading.Lock(), threading.Lock()
    disconnected = threading.Event()

    def reply(key, result=None, *, code=None, message=None):
        obj = {"jsonrpc": "2.0", "id": key}
        if code is None:
            obj["result"] = result
        else:
            obj["error"] = {"code": code, "message": message}
        try:
            data = json.dumps(obj, allow_nan=False, separators=(",", ":")).encode() + b"\n"
        except (TypeError, ValueError, RecursionError):
            data = (json.dumps({"jsonrpc": "2.0", "id": key, "error": {
                "code": -32603, "message": "Invalid result. Inspect state before retrying."}})
                    + "\n").encode()
        with output:
            if not disconnected.is_set():
                try:
                    sys.stdout.buffer.write(data)
                    sys.stdout.buffer.flush()
                except OSError:
                    disconnected.set()

    def work():
        while (job := jobs.get()) is not None:
            key, tool, args, ticket = job
            with guard:
                if pending.get(key) is not ticket or disconnected.is_set():
                    continue
                pending[key] = None  # Running; never abort midway through a write.
            try:
                result = handler(tool, args)
            except Rejected as exc:
                result = _failure(str(exc))
            except Exception:
                result = _failure("Operation failed. Inspect state or restart.")
            with guard:
                del pending[key]
            reply(key, result)

    def submit(key, params):
        tool, args = params.get("name"), params.get("arguments", {})
        if not isinstance(tool, str) or not isinstance(args, dict):
            return reply(key, code=-32602, message="Invalid tool parameters")
        ticket = object()
        with guard:
            if key in pending:
                error = (-32600, "Duplicate outstanding request id")
            else:
                try:
                    jobs.put_nowait((key, tool, args, ticket))
                    pending[key] = ticket
                    return
                except queue.Full:
                    error = (-32000, "Tool queue full; request was not started")
        reply(key, code=error[0], message=error[1])

    worker = threading.Thread(target=work, name="photocraft-tools")
    worker.start()
    initialized = ready = False
    try:
        for line in _lines(sys.stdin.buffer):
            if disconnected.is_set():
                break
            if line is None:
                reply(None, code=-32600, message="Request too large")
                continue
            try:
                req = json.loads(line.decode("utf8"), parse_float=_number,
                                 parse_constant=_number, object_pairs_hook=_unique)
            except (ValueError, RecursionError):
                reply(None, code=-32700, message="Parse error")
                continue
            if (not isinstance(req, dict) or req.get("jsonrpc") != "2.0"
                    or not isinstance(req.get("method"), str)
                    or ("id" in req and not _id(req["id"]))):
                reply(None, code=-32600, message="Invalid request")
                continue
            method, params = req["method"], req.get("params", {})
            if "id" not in req:
                if not isinstance(params, dict):
                    continue
                if method == "notifications/initialized" and initialized:
                    ready = True
                elif method == "notifications/cancelled":
                    target = params.get("requestId")
                    with guard:
                        if _id(target) and pending.get(target) is not None:
                            del pending[target]
                continue  # Never dispatch tools/call notifications.
            key = req["id"]
            if not isinstance(params, dict):
                reply(key, code=-32602, message="Invalid params")
            elif method == "ping":
                reply(key, {})
            elif method == "initialize" and not initialized:
                version = params.get("protocolVersion")
                initialized = True
                reply(key, {"protocolVersion": version if version in PROTOCOLS else PROTOCOLS[-1],
                            "capabilities": {"tools": {}},
                            "serverInfo": {"name": name, "version": "0.1.0"}})
            elif not ready or method == "initialize":
                reply(key, code=-32600, message="Invalid initialization sequence")
            elif method == "tools/list":
                reply(key, {"tools": definitions()})
            elif method == "tools/call":
                submit(key, params)
            else:
                reply(key, code=-32601, message="Method not found")
    finally:
        jobs.put(None)
        worker.join()
