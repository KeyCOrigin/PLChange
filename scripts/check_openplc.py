"""Rebuild the independent pre-edit report from pinned project files."""
from plcbench.ldagent import verify
from plcbench.logic import equal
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


def runs():
    """Freeze groups, budgets and policies independently of the experiment logs."""
    for kind in ("model", "first"):
        yield f"12-serial/{kind}", "serial", "development", 8, kind
    for label, mode, kind in (("first", "history", "first"), ("letters", "history", "model"),
                               ("ranked", "ranked", "model")):
        yield f"13-feedback/{label}", mode, "development", 8, kind
    for label, mode, kind in (("first", "history", "first"), ("ranked", "ranked", "model")):
        for suffix, budget in (("", 8), ("-extended", 19)):
            yield f"14-transfer/{label}{suffix}", mode, "transfer", budget, kind
    for folder, mode in (("15-retain", "retain"), ("16-probe", "probe")):
        for split in ("transfer", "development"):
            for kind in ("first", "model"):
                yield f"{folder}/{split}-{kind}", mode, split, 8, kind


def collect():
    if not equal(baseline(), read(BASE / "before.json")):
        raise ValueError("Baseline changed")
    versions = {}
    index = {}
    results = {}
    for path, mode, split, budget, kind in runs():
        folder = ROOT / "evidence" / path
        c = read(folder / "config.json")
        if (c["mode"], c["split"], c["budget"], c["policy"]["kind"]) != (mode, split, budget, kind):
            raise ValueError(f"Unexpected trial parameters in {path}")
        snapshots = {}
        results[path] = verify(folder, snapshots)
        for name, (_, graphs) in snapshots.items():
            for i, graph in enumerate(graphs):
                digest = sha(graph.render())
                versions.setdefault(digest, (name, graph))
                index[f"{path}/{name}/{i:02d}"] = digest
        if path.endswith("-extended"):
            for item in (folder.with_name(folder.name.removesuffix("-extended")) / "conveyor").iterdir():
                if item.read_bytes() != (folder / "conveyor" / item.name).read_bytes():
                    raise ValueError("Eight-step prefix differs")
    return results, index, versions


if __name__ == "__main__":
    data, rounds, candidates = collect()
    print(f"Verified {len(data)} runs, {len(rounds)} snapshots, {len(candidates)} unique LD files")
