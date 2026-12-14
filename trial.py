"""Local MCP test client. Emit the original image blocks for multimodal relay."""
import base64
import json
import subprocess
import sys
from pathlib import Path

from verify import POSITIONS, COLORS


def run(cli):
    directory = Path(__file__).resolve().parent
    out = directory / "local" / "trial"
    out.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen([sys.executable, directory / "probe.py", cli],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def rpc(index, method, **params):
            data = {"jsonrpc": "2.0", "method": method, "params": params}
            if index is not None:
                data["id"] = index
            child.stdin.write(json.dumps(data).encode() + b"\n")
            child.stdin.flush()
            if index is not None:
                response = json.loads(child.stdout.readline())
                if response.get("id") != index or response["result"].get("isError"):
                    raise RuntimeError("MCP call failed")
                return response["result"]

        rpc(1, "initialize", protocolVersion="2025-06-18", capabilities={},
            clientInfo={"name": "relay", "version": "0.1.0"})
        rpc(None, "notifications/initialized")
        print([t["name"] for t in rpc(2, "tools/list")["tools"]])
        for n in range(1, 4):
            blocks = rpc(2*n+1, "tools/call", name="next_pair", arguments={})["content"]
            if len(blocks) != 3 or json.loads(blocks[0]["text"]) != {"round": n}:
                raise RuntimeError("Invalid pair")
            for idx, b in enumerate(blocks[1:]):
                if b["type"] != "image" or b["mimeType"] != "image/png":
                    raise RuntimeError("Missing PNG")
                (out / f"{n}-{idx}.png").write_bytes(base64.b64decode(b["data"], validate=True))
            print("round", n, "before and after in local/trial", flush=True)
            while True:
                answer = input("position color > ").split()
                if len(answer) == 2 and answer[0] in POSITIONS and answer[1] in COLORS:
                    break
            result = rpc(2*n+2, "tools/call", name="answer", arguments={
                "number": n, "position": answer[0], "color": answer[1]})["content"]
            print(result[0]["text"], flush=True)
            (out / f"{n}-restored.png").write_bytes(base64.b64decode(result[1]["data"]))
        if json.loads(result[0]["text"])["score"] != 3:
            raise SystemExit(1)


if __name__ == "__main__":
    run(sys.argv[1])
