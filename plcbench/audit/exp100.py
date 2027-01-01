"""First-pass coverage and trace comparisons for every frozen repository."""
from collections import Counter
from ..core.data import read, sha, dump
from ..native.networks import networks
from ..networks.intake import BENCH, select
from ..networks.sim import probes, simulate, difference
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native


def execute(nets, base, generator):
    check_native(base)
    native = read_rows(base / "runs.jsonl.gz")
    table = {(r["key"], r["probe"]): r["paths"] for r in native}
    if len(table) != len(native):
        raise ValueError("Duplicate native trace")
    failed = read(base / "summary.json")["failed"]
    for k, net in sorted(nets.items()):
        if sha(dump(net).encode())[:20] != k:
            raise ValueError("Structure changed")
        if k in failed:
            continue
        for job in generator(net):
            paths = table.pop((k, job["probe"]))
            replay = [simulate(net, job["signals"], job["times"], job["cut"], m) for m in range(3)]
            first = [difference(paths[0], paths[m], job["cut"]) for m in (1, 2)]
            yield dict(job, key=k, paths=paths, equal=paths == replay, first=first,
                       mismatched=replay if replay != paths else None)
    if table:
        raise ValueError("Unused trace")


def stats(rows):
    return dict(probes=len(rows), disagreements=sum(not r["equal"] for r in rows),
                upstream=sum(bool(r["first"][0]) for r in rows),
                downstream=sum(bool(r["first"][1]) for r in rows),
                active=sum(any(r["first"]) for r in rows))


def run(out):
    check_native(BENCH / "extraction")
    inventory, nets = networks()
    results = list(execute(nets, BENCH / "capture", probes))
    by_net = {k: stats(rs) for k, rs in grouped(results, lambda r: r["key"]).items()}
    coverage = []
    for row, source in zip(inventory, select(), strict=True):
        keys = [m["key"] for m in row["matches"]]
        checked = [key for key in keys if key in by_net and not by_net[key]["disagreements"]]
        active = [key for key in checked if by_net[key]["active"]]
        coverage.append(dict(repo=source["repo"], link=source["link"], blob=row["blob"],
                             status=row["status"], keys=keys, checked=checked, active=active))
    jsonl(out / "coverage.jsonl.gz", coverage)
    jsonl(out / "results.jsonl.gz", results)
    jsonl(out / "rejected.jsonl.gz", (r for r in coverage if not r["checked"]))
    jsonl(out / "failures.jsonl.gz", (r for r in results if not r["equal"] or any(r["first"])))
    def repositories(key):
        return len({r["repo"].lower() for r in coverage if r.get(key)})
    return dict(files=dict(Counter(r["status"] for r in coverage)), total_repos=repositories("repo"),
                extracted_repos=repositories("keys"), checked_repos=repositories("checked"),
                active_repos=repositories("active"), structures=len(nets), compiled=len(by_net),
                active_networks=sum(bool(r["active"]) for r in by_net.values()), counts=stats(results),
                network=by_net)


if __name__ == "__main__":
    command(run, __doc__)
