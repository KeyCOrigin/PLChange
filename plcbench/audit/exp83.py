"""Exp83. Reproduce v1 T2 and measure shallow predictors under parameter holdout."""
from collections import Counter

from ..core.data import ARCHIVE_SHA, t2_inputs
from ..verification.logic import Analysis
from .blocks import Block, solve
from .common import archive, command, delay, grouped, jsonl, scores, transition
from .shallow import BLOCKS, FEATURES, features, fold, holdout


def temporal(gold):
    official = {r["id"]: r["label"] for name in ("single_dev", "single_test") for r in archive(name)}
    sources = {r["id"]: r["group"] for r in archive("data/T2")}
    rows = []
    for key, (split, task) in t2_inputs().items():
        engine = Analysis(task)
        proof = {} if engine.removed else engine.probe()
        answer = "rejected" if engine.removed else "preserved" if proof["closed"] else "risk"
        first = proof["depth"] if answer == "risk" else 0
        pred, open_at = {"constant": "preserved"}, []
        for k in range(1, 7):
            method = f"k{k}"
            if engine.removed:
                pred[method] = "rejected"
                continue
            test = engine.probe(k)
            pred[method] = "risk" if "prefix" in test else "preserved"
            if "prefix" not in test and not test["closed"]:
                open_at.append(k)
        pred["exact"] = answer
        if (pred["k1"] != official[key] or answer != gold[key]["label"]
                or (answer == "risk" and first != gold[key]["earliest"])):
            raise ValueError(f"T2 reference mismatch {key}")
        if answer == "risk" and engine.replay(proof["prefix"], proof["suffix"])["first"]["scan"] != first:
            raise ValueError(f"T2 failed witness {key}")
        rows.append(dict(id=key, split=split, group=sources[key], label=answer, earliest=first,
                         pred=pred, unresolved=open_at, proof=proof or {"removed": engine.removed}))
    if len(rows) != 104 or len(official) != len(rows):
        raise ValueError("Incomplete T2")
    return rows


def micro(rows, gold):
    # Shortest witness and archived witness may differ. Replay both from the same boundary.
    predicted = holdout(rows, {k: r["label"] for k, r in gold.items()})
    records = []
    for row in rows:
        key = row["id"]
        proof = solve(row)
        block = Block.from_row(row)
        expected = gold[key]
        for witness in (proof["witness"], expected["witness"]):
            first = block.replay(proof["before"], proof["after"], witness)
            if (first != proof["earliest"] or first != expected["earliest"]
                    or len(witness) != first or proof["label"] != expected["label"]):
                raise ValueError(f"micro reference mismatch {key}")
        pred = {**predicted.get(key, {}), "E": proof["label"]}
        records.append(dict(id=key, block=row["block"], policy=row["policy"],
                            fold=fold(row) if key in predicted else None,
                            pred=pred, length=len(row["prefix"]), last=row["prefix"][-1], **proof))
    if len(records) != 6483 or len(predicted) != 6479:
        raise ValueError("Incomplete micro")
    return records


def matched(inputs, predictions, method):
    """Opposite labels are used only *after* fitting, never in a feature or fold."""
    by_id = {r["id"]: r for r in predictions}
    groups = grouped(inputs, lambda r: (r["block"],) + features(r, FEATURES[method]))
    pairs, sizes = [], Counter()
    for (block, *_), group in groups.items():
        sizes[len(group)] += 1
        y = grouped(group, lambda r: by_id[r["id"]]["label"])
        positive = sorted(r["id"] for r in y.get("risk", []))
        negative = sorted(r["id"] for r in y.get("preserved", []))
        for a, b in zip(positive, negative):
            both = [m for m, p in by_id[a]["pred"].items()
                    if p == "risk" and by_id[b]["pred"][m] == "preserved"]
            pairs.append(dict(match=method, block=block, risk=a, preserved=b, both=both))
    return pairs, dict(n_groups=len(groups), singleton_groups=sizes[1], min_errors=len(pairs),
                       by_block=dict(Counter(p["block"] for p in pairs)),
                       both={m: sum(m in p["both"] for p in pairs) for m in [*FEATURES, "E"]})


def report(rows):
    return dict(scores=scores(rows), changes={a+b: transition(rows, a, b)
                                             for a, b in zip("ABC", "BCD")})


def run(out):
    gold = {r["id"]: r for r in archive("gold/labels")}
    t2 = temporal(gold)
    data = archive("data/micro")
    all_rows = micro(data, gold)
    eligible = [r for r in all_rows if r["block"] in BLOCKS]
    inputs = [r for r in data if r["block"] in BLOCKS]
    pairs, collisions = [], {}
    for m in "BCD":
        paired, collisions[m] = matched(inputs, eligible, m)
        pairs.extend(paired)
    jsonl(out / "t2.jsonl.gz", t2)
    jsonl(out / "micro.jsonl.gz", all_rows)
    jsonl(out / "pairs.jsonl.gz", pairs)
    failures = []
    for task, items in [("T2", t2), ("micro", eligible)]:
        for r in items:
            wrong = [m for m, p in r["pred"].items() if p != r["label"]]
            if wrong:
                failures.append(dict(id=r["id"], track=task, label=r["label"], wrong=wrong))
    jsonl(out / "failures.jsonl.gz", failures)
    jsonl(out / "folds.jsonl.gz", (dict(fold=name, **report(rs)) for name, rs in
          grouped(eligible, lambda r: r["block"] + "/" + r["fold"]).items()))
    return dict(archive=ARCHIVE_SHA, exact_micro=len(all_rows), matched=collisions,
                t2={s: dict(scores=scores(rs), open_at=dict(Counter(k for r in rs for k in r["unresolved"])),
                            families={g: scores(x)["k1"] for g, x in grouped(rs, lambda r: r["group"]).items()})
                    for s, rs in grouped(t2, lambda r: r["split"]).items()},
                micro=report(eligible),
                by_block={k: report(v) for k, v in grouped(eligible, lambda r: r["block"]).items()},
                by_delay={k: scores(v) for k, v in grouped(eligible, delay).items()})


if __name__ == "__main__":
    command(run, __doc__)
