"""Replay recorded Exp10 decisions and observations. No new proof is inferred."""
from pathlib import Path
import argparse

from ..core import equal
from ..core.data import ROOT, dump, read, t2_inputs
from .discover import trace_for
from .experiment import Decisions
from .repair import fix

EXAMPLE = ROOT / "fixtures/agent/p067.json"

FIXTURES = {
    "two-tick-history": dict(I="A", O="X", old="X Y;Y AZ;Z A", new="X M;M AZ;Z A;Y AZ"),
    "two-buffers": dict(I="ABC", O="XY",
                        old="X P;Y Q;P MR;Q NR;M A;N B;R C",
                        new="X P;Y Q;P M;Q N;M AC;N BC;R C"),
    "parity-cache": dict(I="AB", O="X", old="X Mn mN;M A;N B", new="X P;P Ab aB;M A;N B"),
}



def replay(record, job, check=None):
    """Recompute policy output, optionally obtaining fresh validation from an external checker."""
    search, repair = record["discovery"], record["repair"]
    choices = Decisions(record["policy"], recorded=search["decisions"])
    trace, end = trace_for(job, "agent", record["search_budget"], choices)
    if (end != "witness" or not equal(trace, search["trace"])
            or not equal(choices.items, search["decisions"])):
        raise ValueError("Discovery transcript mismatch")
    first = repair["initial"]
    last = trace[-1]
    if (first["prefix"] != last["prefix"] or first["suffix"] != last["suffix"]
            or first["first"] != {"scan": len(last["suffix"]), "outputs": last["observation"]["outputs"]}):
        raise ValueError("Repair starts from a different witness")

    saved = iter(repair["attempts"])

    def recorded_feedback(mapping, histories):
        attempt = next(saved, None)
        if attempt is None or not equal(mapping, attempt["mapping"]):
            raise ValueError("Unexpected mapping for recorded validation")
        return attempt["validation"]

    decisions = Decisions(record["policy"], recorded=repair["decisions"])
    _, attempts, status = fix(job, first, "boolean", record["repair_budget"], decisions,
                              check if check is not None else recorded_feedback)
    if (not equal(attempts, repair["attempts"]) or status != repair["status"]
            or not equal(decisions.items, repair["decisions"])):
        raise ValueError("Repair transcript mismatch")
    return dict(id=record["id"], steps=len(trace), first=first["first"],
                feedback="recorded" if check is None else "external",
                attempts=[a["validation"]["status"] for a in attempts],
                final_mapping=attempts[-1]["mapping"] if attempts else {})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript", nargs="?", type=Path, default=EXAMPLE)
    record = read(parser.parse_args().transcript)
    jobs = {key: job for key, (_, job) in t2_inputs().items()}
    print(dump(replay(record, {**jobs, **FIXTURES}[record["id"]])))


if __name__ == "__main__":
    main()
