"""Compare the pinned menu audit to the runtime and classify every adapter route."""
import csv
import json
import os
from collections import Counter
from pathlib import Path
import tempfile
import unittest

from editor import ACTIONS
from engine import Session

MENU = Path(__file__).parent/"docs"/"menu-routes.csv"


def menu_rows():
    with MENU.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def classify(records):
    keys = {r["id"] for r in records}
    if len(keys)!=len(records) or len(keys)!=918 or not ACTIONS.keys()<=keys:
        raise ValueError("Registry drift or missing adapter command")
    for item in menu_rows():
        if (item["dispatch"]=="engine") != (item["id"] in keys):
            raise ValueError("Menu route changed: "+item["id"])
    return [dict(id=k,adapter="受限" if k in ACTIONS else "未支持",limits=ACTIONS.get(k,""))
            for k in sorted(keys)]


class Inventory(unittest.TestCase):
    def test_menu_classification(self):
        rows = menu_rows()
        self.assertEqual(len(set(r["id"] for r in rows)),631)
        self.assertEqual(len(set(r["menu_line"] for r in rows)),632)
        self.assertEqual(Counter(r["dispatch"] for r in rows),dict(engine=488,shell=25,gui=119))
        for row in rows:
            self.assertTrue(row["evidence"])
            self.assertEqual(row["adapter"],"受限" if row["id"] in ACTIONS else
                             "未支持" if row["dispatch"]=="engine" else "仅GUI")

    @unittest.skipUnless(os.getenv("PHOTOCRAFT_CLI"),"needs pinned CLI")
    def test_runtime(self):
        with tempfile.TemporaryDirectory() as root, Session(os.environ["PHOTOCRAFT_CLI"],root,"serve") as s:
            data = classify(s.call("engine.commands"))
        self.assertEqual(Counter(d["adapter"] for d in data),{"受限":63,"未支持":855})


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as root, Session(os.environ["PHOTOCRAFT_CLI"],root,"serve") as s:
        data = classify(s.call("engine.commands"))
    out = Path("local/command-status.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print(Counter(d["adapter"] for d in data))
