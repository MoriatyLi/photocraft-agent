"""Export a local, state-aware command index without opening user files."""
import json
import sys
import tempfile
from pathlib import Path

from engine import PIN, Session
from probe import sample


def inventory(engine):
    records = {}

    def capture(name):
        for item in engine.call("engine.commands"):
            row = records.setdefault(item["id"], {"states": {}})
            row["states"][name] = item

    capture("empty")
    sample(engine.src / "sample.png")
    engine.call("doc.open", path="sample.png")
    capture("pixel")
    engine.execute("select.rect", x=0, y=0, width=128, height=128)
    capture("selection")
    engine.execute("layer.newAdjustmentLayer.curves", points=[[0, 0], [128, 160], [255, 255]])
    engine.execute("select.deselect")
    capture("adjustment_mask")
    while engine.call("doc.inspect")["canUndo"]:
        if not engine.execute("edit.undo"):
            raise RuntimeError("Unexpected history")
    engine.execute("layer.layerMask.revealAll")
    capture("pixel_mask")
    engine.execute("edit.undo")
    engine.execute("layer.smartObjects.convertToSmartObject")
    capture("smart")
    engine.execute("filter.blur.gaussianBlur", radius=3)
    capture("smart_filter")
    return {"upstream": PIN, "version": engine.version, "commands": records}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root, Session(sys.argv[1], root, "serve") as engine:
        report = inventory(engine)
    dest = Path("local/catalog.json")
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    rows = report["commands"]
    print(len(rows), "unique ids")
    for key in next(iter(rows.values()))["states"]:
        print(key, sum(row["states"].get(key, {}).get("enabled", False) for row in rows.values()))
