"""Persist tool events and replay from a freshly restored task, without an LLM."""
import json
import platform
import tempfile
from pathlib import Path

from . import VERSION
from .lab import Lab, grade
from .logic import Analysis, equal
from .workspace import dump, read, reset, sha, write

ARTIFACTS = ("run.json", "trace.jsonl", "report.json", "score.json")


def hashes(out):
    return {name: sha((out / name).read_bytes()) for name in ARTIFACTS}


def execute(package, out, policy, config, budget=12):
    if type(budget) is not int or not 1 <= budget <= 64:
        raise ValueError("Invalid budget")
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        task = reset(package, work)
        job = task["job"]
        header = dict(environment=VERSION, task=task["version"], id=task["source"]["id"],
                      python=platform.python_version(), budget=budget, attempt=1, policy=config)
        write(out / "run.json", header)
        lab = Lab(Analysis(job))
        with (out / "trace.jsonl").open("x", encoding="utf-8") as stream:
            for index in range(1, budget + 1):
                tool, args, decision = policy(job, lab.observations, budget - index + 1)
                result = lab.step(tool, args)
                row = dict(step=index, tool=tool, args=args, result=result, decision=decision)
                print(dump(row), file=stream, flush=True)
                if lab.report is not None:
                    break
        write(work / "report.json", lab.report or {})
        (out / "report.json").write_bytes((work / "report.json").read_bytes())
        score = grade(job, read(out / "report.json"), lab.observations)
        score["steps"] = index
        score["termination"] = "submitted" if lab.report else "budget"
        write(out / "score.json", score)
        write(out / "hashes.json", hashes(out))
    return replay(package, out)


def replay(package, out):
    if hashes(out) != read(out / "hashes.json"):
        raise ValueError("Run files changed")
    header = read(out / "run.json")
    trace = (out / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    with tempfile.TemporaryDirectory() as d:
        task = reset(package, Path(d))
        if (header["task"] != task["version"] or header["id"] != task["source"]["id"]
                or header["environment"] != VERSION):
            raise ValueError("Task or environment version changed")
        budget = header["budget"]
        if type(budget) is not int or not 1 <= len(trace) <= budget <= 64:
            raise ValueError("Budget mismatch")
        job = task["job"]
        lab = Lab(Analysis(job))
        for i, line in enumerate(trace, 1):
            event = json.loads(line)
            if type(event["step"]) is not int or event["step"] != i:
                raise ValueError("Nonconsecutive trace")
            if header["policy"]["kind"] == "model":
                from .model import verify_decision
                verify_decision(job, lab.observations, budget - i + 1, header["policy"], event)
            elif header["policy"]["kind"] == "reference":
                from .lab import reference
                expected = reference(job, lab.observations, budget - i + 1)
                if not equal(expected, [event["tool"], event["args"], event["decision"]]):
                    raise ValueError("Reference action mismatch")
            else:
                raise ValueError("Unknown policy")
            result = lab.step(event["tool"], event["args"])
            if not equal(result, event["result"]):
                raise ValueError(f"Observation mismatch at step {i}")
        if lab.report is None and len(trace) < budget:
            raise ValueError("Truncated run")
        if not equal(lab.report or {}, read(out / "report.json")):
            raise ValueError("Artifact not produced by this trace")
        score = grade(job, lab.report or {}, lab.observations)
        score.update(steps=len(trace), termination="submitted" if lab.report else "budget")
        if not equal(score, read(out / "score.json")):
            raise ValueError("Score mismatch")
        return score
