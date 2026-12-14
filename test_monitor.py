"""Synthetic monitor regression tests. No real images or network except local loopback."""
import base64
import io
import json
import os
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import monitor


class MonitorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        variables = patch.dict(os.environ, {"PHOTOCRAFT_MONITOR": "1", "PHOTOCRAFT_MONITOR_IMAGES": "0"})
        variables.start()
        self.addCleanup(variables.stop)
        self.info = dict(document="private-token", project="private-project.pcraft", revision=4,
                         width=32, height=32, layer=7, warnings=["private-path"],
                         layers=[{"id": 7, "name": "private-name", "kind": "Pixel", "hasMask": True}],
                         changed_xywh=[0, 1, 2, 3], selectionBounds=[1, 2, 3, 4])
        self.key = "temporary-test-password"
        self.red = Image.new("RGBA", (32, 32), "red")
        self.red.info["exif"] = b"private-exif"
        self.blue = Image.new("RGBA", (32, 32), "blue")

    def start(self, images):
        server = monitor.viewer(self.root, self.key, images=images)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        thread = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        def close():
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        self.addCleanup(close)
        return server.server_port

    def get(self, port, path="/snapshot", *, auth=True, method="GET", **headers):
        if auth:
            headers["Authorization"] = "Bearer " + base64.b64encode(self.key.encode()).decode()
        client = HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            client.request(method, path, headers=headers)
            r = client.getresponse()
            return r.status, r.read(), dict(r.getheaders())
        finally:
            client.close()

    def test_disabled_and_publication_failure_are_nonfatal(self):
        with patch.dict(os.environ, {"PHOTOCRAFT_MONITOR": "0"}):
            self.assertFalse(monitor.publish(self.root, self.info, self.red))
            self.assertEqual(list(self.root.iterdir()), [])
        self.assertTrue(monitor.publish(self.root, self.info, self.red))
        with patch.object(monitor.os, "replace", side_effect=PermissionError()):
            self.assertFalse(monitor.publish(self.root, {**self.info, "revision": 5}, self.blue))
        self.assertEqual(monitor._load(self.root, True).count(b"private"), 0)
        self.assertEqual(json.loads(monitor._load(self.root, True))["revision"], 4)
        self.assertEqual(len(list(self.root.iterdir())), 1)
        self.assertFalse(monitor.publish(self.root / "missing", self.info))

    def test_local_only_auth_no_controls(self):
        port = self.start(True)
        self.assertEqual(self.get(port)[0], 503)
        self.assertTrue(monitor.publish(self.root, self.info, self.red))
        status, page, headers = self.get(port, "/", auth=False)
        self.assertEqual(status, 200)
        self.assertNotIn(self.key.encode(), page)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(self.get(port, auth=False)[0], 403)
        self.assertEqual(self.get(port, auth=False, Authorization="Bearer fake")[0], 403)
        self.assertEqual(self.get(port, Host="invalid.host")[0], 403)
        self.assertEqual(self.get(port, Origin="https://invalid.host")[0], 403)
        self.assertEqual(self.get(port, "/../editor.py")[0], 404)
        self.assertEqual(self.get(port, "/snapshot?token=bad")[0], 404)
        self.assertEqual(self.get(port, method="POST")[0], 501)
        status, body, headers = self.get(port)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertNotIn(b"private", body)
        self.assertNotIn("after", json.loads(body))
        self.assertTrue(json.loads(body)["layers"][0]["mask"])
        (self.root / monitor._FILE).write_bytes(b"bad")
        self.assertEqual(self.get(port)[0], 503)

    def test_double_opt_in_and_current_account(self):
        os.environ["PHOTOCRAFT_MONITOR_IMAGES"] = "1"
        self.assertTrue(monitor.publish(self.root, self.info, self.red, self.blue))
        raw = (self.root / monitor._FILE).read_bytes()
        if os.name == "nt":
            self.assertNotIn(b'"revision"', raw)
            with patch.object(monitor, "_storage", side_effect=PermissionError()):
                self.assertEqual(self.get(self.start(True))[0], 503)
        else:
            self.assertEqual((self.root / monitor._FILE).stat().st_mode & 0o077, 0)
        status, hidden, _ = self.get(self.start(False))
        self.assertEqual(status, 200)
        self.assertNotIn("after", json.loads(hidden))
        self.assertNotIn("before", json.loads(hidden))
        port = self.start(True)
        body = json.loads(self.get(port)[1])
        for label, expected in [("before", self.blue), ("after", self.red)]:
            raw = base64.b64decode(body[label], validate=True)
            with Image.open(io.BytesIO(raw)) as actual:
                self.assertEqual(actual.tobytes(), expected.tobytes())
                self.assertNotIn("exif", actual.info)
        self.assertTrue(monitor.publish(self.root, {**self.info, "revision": 6}, self.blue, self.red))
        self.assertEqual(json.loads(self.get(port)[1])["revision"], 6)

    @unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"), "set PHOTOCRAFT_CLI for engine test")
    def test_real_engine_survives_viewer_shutdown(self):
        from engine import Session, pixels
        from probe import sample
        with Session(os.environ["PHOTOCRAFT_CLI"], self.root, "serve") as engine:
            sample(engine.src / "sample.png")
            engine.call("doc.open", path="sample.png")
            with monitor.viewer(self.root, self.key) as server:
                thread = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
                thread.start()
                try:
                    info = engine.call("doc.inspect")
                    self.assertTrue(monitor.publish(self.root, info, pixels(engine.render())))
                    body = json.loads(self.get(server.server_port)[1])
                    self.assertEqual(body["revision"], info["revision"])
                finally:
                    server.shutdown()
                    thread.join(timeout=2)
            engine.execute("select.rect", x=0, y=0, width=16, height=16)
            state = engine.call("doc.inspect")
            self.assertGreater(state["revision"], info["revision"])
            self.assertTrue(monitor.publish(self.root, state, pixels(engine.render())))
            self.assertEqual(state["revision"], json.loads(monitor._load(self.root, False))["revision"])
