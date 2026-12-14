"""Local synthetic PhotoCraft CPU benchmark (no model calls or user inputs)."""
import argparse
import ctypes
import json
import os
import tempfile
from statistics import median
from time import perf_counter

from PIL import Image

from engine import Session, pixels


def elapsed(fn):
    t = perf_counter()
    result = fn()
    return result, round(1000*(perf_counter() - t), 1)


def peak_working_set(pid):
    if os.name != "nt":
        return None
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak_ws", "ws", "peak_paged", "paged",
                                           "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    p = ctypes.WinDLL("psapi", use_last_error=True)
    k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.OpenProcess.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    p.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    handle = k.OpenProcess(0x1000 | 0x10, False, pid)
    if not handle:
        return None
    try:
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if p.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return round(counters.peak_ws / (1024*1024), 1)
    finally:
        k.CloseHandle(handle)


def run(cli, size, rounds):
    with tempfile.TemporaryDirectory(prefix="pc-bench-") as folder:
        engine, launch = elapsed(lambda: Session(cli, folder, "serve"))
        with engine:
            sample = Image.new("RGB", size, "#adbdc8")
            sample.paste("#c68b59", (0, 0, size[0]//2, size[1]//2))
            sample.save(engine.src/"synthetic.png")
            _, loaded = elapsed(lambda: engine.call("doc.open", path="synthetic.png"))
            edit_ms, png_ms, decode_ms = [], [], []
            side = 0 if max(size) <= 1536 else 1536
            for i in range(rounds):
                def edit():
                    engine.execute("select.rect", x=11+i*5, y=31, width=115, height=120)
                    engine.execute("edit.fill", contents="color", color="#cf7418" if i % 2 else "#3877c2")
                _, t = elapsed(edit)
                edit_ms.append(t)
                block, t = elapsed(lambda: engine.render(side))
                png_ms.append(t)
                picture, t = elapsed(lambda: pixels(block))
                decode_ms.append(t)
                assert (max(picture.size) == (side or max(size))) and picture.mode == "RGBA"
            _, export = elapsed(lambda: engine.call("doc.save", path="benchmark-flat.png"))
            with Image.open(engine.dst/"benchmark-flat.png") as full:
                assert full.size == size
            return dict(document=size, render=picture.size, sample_count=rounds,
                        cold_start_ms=launch, open_ms=loaded, full_png_ms=export,
                        edit_ms=edit_ms, edit_median_ms=median(edit_ms), render_rpc_ms=png_ms,
                        render_rpc_median_ms=median(png_ms), decoded_png_ms=decode_ms,
                        engine_peak_working_set_mib=peak_working_set(engine.proc.pid))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli")
    parser.add_argument("--rounds", type=int, default=5)
    arg = parser.parse_args()
    if not 1 <= arg.rounds <= 16:
        parser.error("rounds must be 1-16")
    print(json.dumps([run(arg.cli, size, arg.rounds) for size in [(512,384),(6000,4000)]],indent=2))
