"""Consolidate frozen and post-failure results without pooling the two cohorts."""
import argparse
from zipfile import ZipFile
from plcbench.logic import equal
from plcbench.workspace import ROOT, read, sha, write
from scripts import audit_transfer, interaction, order_stress

DEST = ROOT/"evidence/29-review"


def check(create=False):
    early = audit_transfer.audit()
    prior = order_stress.check()
    results = interaction.check()
    native = read(ROOT/"evidence/26-native/summary.json")["files"]
    conditions = [("regression", k, interaction.RESULTS/k, v["results"]) for k, v in results.items()]
    ledger, counts = audit_transfer.ledger(conditions, native)
    packages = results["paired"]["results"]["joint"]
    with ZipFile(audit_transfer.DELIVERY/"regression.zip") as z:
        for task, s in packages.items():
            if not s["artifact"] or sha(z.read(task+"/project/pous/programs/main.ld")) != s["artifact"]:
                raise ValueError("Final package differs from the paired regression")
    summaries = {}
    for _, change, _, arms in conditions:
        data = results[change]
        summaries[change] = dict(arms={k:audit_transfer.totals(v) for k, v in arms.items()},
                                 reverse=data["reverse"], random=data["random"])
    report = dict(blind=early["blind"], regression={**early["regression"], **summaries},
                  balanced_order=prior, native=early["native"], artifacts=early["files"],
                  experiment_totals={k:early["all_runs"][k]+counts[k] for k in counts},
                  additional_runs=counts)
    if create:
        DEST.mkdir(parents=True, exist_ok=False)
        write(DEST/"report.json", report)
        (DEST/"additional.csv").write_bytes(ledger)
    if not equal(report, read(DEST/"report.json")) or (DEST/"additional.csv").read_bytes() != ledger:
        raise ValueError("Incorrect combined experiment report")
    return dict(blind=report["blind"]["model"], regression=summaries["paired"]["arms"]["joint"],
                totals=report["experiment_totals"], native=early["native"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    print(check(parser.parse_args().create))
