"""Bounded Windows soak and GPU engine telemetry. No model calls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import tempfile
import unittest

from bench import elapsed, peak_working_set, run
from engine import Session
from probe import sample


def gpu(pid):
    if os.name!="nt":
        return {"status":"unsupported platform"}
    # Windows GPU performance counters, filtered to the native engine PID.
    query = """
    $ErrorActionPreference='Stop'
    $samples = foreach ($j in 1..6) {
        $g = Get-CimInstance -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine |
            Where-Object { $_.Name -like 'pid_PIDVALUE_*' }
        foreach ($e in $g) { [double]$e.UtilizationPercentage }
        Start-Sleep -Milliseconds 600
    }
    if ($null -ne $samples) { ($samples | Measure-Object -Maximum).Maximum }
    """.replace("PIDVALUE",str(pid))
    try:
        result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",query],
                                capture_output=True,timeout=30,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.stdout.strip():
            return {"status":"measured","peak_single_engine_percent":float(result.stdout)}
    except (OSError,ValueError,subprocess.SubprocessError):
        return {"status":"counter unavailable"}
    return {"status":"no GPU counter for this PID"}


def soak(cli,n):
    with tempfile.TemporaryDirectory() as root, Session(cli,root,"serve") as s, ThreadPoolExecutor(1) as pool:
        src = sample(s.src/"test.png")
        s.call("doc.open",path="test.png")
        stats = pool.submit(gpu,s.proc.pid)
        times = []
        baseline = s.call("doc.inspect")["history"]
        def cycle():
            s.execute("select.rect",x=10,y=10,width=128,height=128,antiAlias=False)
            s.execute("edit.fill",contents="color",color="#848284")
            s.render()
            state = s.call("doc.inspect")
            for _ in range(4):
                if state["history"]==baseline:
                    break
                if not state["canUndo"]:
                    raise RuntimeError("Undo unavailable")
                s.execute("edit.undo")
                state = s.call("doc.inspect")
            if state["history"]!=baseline:
                raise RuntimeError("Undo history mismatch")
            from engine import pixels
            if pixels(s.render()).tobytes()!=src.tobytes() or s.call("doc.inspect")["hasSelection"]:
                raise RuntimeError("Restoration mismatch")
        for i in range(n):
            times.append(elapsed(cycle)[1])
        return dict(cycles=n,p95_ms=sorted(times)[(n*95+99)//100-1],max_ms=max(times),
                    peak_mib=peak_working_set(s.proc.pid),gpu=stats.result())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli")
    parser.add_argument("--cycles",type=int,default=200)
    opt = parser.parse_args()
    if not 10<=opt.cycles<=1000:
        parser.error("Use 10..1000 cycles")
    os.environ["PHOTOCRAFT_CLI"] = opt.cli
    from test_transport import Wire
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(Wire)
    result = unittest.TextTestRunner().run(tests)
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit("Transport checks incomplete. Set PHOTOCRAFT_CLI before launch.")
    print(json.dumps(dict(cpu_reference=run(opt.cli,(6000,4000),8),soak=soak(opt.cli,opt.cycles),
                          transport_tests=result.testsRun),indent=2))
