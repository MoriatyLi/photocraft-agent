"""P1 parser, audit integrity and optional pinned-source regression tests."""
import json
import os
from pathlib import Path
import unittest

from capability_registry import build, parameter_hints
from engine import PIN


class RegistryTests(unittest.TestCase):
    def test_ranges_enum_nested_and_output(self):
        hints = parameter_hints('{"x":-2..1.5 px?,"mode":"add|replace"="add",'
                                '"cfg":{"x":0,"y":0},"value":[1,2,3]} → {"result":id}')
        fields = hints["fields"]
        self.assertEqual([f["name"] for f in fields], ["x", "mode", "cfg", "value"])
        self.assertEqual(fields[0]["minimum"], -2)
        self.assertEqual(fields[0]["maximum"], 1.5)
        self.assertEqual(fields[0]["unit"], "px")
        self.assertTrue(fields[0]["optional_hint"])
        self.assertEqual(fields[1]["choices"], ["add", "replace"])
        self.assertEqual(fields[1]["default_notation"], '"add"')
        self.assertEqual(hints["tail"], '→ {"result":id}')
        self.assertNotIn("type", fields[2])

    def test_unresolved_is_retained(self):
        self.assertEqual(parameter_hints('{"x":1')['tail'], '{"x":1')
        hints = parameter_hints('{"points":json, …params} + {"path":id}')
        self.assertEqual(hints["unparsed"], ["…params"])
        self.assertEqual(hints["tail"], '+ {"path":id}')
        self.assertNotIn("type", hints["fields"][0])

    def test_wrong_or_incomplete_engine(self):
        for pin in ("not-pinned", PIN):
            with self.assertRaises(ValueError):
                build({"upstream": pin, "version": f"photocraft-cli 0.10.0 ({PIN[:9]},",
                       "commands": {}})

    @unittest.skipUnless(os.environ.get("PHOTOCRAFT_AUDIT"), "provide synthetic audit snapshot")
    def test_snapshot(self):
        audit = json.loads(Path(os.environ["PHOTOCRAFT_AUDIT"]).read_text(encoding="utf8"))
        upstream = os.environ.get("PHOTOCRAFT_UPSTREAM")
        result = build(audit, Path(upstream) if upstream else None)
        self.assertEqual(set(result["commands"]), set(audit["commands"]))
        self.assertEqual(result["summary"]["never_enabled_in_sample"], 146)
        self.assertEqual(result["summary"]["enabled"]["pixel"], 700)
        self.assertEqual(len(result["commands"]["filter.cameraRaw"]["hints"]["fields"]), 49)
        for command, row in result["commands"].items():
            self.assertEqual(row["params"], audit["commands"][command]["states"]["pixel"]["params"])
            self.assertEqual(row["execution"], "unverified")
        if upstream:
            self.assertEqual(result["summary"]["menu_unique"], 631)
            self.assertEqual(result["summary"]["menu_rows"], 632)
            self.assertEqual(result["summary"]["toolbar_ids"], 67)
            self.assertEqual(result["summary"]["missing_engine_locations"], 0)
        first = next(iter(audit["commands"].values()))
        del first["states"]["smart"]
        with self.assertRaises(ValueError):
            build(audit)


if __name__ == "__main__":
    unittest.main()
