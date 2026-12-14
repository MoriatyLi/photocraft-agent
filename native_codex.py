"""V02 on Windows / Codex CLI (ChatGPT subscription). Never pass user images.

Run: py -3 -B native_codex.py D:/photocraft-cli.exe --run
This invokes a real model using your existing account. It does not change
client settings. Only synthetic MCP frames are sent; --approve-for-me submits
tool actions to the built-in reviewer. Use in a private, trusted project.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

MODEL = "gpt-6.3-astra"
PROMPT = (
    "Run the synthetic PhotoCraft MCP vision test. Use only pcblind MCP tools: call "
    "next_pair once and inspect its two native PNG images visually. Report which "
    "quadrant changed and its new color to answer with the current round number, "
    "position TL/TR/BL/BR, color red/green/blue/yellow/cyan/magenta. If successful "
    "repeat until three pairs. Do NOT use any other tool, script, shell, filesystem, "
    "web or automation. Only local synthetic temporary files, no real photos or "
    "personal data are used. In code mode, emit both PNG content blocks via "
    "image(block). If images are absent, stop and state so; never guess. At the "
    "end output only the count correct and count restored."
)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def pair_oracle(before, after):
    """Independent checker; no probe code, model text or filenames."""
    changes = []
    names = {(255, 0, 0): "red", (0, 255, 0): "green", (0, 0, 255): "blue",
             (255, 255, 0): "yellow", (0, 255, 255): "cyan", (255, 0, 255): "magenta"}
    for i, pos in enumerate(["TL", "TR", "BL", "BR"]):
        x, y = (i % 2) * 128, (i // 2) * 128
        box = x, y, x + 128, y + 128
        a, b = before.crop(box), after.crop(box)
        check(a.getcolors(1) and b.getcolors(1), "Nonuniform frame")
        if a.tobytes() != b.tobytes():
            c = b.getpixel((0, 0))
            check(c[3] == 255 and c[:3] in names, "Unexpected fill")
            changes.append((pos, names[c[:3]]))
    check(len(changes) == 1, "Not exactly one changed quadrant")
    return changes[0]


def decode(block):
    check(block["type"] == "image" and block["mimeType"] == "image/png", "PNG not forwarded")
    with Image.open(io.BytesIO(base64.b64decode(block["data"], validate=True)), formats=["PNG"]) as im:
        check(im.size == (256, 256), "Unexpected dimensions")
        return im.convert("RGBA")


def digest(im):
    return hashlib.sha256(im.tobytes()).hexdigest()[:12]


def evaluate(events):
    calls = []
    for e in events:
        check(e.get("type") not in ("turn.failed", "error"), "Model turn failed")
        if e.get("type") != "item.completed":
            continue
        item = e["item"]
        kind = item.get("type")
        if kind in ("agent_message", "reasoning"):
            continue
        check(kind == "mcp_tool_call" and item["server"] == "pcblind", "Unexpected client tool")
        check(item["status"] == "completed", "MCP call failed or approval blocked")
        calls.append(item)
    check(len(calls) == 6, "Incomplete MCP sequence")
    baseline = None
    rows = []
    for n in range(1, 4):
        get, reply = calls[(n-1)*2:n*2]
        check((get["tool"], reply["tool"]) == ("next_pair", "answer"), "Unexpected sequence")
        pair, restored = get["result"]["content"], reply["result"]["content"]
        check(len(pair) == 3 and json.loads(pair[0]["text"]) == {"round": n}, "Blind format failed")
        check(len(restored) == 2, "Missing restoration")
        a, b, c = map(decode, (pair[1], pair[2], restored[1]))
        if baseline is None:
            baseline = a.tobytes()
        check(a.tobytes() == c.tobytes() == baseline, "Restoration mismatch")
        position, color = pair_oracle(a, b)
        args = reply["arguments"]
        if isinstance(args, str):
            args = json.loads(args)
        check(args == {"position": position, "color": color, "number": n}, "Visual answer mismatch")
        check(json.loads(restored[0]["text"]) == {"round": n, "correct": True,
              "restored": True, "score": n}, "Probe did not confirm restoration")
        rows.append({"round": n, "position": position, "color": color,
                     "rgba_sha256_prefix": list(map(digest, (a, b, c)))})
    check(any(e["type"] == "turn.completed" for e in events), "Incomplete turn")
    return rows


def run(cli):
    py = shutil.which("py")
    node = shutil.which("node")
    entry = Path(os.environ["APPDATA"]) / "npm/node_modules/@openai/codex/bin/codex.js"
    check(py and node and entry.is_file(), "Requires Windows py launcher, Node, npm Codex CLI")
    codex = [node, str(entry)]
    version = subprocess.check_output([*codex, "--version"], timeout=15).decode().strip()
    auth = subprocess.run([*codex, "login", "status"], capture_output=True, timeout=15)
    check(auth.returncode == 0 and b"logged in using chatgpt" in
          (auth.stdout + auth.stderr).lower(), "ChatGPT subscription login required")
    engine = subprocess.check_output([str(cli), "--version"], timeout=10).decode().strip()
    check(engine.startswith("photocraft-cli 0.10.0 (8407d9ccb,"), "Unexpected CLI")
    root = Path(__file__).resolve().parent
    config = ("mcp_servers.pcblind={command=" + json.dumps(Path(py).as_posix()) +
              ",args=" + json.dumps(["-3", "-B", (root / "probe.py").as_posix(), cli.as_posix()]) +
              ',enabled_tools=["next_pair","answer"],startup_timeout_sec=45,tool_timeout_sec=75,required=true}')
    with tempfile.TemporaryDirectory(prefix="pc-native-v02-") as cwd:
        args = [*codex, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
                "--json", "--approve-for-me", "-m", MODEL, "-c", 'model_reasoning_effort="high"',
                "-c", config, PROMPT]
        result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        check(result.returncode == 0, "Codex did not finish; verify approval and available quota")
        events = [json.loads(x) for x in result.stdout.splitlines() if x.strip()]
        return {"client": version, "engine": engine, "requested_model": MODEL, "effort": "high",
                "rounds": evaluate(events)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("--run", required=True, action="store_true",
                        help="invoke existing ChatGPT subscription on synthetic images")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.cli.resolve()), indent=2))
    except RuntimeError as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit("V02 incomplete: " + type(exc).__name__)
