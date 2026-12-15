"""Transport tests. Real-engine tests use PHOTOCRAFT_CLI and synthetic input."""
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

from engine import EngineError, Session, TransportError, pixels
from probe import sample
from stdio import MAX_REQUEST


class Wire(unittest.TestCase):
    def test_lifecycle_queue_and_malformed_frames(self):
        # A deliberately slow non-image handler exercises the queue, not editing.
        script = """
from stdio import serve
import time
calls = []
def handle(name, args):
    calls.append(name)
    if name == 'slow':
        time.sleep(.5)
    return {'content': [{'type':'text', 'text':','.join(calls)}]}
serve(handle, lambda: [], 'exerciser')
"""
        with subprocess.Popen([sys.executable, "-c", script], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as child:
            timer = threading.Timer(15, child.kill)
            timer.start()

            def send(key, method, **params):
                row = {"jsonrpc": "2.0", "method": method, "params": params}
                if key is not None:
                    row["id"] = key
                child.stdin.write(json.dumps(row).encode() + b"\n")
                child.stdin.flush()

            def receive(key):
                row = json.loads(child.stdout.readline())
                self.assertEqual(row["id"], key)
                return row

            try:
                send(0, "tools/list")
                self.assertEqual(receive(0)["error"]["code"], -32600)
                send(1, "initialize", protocolVersion="2025-06-18", capabilities={},
                     clientInfo={"name": "test", "version": "1"})
                self.assertEqual(receive(1)["result"]["protocolVersion"], "2025-06-18")
                send(None, "notifications/initialized")
                send(2, "tools/call", name="slow")
                send(3, "tools/call", name="cancel-me")
                send(None, "notifications/cancelled", requestId=3)
                send(4, "ping")
                self.assertEqual(receive(4)["result"], {})
                send(5, "tools/call", name="end")
                self.assertEqual(receive(2)["result"]["content"][0]["text"], "slow")
                self.assertEqual(receive(5)["result"]["content"][0]["text"], "slow,end")
                send(None, "tools/call", name="ignored")
                child.stdin.write(b'{"jsonrpc":"2.0","id":9,"id":10,"method":"ping"}\n')
                child.stdin.write(b'{"jsonrpc":"2.0","id":9,"method":"ping","params":{"x":1e999}}\n')
                child.stdin.write(b'x' * (MAX_REQUEST + 1) + b'\n')
                child.stdin.flush()
                for code in (-32700, -32700, -32600):
                    self.assertEqual(receive(None)["error"]["code"], code)
                send(6, "tools/call", name="ok")
                self.assertEqual(receive(6)["result"]["content"][0]["text"], "slow,end,ok")
                child.stdin.close()
                self.assertEqual(child.wait(5), 0)
            finally:
                timer.cancel()
                if child.poll() is None:
                    child.kill()

    @unittest.skipUnless(os.getenv("PHOTOCRAFT_CLI"), "set PHOTOCRAFT_CLI")
    def test_cancel_native_filter_preserves_document(self):
        with tempfile.TemporaryDirectory() as folder, Session(
                os.environ["PHOTOCRAFT_CLI"], folder, "serve") as session:
            from PIL import Image
            src = Image.new("RGB", (1600, 1200), "red")
            src.paste("blue", (0, 0, 800, 1200))
            src.save(session.src / "cut.png")
            session.call("doc.open", path="cut.png")
            before = session.call("doc.inspect")
            job = session.call("engine.execute", command="filter.blur.gaussianBlur",
                               params={"radius": 40}, wait=False)
            self.assertTrue(job["pending"])
            session.call("jobs.cancel", job=job["job"])
            jobs = session.call("jobs.list")["jobs"]
            self.assertEqual(next(j["state"] for j in jobs if j["id"] == job["job"]), "cancelled")
            actual = pixels(session.render())
            self.assertTrue(actual.tobytes() == src.convert("RGBA").tobytes())
            after = session.call("doc.inspect")
            for key in ("history", "revision", "layers", "activeLayer", "hasSelection"):
                self.assertEqual(before[key], after[key])

    @unittest.skipUnless(os.getenv("PHOTOCRAFT_CLI"), "set PHOTOCRAFT_CLI")
    def test_parallel_calls_and_failed_session(self):
        with tempfile.TemporaryDirectory() as folder, Session(
                os.environ["PHOTOCRAFT_CLI"], folder, "serve") as session:
            sample(session.src / "test.png")
            session.call("doc.open", path="test.png")
            with self.assertRaises(EngineError):
                session.execute("select.rect", x=float("nan"), y=0, width=10, height=10)
            rev = session.call("doc.inspect")["revision"]

            def rpc(i):
                if i % 2:
                    return session.call("doc.inspect")["revision"]
                return pixels(session.render()).size

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(list(pool.map(rpc, range(64))), [(256, 256), rev] * 32)
            session.timeout = 1e-6
            with self.assertRaisesRegex(TransportError, "timed out"):
                session.call("engine.commands")
            self.assertIsNotNone(session.proc.poll())
            with self.assertRaises(TransportError):
                session.call("doc.inspect")
            session.close()
            session.close()


if __name__ == "__main__":
    unittest.main()
