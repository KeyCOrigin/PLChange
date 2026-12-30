"""Rebuild the independent pre-edit report from pinned project files."""
from plcbench.ldcheck import compare, passes_example
from plcbench.openplc import FIXTURES, Project
from plcbench.workspace import ROOT, read, sha
from scripts.freeze_openplc import check as check_sources

BASE = ROOT / "evidence/11-projects"


def baseline():
    if check_sources() != read(BASE / "isolation.json"):
        raise ValueError("Unexpected project sources")
    result = {}
    for name, job in read(FIXTURES / "jobs.json").items():
        project = Project(name)
        graph = project.reopen(project.src)
        original, ticket = compare(name, graph, False), compare(name, graph)
        if (not original["passed"] or ticket["passed"]
                or passes_example(name, graph, ticket["counterexample"])):
            raise ValueError(f"Bad initial calibration for {name}")
        result[name] = dict(sha256=sha(graph.render()), inputs=graph.inputs, state=graph.state,
                            retained=graph.retained, rungs=len(graph.plans), job=job,
                            original=original, ticket=ticket)
    return result


if __name__ == "__main__":
    from plcbench.logic import equal

    if not equal(baseline(), read(BASE / "before.json")):
        raise ValueError("Baseline changed")
    print("Verified OpenPLC source hashes and baseline behavior")
