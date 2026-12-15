"""Local acceptance runner. Never send photos, absolute paths, images or traces to a service."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import unittest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli",type=Path)
    parser.add_argument("--approved-raw",type=Path)
    parser.add_argument("--approved-jpeg",type=Path)
    parser.add_argument("--soak",action="store_true")
    parser.add_argument("--desktop-exe",type=Path,
                        help="Run two synthetic desktop instances to compare CPU and GPU canvas modes")
    opt = parser.parse_args()
    root = Path(__file__).resolve().parent
    os.environ["PHOTOCRAFT_CLI"] = str(opt.cli.resolve(strict=True))
    for key,value in (("RAW",opt.approved_raw),("JPEG",opt.approved_jpeg)):
        name = "PHOTOCRAFT_APPROVED_"+key
        os.environ.pop(name,None)
        if value:
            os.environ[name] = str(value.resolve(strict=True))
    os.chdir(root)
    out = root/"local"/("accept-"+secrets.token_hex(8))
    out.mkdir(parents=True)
    results = {"desktop":"manual","clean_host":"manual","gpu":"unverified"}
    def save():
        temp = out/"report.tmp"
        temp.write_text(json.dumps(results,indent=2),encoding="utf8")
        temp.replace(out/"report.json")
    def run(key,script,*args):
        with (out/(key+".log")).open("xb") as log:
            status = subprocess.run([sys.executable,"-B",script,*args],stdout=log,
                                    stderr=subprocess.STDOUT,check=False).returncode
        results[key] = status
        save()
        return status
    print("Local report:",out,flush=True)
    if run("audit","audit.py",os.environ["PHOTOCRAFT_CLI"]):
        return 1
    os.environ["PHOTOCRAFT_AUDIT"] = str(root/"local"/"catalog.json")
    inventory = run("inventory","test_inventory.py")
    suite = unittest.defaultTestLoader.discover(str(root))
    with (out/"tests.log").open("x",encoding="utf8") as stream:
        result = unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    results.update(total=result.testsRun,failed=[t.id() for t,_ in result.failures+result.errors],
                   skipped=[t.id() for t,_ in result.skipped],unexpected_success=[t.id() for t in result.unexpectedSuccesses])
    save()
    soak = run("soak","soak.py",os.environ["PHOTOCRAFT_CLI"]) if opt.soak else 0
    desktop = 0
    if opt.desktop_exe:
        desktop = run("desktop_bench","desktop_bench.py",str(opt.desktop_exe.resolve(strict=True)))
        results["gpu"] = "failed" if desktop else "desktop canvas and export checked"
        save()
    if inventory or soak or desktop or not result.wasSuccessful():
        return 1
    return 2 if result.skipped or not opt.soak else 0


if __name__=="__main__":
    raise SystemExit(main())
