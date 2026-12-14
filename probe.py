"""Blind headless vision check over the upstream MCP server."""
import hashlib
import json
import secrets
import sys
import tempfile
from pathlib import Path

from PIL import Image

from engine import Session, pixels, EngineError
from stdio import serve
from verify import COLORS, POSITIONS, classify

SIZE = 256


def check(condition, message):
    if not condition:
        raise EngineError(message)


def sample(path):
    rng = secrets.SystemRandom()
    image = Image.new("RGB", (SIZE, SIZE))
    for idx, color in enumerate(rng.sample(list(COLORS.values()), 4)):
        x, y = idx % 2 * 128, idx // 2 * 128
        image.paste(color, (x, y, x + 128, y + 128))
    image.save(path)
    return image.convert("RGBA")


class Probe:
    def __init__(self, session):
        self.session = session
        self.round = 0
        self.pending = None
        self.results = []
        self.failed = False
        self.path = session.src / "sample.png"
        self.source = sample(self.path)
        self.digest = hashlib.sha256(self.path.read_bytes()).digest()
        outside = session.root / "outside.png"
        sample(outside)
        try:
            session.call("doc_open", path=str(outside))
        except EngineError as exc:
            if "automation path rejected" not in str(exc):
                raise
        else:
            raise EngineError("Read outside input root succeeded")
        opened = session.call("doc_open", path=self.path.name)
        self.initial = self.inspect()
        catalog = {c["id"] for c in session.call("command_list")}
        check({"select.rect", "edit.fill", "edit.undo"} <= catalog, "Missing command")
        self.count = len(catalog)
        self.baseline = session.render()
        state = self.initial
        check(opened["index"] == 0 and state["width"] == state["height"] == SIZE
              and len(state["layers"]) == 1 and state["layers"][0]["kind"] == "Pixel"
              and not state["hasSelection"] and self.source == pixels(self.baseline),
              "Invalid first frame or layer state")

    def inspect(self):
        return self.session.call("doc_inspect")

    def next(self):
        if self.failed or self.pending or self.round >= 3:
            raise ValueError("No new round available")
        self.failed = True  # an interrupted edit must never be retried in-place
        x, y = secrets.randbelow(2) * 128, secrets.randbelow(2) * 128
        choices = [v for v in COLORS.values()
                   if Image.new("RGBA", (1, 1), v).getpixel((0, 0)) != self.source.getpixel((x, y))]
        self.session.execute("select.rect", x=x, y=y, width=128, height=128, antiAlias=False)
        self.session.execute("edit.fill", contents="color", color=secrets.choice(choices))
        changed = self.session.render()
        classify(pixels(self.baseline), pixels(changed))
        self.round += 1
        self.pending = changed
        self.failed = False
        return [self.baseline, changed]

    def answer(self, number, position, color):
        if (self.failed or not self.pending or number != self.round
                or position not in POSITIONS or color not in COLORS):
            raise ValueError("Invalid answer or round")
        self.failed = True
        correct = (position, color) == classify(pixels(self.baseline), pixels(self.pending))
        state = self.inspect()
        base = self.initial["history"]
        while state["history"] != base:
            history = state["history"]
            check(state["canUndo"] and history[:len(base)] == base and len(history) <= len(base)+4,
                  "History diverged")
            self.session.execute("edit.undo")
            state = self.inspect()
            check(len(state["history"]) < len(history), "Undo stalled")
        restored = self.session.render()
        check(all(state[k] == self.initial[k] for k in
                  ("layers", "activeLayer", "hasSelection", "selectionBounds", "width", "height"))
              and pixels(restored).tobytes() == self.source.tobytes()
              and pixels(restored).size == self.source.size
              and hashlib.sha256(self.path.read_bytes()).digest() == self.digest,
              "Restoration mismatch")
        self.results.append(correct)
        self.pending = None
        self.failed = False
        return {"round": number, "correct": correct, "restored": True,
                "score": sum(self.results)}, restored


def definitions():
    return [
        {"name": "next_pair", "description": "Start one of three rounds. Before PNG then after PNG.",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "answer", "description": "Which quadrant changed and to what new color? Restores baseline.",
         "inputSchema": {"type": "object", "properties": {
             "number": {"type": "integer", "minimum": 1, "maximum": 3},
             "position": {"type": "string", "enum": list(POSITIONS)},
             "color": {"type": "string", "enum": list(COLORS)}},
             "required": ["number", "position", "color"], "additionalProperties": False}},
    ]


def tool(probe, name, args):
    if name == "next_pair" and args == {}:
        frames = probe.next()
        info = {"round": probe.round}
    elif name == "answer" and isinstance(args, dict) and set(args) == {"number", "position", "color"}:
        info, restored = probe.answer(**args)
        frames = [restored]
    else:
        raise ValueError("Invalid arguments")
    return {"content": [{"type": "text", "text": json.dumps(info)}, *frames]}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="photocraft-") as folder:
        with Session(sys.argv[1], folder) as engine:
            probe = Probe(engine)
            serve(lambda name, args: tool(probe, name, args), definitions, "photocraft-probe")
