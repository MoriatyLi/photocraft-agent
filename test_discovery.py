"""Read-only discovery: fake denial checks, optional live PhotoCraft registry smoke test."""
import json
import os
import tempfile
import unittest

import discovery
from stdio import Rejected

WRAPPED = {"filter.blur.gaussianBlur": "radius: 0.1..1000 px, smart object only"}


class ReadOnly:
    version = "fixture"

    def __init__(self):
        self.calls = 0
        self.rows = [
            {"id": "filter.blur.gaussianBlur", "label": "Gaussian Blur…",
             "menu": ["Filter", "Blur"], "params": '{"radius":0.1..1000=1}',
             "enabled": False, "disabledReason": "no document open", "needsDocument": True},
            {"id": "filter.cameraRaw", "enabled": True, "params": '{"exposure":-5..5=0}'},
            {"id": "layer.layerMask.edit", "enabled": True, "params": '{"feather":0..1000?}'},
        ]

    def call(self, method):
        if method != "engine.commands":
            raise AssertionError("Discovery must never perform an edit")
        self.calls += 1
        return self.rows


def invoke(engine, name, **args):
    result = discovery.call(engine, name, args, WRAPPED)
    return json.loads(result["content"][0]["text"])


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.engine = ReadOnly()

    def test_validation_before_rpc(self):
        for arguments in ({"limit": True}, {"limit": 41}, {"offset": -1}, {"enabled": 1},
                          {"query": None}, {"query": "x"*161}, {"wrapped": 0}, {"typo": 0}):
            with self.assertRaises(Rejected):
                invoke(self.engine, "search_commands", **arguments)
        for arguments in ({}, {"command": 9}, {"command": ""}, {"command": "abc", "params": {}}):
            with self.assertRaises(Rejected):
                invoke(self.engine, "describe_command", **arguments)
        self.assertEqual(self.engine.calls, 0)

    def test_state_and_wrapper_independence(self):
        row = invoke(self.engine, "describe_command", command=next(iter(WRAPPED)))
        self.assertEqual(row["disabled_reason"], "no document open")
        self.assertTrue(row["wrapped"])
        self.assertFalse(row["enabled"])
        self.assertEqual(row["wrapper_parameters"], next(iter(WRAPPED.values())))
        self.assertEqual(row["engine_parameter_notation"], '{"radius":0.1..1000=1}')
        self.engine.rows[0].update(enabled=True, disabledReason=None)
        self.assertTrue(invoke(self.engine, "describe_command", command=row["command"])["enabled"])
        self.assertEqual(self.engine.calls, 2)
        self.assertIsNone(invoke(self.engine, "describe_command", command="filter.cameraRaw")["wrapper_parameters"])

    def test_search(self):
        page = invoke(self.engine, "search_commands", limit=1)
        self.assertEqual((page["next_offset"], page["total"]), (1, 3))
        self.assertEqual(page["results"][0]["command"], next(iter(WRAPPED)))
        page = invoke(self.engine, "search_commands", offset=1, limit=2)
        self.assertIsNone(page["next_offset"])
        self.assertEqual(len(page["results"]), 2)
        for q in ("高斯模糊", "CameraRaw 曝光", "蒙版 羽化", "Gaussian RADIUS"):
            self.assertEqual(invoke(self.engine, "search_commands", query=q)["total"], 1)
        self.assertEqual(invoke(self.engine, "search_commands", enabled=True, wrapped=True)["total"], 0)
        self.assertEqual(invoke(self.engine, "search_commands", enabled=True, wrapped=False)["total"], 2)

    def test_unknown_and_duplicate(self):
        with self.assertRaises(Rejected):
            invoke(self.engine, "describe_command", command="unknown")
        self.engine.rows.append(self.engine.rows[0])
        with self.assertRaises(Rejected):
            invoke(self.engine, "search_commands")

    @unittest.skipUnless(os.environ.get("PHOTOCRAFT_CLI"), "set PHOTOCRAFT_CLI for real engine")
    def test_real_registry(self):
        from engine import Session
        with tempfile.TemporaryDirectory() as root, Session(os.environ["PHOTOCRAFT_CLI"], root, "serve") as engine:
            before = engine.call("session.list")
            page = invoke(engine, "search_commands")
            self.assertEqual(page["total"], 918)
            self.assertEqual(len(page["results"]), 12)
            item = invoke(engine, "describe_command", command="filter.cameraRaw")
            self.assertIn('"exposure":-5..5=0', item["engine_parameter_notation"])
            self.assertFalse(item["wrapped"])
            self.assertFalse(item["enabled"])
            self.assertEqual(engine.call("session.list"), before)


if __name__ == "__main__":
    unittest.main()
