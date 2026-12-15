"""PhotoCraft 0.10.0 transports. One subprocess owns one document session."""
import base64
import io
import json
import subprocess
import threading
from contextlib import suppress
from pathlib import Path
from time import perf_counter

from PIL import Image

PIN = "8407d9ccb125af52944fca9d228383459f94aaef"
MAX_REPLY = 64 * 1024 * 1024  # Includes base64 PNG and response envelope.


class EngineError(RuntimeError):
    """Rejected engine operation or unavailable capability."""


class TransportError(EngineError):
    """Session is unusable. An interrupted write may have committed; never replay."""


class Session:
    def __init__(self, cli, root, mode="mcp", *, timeout=60):
        if mode not in ("mcp", "serve"):
            raise ValueError("Use mcp or serve")
        if type(timeout) not in (float, int) or not 0 < timeout <= threading.TIMEOUT_MAX:
            raise ValueError("Use a finite positive timeout in seconds")
        self.timeout = timeout
        self._lock = threading.RLock()
        self._closed = False
        self.cli = str(cli)
        self.mode = mode
        self.root = Path(root).resolve()
        self.src, self.dst = [self.root / name for name in ("input", "output")]
        for directory in (self.src, self.dst):
            directory.mkdir(parents=True, exist_ok=True)
            if directory.resolve() != directory:
                raise ValueError("Use dedicated, non-linked directories")
        version = subprocess.check_output([self.cli, "--version"], timeout=10).decode().strip()
        if not version.startswith(f"photocraft-cli 0.10.0 ({PIN[:9]},"):
            raise EngineError("Expected PhotoCraft CLI 0.10.0 at " + PIN[:9])
        self.version = version
        self.args = [mode, "--automation-read-root", str(self.src),
                     "--automation-write-root", str(self.dst)]
        self.proc = subprocess.Popen([self.cli, *self.args], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.seq = 0
        try:
            if mode == "mcp":
                self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                         "clientInfo": {"name": "photocraft-agent", "version": "0.1.0"}})
                self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
                self.tools = {t["name"] for t in self.rpc("tools/list", {})["tools"]}
            else:
                self.tools = set(self.rpc("methods", {}))
        except BaseException:
            self.close()
            raise

    def close(self):
        """Wait for the current RPC; closing a dead or closed child is safe."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            with suppress(OSError):
                self.proc.stdin.close()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _require_alive(self):
        if self._closed or self.proc.poll() is not None:
            raise TransportError("Engine stopped; restart and verify the last checkpoint")

    @staticmethod
    def _encode(body):
        try:
            return json.dumps(body, allow_nan=False, separators=(",", ":")).encode() + b"\n"
        except (TypeError, ValueError, RecursionError) as exc:
            raise EngineError("Use finite, JSON-serializable request parameters") from exc

    def _write(self, data):
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def send(self, body):
        """Write a one-way initialization notification."""
        with self._lock:
            self._require_alive()
            self._write(self._encode(body))

    def _receive(self):
        while True:
            line = self.proc.stdout.readline(MAX_REPLY + 1)
            if not line or len(line) > MAX_REPLY or not line.endswith(b"\n"):
                raise TransportError("Engine stream closed, incomplete or oversized")
            reply = json.loads(line.decode("utf8"))
            if not isinstance(reply, dict):
                raise TransportError("Malformed engine reply")
            if self.mode == "mcp" and reply.get("jsonrpc") != "2.0":
                raise TransportError("Invalid engine protocol")
            if "id" not in reply and "method" in reply:
                continue  # Progress notifications are not terminal responses.
            if type(reply.get("id")) is not int or reply["id"] != self.seq:
                raise TransportError("Mismatched engine response")
            if ("result" in reply) == ("error" in reply):
                raise TransportError("Ambiguous engine response")
            if self.mode == "serve" and reply.get("ok") is not ("result" in reply):
                raise TransportError("Inconsistent engine status")
            return reply

    def rpc(self, method, params):
        # Lock the whole exchange, not just writes: the stream has one reader.
        with self._lock:
            self._require_alive()
            self.seq += 1
            req = {"id": self.seq, "method": method, "params": params}
            if self.mode == "mcp":
                req["jsonrpc"] = "2.0"
            data = self._encode(req)
            expired = threading.Event()

            def timeout():
                expired.set()
                self.proc.kill()

            # Python 3.12 on Windows uses a 15.625 ms clock for monotonic().
            # Use the performance counter to enforce deadlines within one tick.
            deadline = perf_counter() + self.timeout
            watchdog = threading.Timer(self.timeout, timeout)
            watchdog.start()
            try:
                try:
                    self._write(data)
                    reply = self._receive()
                finally:
                    watchdog.cancel()
                    watchdog.join()  # A late timer must never kill the next RPC.
                if perf_counter() >= deadline or expired.is_set():
                    expired.set()
                    raise TransportError("Deadline expired")
            except (OSError, ValueError, RecursionError, TransportError) as exc:
                # Never attempt to resync a possibly half-written request.
                with suppress(OSError):
                    self.proc.kill()
                self.close()
                detail = "timed out" if expired.is_set() else "lost synchronization"
                raise TransportError(f"Engine {detail}; recover from a verified checkpoint") from exc
            except BaseException:
                # An interrupt while reading leaves the next response ambiguous.
                with suppress(OSError):
                    self.proc.kill()
                self.close()
                raise
            if "error" in reply:
                raise EngineError(str(reply["error"]))
            return reply["result"]

    def call(self, name, **args):
        if name not in self.tools:
            raise EngineError("Tool unavailable: " + name)
        if self.mode != "mcp":
            return self.rpc(name, args)
        out = self.rpc("tools/call", {"name": name, "arguments": args})
        if not isinstance(out, dict) or not isinstance(out.get("content"), list):
            raise EngineError("Invalid MCP tool result")
        blocks = [b for b in out["content"] if isinstance(b, dict)]
        text = next((b.get("text") for b in blocks if b.get("type") == "text"), None)
        if out.get("isError"):
            raise EngineError(text or "Upstream tool rejected operation")
        if name == "render_preview":
            block = next((b for b in blocks if b.get("type") == "image"), None)
            if not block:
                raise EngineError("Missing preview image")
            return block
        try:
            return json.loads(text)
        except (TypeError, ValueError) as exc:
            raise EngineError("Invalid tool payload") from exc

    def execute(self, command, **params):
        if self.mode == "mcp":
            return self.call("command_run", id=command, params=params, wait=True)
        return self.call("engine.execute", command=command, params=params, wait=True)

    def render(self, side=0):
        if self.mode == "mcp":
            block = self.call("render_preview", max_side=side)
        else:
            data = self.call("doc.render", maxSide=side)
            block = {"type": "image", "mimeType": data["mime"], "data": data["base64"]}
        pixels(block)
        return block


def pixels(block):
    if (not isinstance(block, dict) or block.get("type") != "image"
            or block.get("mimeType") != "image/png" or not isinstance(block.get("data"), str)):
        raise EngineError("Missing PNG")
    try:
        with Image.open(io.BytesIO(base64.b64decode(block["data"], validate=True)),
                        formats=["PNG"]) as im:
            if im.n_frames != 1:
                raise EngineError("Expected a single PNG frame")
            return im.convert("RGBA")
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise EngineError("Unusable PNG frame") from exc
