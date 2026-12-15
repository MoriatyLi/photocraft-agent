"""Opt-in, synthetic-only Windows benchmark of PhotoCraft desktop engine RPCs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
from statistics import median
import subprocess
import tempfile
import time

from PIL import Image, ImageChops

from bench import elapsed, peak_working_set

DESKTOP_SHA = "5edf9461fb33181e908f2df6a8223dbbe1b549bce07543c8627e727a8f6f2fb0"


def renderer(info, expected):
    gpu = info["info"]["gpu"]
    if (gpu["canvas"] != expected or gpu["lost"] is not None or
            (expected == "gpu" and (gpu["deviceType"] not in ("integratedGpu", "discreteGpu")
                                    or gpu["fallback"]))):
        raise RuntimeError("Requested canvas backend unavailable or lost: " + expected)
    return {key:gpu[key] for key in ("adapter", "backend", "canvas", "deviceType")}


def measure(exe, root, backend, rounds):
    folder = root / backend
    folder.mkdir()
    config = folder / "config"
    config.mkdir()
    src, dst = folder / "input", folder / "output"
    src.mkdir()
    dst.mkdir()
    sample = Image.new("RGB", (6000, 4000), "#adbdc8")
    sample.paste("#c68b59", (0, 0, 3000, 2000))
    sample.save(src / "test.png")
    token = secrets.token_hex(32)
    with socket.socket() as reserve:
        reserve.bind(("127.0.0.1", 0))
        port = reserve.getsockname()[1]
    args = [str(exe), "--new-instance", "--control", str(port),
            "--automation-read-root", str(src), "--automation-write-root", str(dst)]
    if backend == "cpu":
        args.append("--safe-gpu")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("PHOTOCRAFT_")}
    env.update(PHOTOCRAFT_CONFIG_DIR=str(config), PHOTOCRAFT_CONTROL_TOKEN=token)
    begin = time.perf_counter()
    child = subprocess.Popen(args, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        while True:
            if child.poll() is not None or time.perf_counter() - begin > 35:
                raise RuntimeError("Desktop engine did not start")
            try:
                sock = socket.create_connection(("127.0.0.1", port), timeout=1)
                break
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(.1)
        with sock, sock.makefile("rb") as stream:
            sock.settimeout(60)
            def call(method, **params):
                req = secrets.token_hex(8)
                sock.sendall((json.dumps(dict(id=req, method=method, params=params))+"\n").encode())
                reply = json.loads(stream.readline(8*1024*1024))
                if reply["id"] != req or not reply["ok"]:
                    raise RuntimeError(method+" failed: "+str(reply.get("error",""))[:180])
                return reply.get("result")

            def execute(command, **params):
                return call("engine.execute", command=command, params=params)

            call("auth", token=token)
            launch = round((time.perf_counter()-begin)*1000, 1)
            opened, load = elapsed(lambda:call("app.open",path="test.png"))
            if opened["warnings"]:
                raise RuntimeError("Unexpected import warnings")
            speeds = []
            for i in range(rounds):
                color = "#cf7418" if i%2 else "#3877c2"
                x = 11 + i * 250
                def edit():
                    execute("select.rect", x=x, y=31, width=1150, height=1200, antiAlias=False)
                    execute("edit.fill", contents="color", color=color)
                speeds.append(elapsed(edit)[1])
                sample.paste(color, (x, 31, x+1150, 1231))
            saved, export = elapsed(lambda:call("app.save",path="after.png"))
            if saved["warnings"]:
                raise RuntimeError("Unexpected export warnings")
            with Image.open(dst/"after.png") as image:
                actual = image.convert("RGBA")
            if actual.size != sample.size or ImageChops.difference(
                    actual, sample.convert("RGBA")).getbbox(alpha_only=False):
                raise RuntimeError("Export disagrees with expected edit")
            # The desktop command reports the active canvas after the workload.
            # It opens an info dialog, so keep it outside the timed operations.
            device = renderer(execute("help.systemInfo"), backend)
            result = dict(cold_start_ms=launch, open_ms=load, edit_ms=speeds,
                          renderer=device, median_ms=round(median(speeds),2), export_ms=export,
                          peak_mib=peak_working_set(child.pid))
            if result["peak_mib"] is None:
                raise RuntimeError("Peak working set unavailable")
            call("app.quit")
            return result, actual
    finally:
        try:
            child.wait(timeout=4)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def run(exe):
    rounds = 8
    exe = Path(exe).resolve(strict=True)
    with exe.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest() != DESKTOP_SHA:
            raise ValueError("Use the audited Windows desktop executable")
    with tempfile.TemporaryDirectory(prefix="pc-perf-") as tmp:
        cpu, a = measure(exe, Path(tmp), "cpu", rounds)
        gpu, b = measure(exe, Path(tmp), "gpu", rounds)
        error = max(hi for _,hi in ImageChops.difference(a,b).getextrema())
        return dict(cpu=cpu, gpu=gpu, size=a.size, rounds=rounds, export_max_error=error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe")
    opt = parser.parse_args()
    print(json.dumps(run(opt.exe), indent=2))
