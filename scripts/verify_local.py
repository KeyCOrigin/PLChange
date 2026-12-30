"""Rebuild local evidence from a clean checkout, without any inference or downloads."""
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

from plcbench.lab import grade
from plcbench.logic import Analysis
from plcbench.records import verify
from plcbench.runs import replay
from plcbench.workspace import ROOT, archived, create, materials, read
from scripts.pair_decisions import compare
from scripts.check_iterations import check as check_iterations
from scripts.export_openplc import audit as audit_openplc
from scripts.research_report import check as check_transfer
from scripts.reproduce_upstream import check
from scripts.swap_mixer import prepare


def calibrate(job):
    engine = Analysis(job)
    cases = []
    for name, prefix, suffix, verdict, expected in (
        ("recorded", [1], [0] * 6, "risk", "passed"),
        ("other_inputs", [1], [1] * 6, "risk", "passed"),
        ("too_short", [1], [0] * 5, "risk", "partial"),
        ("no_difference", [0], [0] * 6, "risk", "partial"),
        ("wrong_verdict", [1], [0] * 5, "preserved", "failed"),
    ):
        trace = engine.replay(prefix, suffix)
        report = dict(verdict=verdict, evidence=trace if verdict == "risk" else None)
        result = grade(job, report, {"simulate": trace})
        assert result["status"] == expected, (name, result)
        cases.append(dict(case=name, report=report, checks=result))
    return cases


def main():
    if not __debug__:
        raise ValueError("Run verification without -O")
    evidence = ROOT / "evidence"
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                   cwd=ROOT, check=True, stdout=sys.stderr)
    summary = dict(python=platform.python_version(), platform=platform.system(),
                   architecture=platform.machine(), inference=False, tests="passed")
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        check(tmp / "upstream")
        for filename in ("metrics.json", "p067.json", "missed.json"):
            assert read(tmp / "upstream" / filename) == read(evidence / "00-upstream" / filename)
        summary["upstream"] = "matching metrics, missed cases and runtime example"
        reference = tmp / "reference"
        subprocess.run([sys.executable, "-B", "-m", "plcbench", "suite", str(reference)],
                       cwd=ROOT, check=True, stdout=sys.stderr)
        for filename in ("results.jsonl", "summary.json", "config.json"):
            assert (reference / filename).read_bytes() == (evidence / "01-reference" / filename).read_bytes()
        summary["reference"] = read(reference / "summary.json")
        task = create(archived()["2b1b9a723b0d35a5"], tmp / "p067")
        summary["p067"] = replay(tmp / "p067", evidence / "01-reference/p067")
        summary["calibration"] = calibrate(task["job"])
        names = ["02-open", "03-guarded", "04-rotated", "05-words", "05-words-rotated"]
        summary["episodes"] = {name: verify(evidence / name) for name in names}
        pairs = [compare(names[1], names[2]), compare(names[3], names[4])]
        assert pairs == read(evidence / "paired.json")
        summary["paired"] = pairs
        prepare(tmp / "mixer")
        create(materials(tmp / "mixer"), tmp / "mixer-task")
        summary["mixer"] = {p: replay(tmp / "mixer-task", evidence / "06-mixer" / p)
                            for p in ("reference", "agent")}
        summary["iterations"] = check_iterations()
        summary["openplc"] = audit_openplc()
        summary["cross_repo"] = check_transfer()
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
