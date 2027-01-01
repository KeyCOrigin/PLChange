"""Check the fresh Exp95 histories, state tables and intervention words on compiled instances."""
from ..audit.common import command, grouped, jsonl, read_rows
from ..core.data import write
from ..probes.collab_plan import BASE
from .capture import build, discover
from .graph import config


def run(out):
    cases = read_rows(BASE / "plan/cases.jsonl.gz")
    with build() as (rt, meta):
        graphs = [discover(rt, key, ("drop_outer",)) for key in grouped(cases, config)]
        traces = []
        for r in cases:
            profile = config(r)
            trace = rt.trace(profile, r["prefix"], r["policy"], r["word"])
            states = []
            p = rt.cold(profile)
            for step, u in enumerate(r["prefix"]):
                q = rt.scan(p, u, step)
                states.append([*rt.state(p), q])
            traces.append(dict(id=r["id"], table=states, **trace))
        write(out / "toolchain.json", meta)
        jsonl(out / "graphs.jsonl.gz", graphs)
        jsonl(out / "traces.jsonl.gz", traces)
    return dict(profiles=len(graphs), histories=len(traces))


if __name__ == "__main__":
    command(run, __doc__)
