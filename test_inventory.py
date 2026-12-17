"""Compare the pinned menu audit to the runtime and classify every adapter route."""
import csv
import json
import os
from collections import Counter
from pathlib import Path
import re
import tempfile
import unittest

from editor import ACTIONS
from engine import Session
import skill_inventory

MENU = Path(__file__).parent/"docs"/"menu-routes.csv"
REQUIRED_CARD_SECTIONS = (
    "### 适用条件",
    "### 禁用与豁免",
    "### 观察证据",
    "### 推荐工具",
    "### 操作顺序",
    "### 风险与典型失败",
    "### 验证与停止条件",
    "### 来源定位",
)
VALID_SUPPORT = {"Native", "Approximate", "Conceptual", "Unsupported"}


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

    def test_skill_capability_index_in_sync(self):
        self.assertTrue(skill_inventory.INDEX_PATH.is_file(), "generated/capability-index.json missing")
        disk = json.loads(skill_inventory.INDEX_PATH.read_text(encoding="utf8"))
        live = skill_inventory.build_index()
        self.assertEqual(disk, live, "capability-index.json drifted; re-run `py -3 skill_inventory.py`")
        self.assertEqual(disk["counts"], {
            "actions": 63,
            "single_doc_mcp_tools": 24,
            "multi_doc_mcp_tools": 25,
            "camera_raw_fields": 49,
        })

    def test_skill_capability_refs_zero_drift(self):
        valid = skill_inventory.valid_capability_ids()
        result = skill_inventory.validate_skill_directory()
        missing = sorted(valid - set(result["referenced"]))
        self.assertEqual(result["stale"], {}, f"Stale capability_refs found: {result['stale']}")
        self.assertEqual(missing, [], f"Uncovered capability IDs: {missing}")

    def test_skill_markdown_structure_and_links(self):
        root = skill_inventory.SKILL_ROOT
        skill_md = root / "SKILL.md"
        self.assertTrue(skill_md.is_file())
        seen_ids = {}
        for path in sorted(root.rglob("*.md")):
            text = path.read_text(encoding="utf8")
            rel = str(path.relative_to(root)).replace("\\", "/")
            self.assertIsNone(re.search(r"!\[[^\]]*\]\(", text), f"Image link disallowed in {rel}")
            for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
                href = match.group(1)
                if not href.startswith(("http://", "https://", "file://", "#")):
                    target = (path.parent / href.split("#")[0]).resolve()
                    self.assertTrue(target.exists(), f"Broken link in {rel}: {href}")
            if path.name == "SKILL.md":
                continue
            lines = text.splitlines()
            card_ranges = []
            i = 0
            while i < len(lines):
                if lines[i].strip() == "---" and i + 1 < len(lines) and re.match(r"^[a-zA-Z_][a-zA-Z0-9_-]*\s*:", lines[i + 1]):
                    end = i + 1
                    while end < len(lines) and lines[end].strip() != "---":
                        end += 1
                    if end < len(lines):
                        blk = "\n".join(lines[i + 1:end])
                        if re.search(r"^id:\s*", blk, re.M):
                            card_ranges.append((i, end, blk))
                        i = end + 1
                        continue
                i += 1
            self.assertTrue(card_ranges, f"Expected decision cards in {rel}")
            for idx, (_, end, blk) in enumerate(card_ranges):
                body_end = card_ranges[idx + 1][0] if idx + 1 < len(card_ranges) else len(lines)
                body = "\n".join(lines[end + 1:body_end])
                cid = re.search(r"^id:\s*(.+)$", blk, re.M).group(1).strip()
                sup = re.search(r"^support:\s*(.+)$", blk, re.M).group(1).strip()
                self.assertNotIn(cid, seen_ids, f"Duplicate card id {cid} in {rel} and {seen_ids.get(cid)}")
                seen_ids[cid] = rel
                self.assertIn(sup, VALID_SUPPORT, f"Invalid support {sup!r} in {rel}:{cid}")
                for heading in REQUIRED_CARD_SECTIONS:
                    self.assertIn(heading, body, f"Missing {heading} in {rel}:{cid}")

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
