"""Offline audit and release for the frozen cross-repo experiment and subsequent regressions."""
import argparse
from collections import Counter
import csv
from io import StringIO
from pathlib import Path

from plcbench.logic import equal
from plcbench.openplc import LD
from plcbench.transfer import DATA, Trial
from plcbench.workspace import ROOT, dump, read, sha, write
from scripts import holdout, native_transfer, ranker_study, recheck, refit, site_probe
from scripts.export_openplc import archive

EVIDENCE = ROOT / "evidence"
DELIVERY = EVIDENCE / "27-results"


def ledger(groups, versions):
    buf = StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["cohort", "experiment", "arm", "task", "record", "step", "parent", "actions",
                  "passed", "known_all_pass", "states", "transitions", "mismatches", "cause", "ld_sha256"])
    count = Counter()
    for cohort, experiment, base, results in groups:
        for arm, tasks in results.items():
            for task, info in tasks.items():
                for i in range(info["edits"]+1):
                    path = base / arm / task / f"{i:02d}.json"
                    row = read(path)
                    if row["sha256"] not in versions:
                        raise ValueError("Not covered by native validation: "+str(path))
                    if i == 0:
                        continue
                    actions = row["actions"] if "actions" in row else [row["action"]]
                    result = row["result"]
                    count["edits"] += 1
                    count["failures"] += not result["passed"]
                    out.writerow([cohort, experiment, arm, task, path.relative_to(EVIDENCE).as_posix(),
                                  i, row["base"], dump(actions), result["passed"], all(row["regressions"]),
                                  result["states"], result["transitions"], result["mismatches"],
                                  dump(result["counterexample"]), row["sha256"]])
    return buf.getvalue().encode(), dict(count)


def bundle(source, summary, versions, target, create, failed):
    contents = {}
    for task, info in summary.items():
        if (info["artifact"] is None) != failed:
            continue
        project = Trial(task)
        step = info["edits"]
        log = source / task / f"{step:02d}.json"
        row = read(log)
        digest = row["sha256"]
        group, graph = versions[digest]
        if (group != project.group or sha(graph.render()) != digest or row["result"]["passed"] == failed
                or not failed and info["artifact"] != digest):
            raise ValueError("Package outcome mismatch")
        contents[task+"/LICENSE"] = (project.src.parent/"LICENSE").read_bytes()
        contents[task+"/validation.json"] = (dump(dict(task=task, job=project.job, step=step,
            digest=digest, record=log.relative_to(EVIDENCE).as_posix(), validation=row["result"]))+"\n").encode()
        contents[task+"/change.patch"] = log.with_suffix(".patch").read_bytes()
        for path in project.files:
            contents[task+"/project/"+path.as_posix()] = (graph.render() if path == LD else
                                                          (project.src/path).read_bytes())
    archive(target, contents, create)
    return sha(target.read_bytes())


def totals(data):
    return dict(tasks=len(data), passed=sum(x["status"] == "verified" for x in data.values()),
                failed=[k for k in sorted(data) if not data[k]["artifact"]],
                **{key:sum(x.get(key, 0) for x in data.values()) for key in
                   ("edits", "failures", "calls", "tokens", "preview_tests", "validation_transitions")})


def audit(dest=DELIVERY, create=False):
    blind = holdout.verify()
    extra = recheck.check()
    feedback = refit.check()
    balanced = refit.check(EVIDENCE/"24-balanced", balance=True)
    index, versions = native_transfer.inventory()
    native = native_transfer.check(index, versions)
    sites = site_probe.experiment()
    training = ranker_study.study()
    groups = [("blind", "locked", holdout.FIRST, blind)]
    groups += [("regression", k, recheck.BASE/k, v) for k, v in extra.items()]
    groups += [("regression", "refit", refit.RESULTS, feedback),
               ("regression", "balanced", EVIDENCE/"24-balanced", balanced)]
    if create:
        dest.mkdir(parents=True, exist_ok=False)
    events, counts = ledger(groups, versions)
    if create:
        (dest/"events.csv").write_bytes(events)
    if (dest/"events.csv").read_bytes() != events:
        raise ValueError("Trial ledger changed")
    packs = dict(blind_failures=bundle(holdout.FIRST/"model", blind["model"], versions,
                                       dest/"blind-failures.zip", create, True),
                 regression=bundle(EVIDENCE/"24-balanced/joint", balanced["joint"], versions,
                                   dest/"regression.zip", create, False))
    summary = dict(blind={k:totals(v) for k, v in blind.items()},
                   regression={exp:{k:totals(v) for k, v in results.items()}
                               for _, exp, _, results in groups[1:]}, all_runs=counts,
                   files=packs, native=native, location=sites, training_reference=training["raw_margin"])
    if create:
        write(dest/"report.json", summary)
    elif not equal(summary, read(dest/"report.json")):
        raise ValueError("Incorrect transfer summary")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", type=Path)
    args = parser.parse_args()
    report = audit(args.create or DELIVERY, args.create is not None)
    print(dump({k:report[k] for k in ("blind", "all_runs", "native")}))
