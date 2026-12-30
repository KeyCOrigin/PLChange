"""All Exp30-37 checks, without a key, weights, network or a writable checkout."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from plcbench.workspace import ROOT, read
from scripts import plchange

EV = ROOT/"evidence"


def replay_nested():
    with TemporaryDirectory() as temp:
        work, export = Path(temp)/"package", Path(temp)/"output"
        plchange.stage(ROOT/"fixtures/holdout/Gearpro17/1.xml", work)
        plchange.make(work, 20, save=True)
        plchange.execute(work, "limit2", live=True)
        plchange.execute(work, "limit2", export=export)
        result = dict(meta=read(work/"manifest.json"), excluded=read(work/"generation.json")["excluded"],
                      edits=read(export/"artifacts.json"), summary=read(export/"summary.json"),
                      traces=[read(x) for x in sorted(export.glob("*/trace.json"))])
        if result != read(EV/"37-review/nested.json"):
            raise ValueError("Nested action regression drift")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    def check(*args):
        print("Checking", *args, flush=True)
        return subprocess.check_output([sys.executable, "-B", "-m", "scripts."+args[0], *args[1:]],
                                       cwd=ROOT, text=True)
    old = json.loads(check("verify_local"))
    print("Upstream", old["reference"]["passed"], "passed,", old["reference"]["replayed"], "replayed")
    print(check("check_portable").strip())
    check("build_feeds")
    for f in ["32-agent", "33-compare/pilot", "33-compare/matched", "33-compare/local", "33-compare/single"]:
        check("agent_xml", "evidence/"+f)
    for module in ["probe_stress", "switch_delay", "failure_rank", "sealed_xml", "recover_xml"]:
        check(module)
    print(check("audit_model_runs").strip())
    replay_nested()
    print("Offline replay passed.")


if __name__ == "__main__":
    main()
