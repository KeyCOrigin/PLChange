"""A small tool environment. Only visible observations go to the policy."""
from dataclasses import dataclass, field

from .logic import Analysis, equal

VERDICTS = ("risk", "preserved", "rejected")


@dataclass
class Lab:
    engine: Analysis
    observations: dict = field(default_factory=dict)
    report: dict | None = None

    def step(self, tool, args):
        if self.report is not None:
            raise ValueError("Already submitted")
        a = self.engine
        log = self.observations
        if tool == "diff" and not args:
            result = dict(removed=a.removed, added=a.added)
        elif tool == "cold" and not args:
            result = dict(equal_from_zero=True, reachable_pairs=len(a.starts))
        elif tool == "search" and set(args) == {"depth"}:
            d = args["depth"]
            if type(d) is not int or not 1 <= d <= 256 or "cold" not in log:
                raise ValueError("Check cold start and use depth 1..256")
            result = a.probe(d)
        elif tool == "simulate" and set(args) == {"prefix", "suffix"}:
            result = a.replay(**args)
        elif tool == "submit" and set(args) == {"verdict"} and args["verdict"] in VERDICTS:
            verdict = args["verdict"]
            evidence = {"risk": log.get("simulate"), "preserved": log.get("search"),
                        "rejected": ({"removed": log["diff"]["removed"]} if "diff" in log else None)}
            self.report = dict(verdict=verdict, evidence=evidence[verdict])
            return {"artifact": "report.json"}
        else:
            raise ValueError(f"Unsupported call: {tool}")
        log[tool] = result
        return result


def options(log):
    """Action parameters are bound to observations, never to benchmark labels."""
    actions = {}
    if "diff" not in log:
        actions["Inspect changed internal variables"] = ("diff", {})
    if "cold" not in log:
        actions["Check both versions from initial state"] = ("cold", {})
    search = log.get("search", {})
    if "cold" in log and "diff" in log and not log["diff"]["removed"]:
        if "prefix" in search:
            if "simulate" not in log:
                args = {k: search[k] for k in ("prefix", "suffix")}
                actions["Simulate the candidate and collect output evidence"] = ("simulate", args)
        elif not search.get("closed"):
            for step in (1, 3):
                depth = search.get("depth", 0) + step
                if depth <= 256:
                    actions[f"Search to depth {depth}"] = ("search", {"depth": depth})
    for verdict in VERDICTS:
        actions["Submit " + verdict] = ("submit", {"verdict": verdict})
    return actions


def reference(job, log, budget):
    if "diff" not in log:
        return "diff", {}, None
    if log["diff"]["removed"]:
        return "submit", {"verdict": "rejected"}, None
    if "cold" not in log:
        return "cold", {}, None
    p = log.get("search", {})
    if p.get("closed"):
        return "submit", {"verdict": "preserved"}, None
    if "prefix" not in p:
        return "search", {"depth": p.get("depth", 0) + 1}, None
    if "simulate" not in log:
        return "simulate", {k: p[k] for k in ("prefix", "suffix")}, None
    return "submit", {"verdict": "risk"}, None


def grade(job, report, observations):
    checks = Analysis(job).score(report)
    name = report.get("verdict")
    log = observations
    if name == "risk":
        supported = "simulate" in log and equal(log["simulate"], report.get("evidence"))
    elif name == "preserved":
        supported = "search" in log and equal(log["search"], report.get("evidence"))
    else:
        supported = (name == "rejected" and "diff" in log and
                     equal({"removed": log["diff"]["removed"]}, report.get("evidence")))
    # A lucky label without proof is partial credit only.
    checks["supported"] = supported and checks["evidence"] and checks["verdict"]
    checks["points"] = sum(int(checks[k]) for k in ("verdict", "evidence", "supported"))
    checks["status"] = ("passed" if checks["points"] == 3 else
                        "partial" if checks["points"] else "failed")
    return checks
