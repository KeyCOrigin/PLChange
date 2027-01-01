"""Exp84b. Controlled order stress with v1-external parameters, not an industrial holdout."""
from .blocks import Block, solve
from .common import archive, command, grouped, jsonl, scores
from .exp83b import encode
from .exp84a import SPECS
from .order import PV, generate, window_predictions
from .shallow import fit


def train():
    gold = {r["id"]: r["label"] for r in archive("gold/labels")}
    rows = [r for r in archive("data/micro") if r["block"] in ("CTU", "CTD")]
    if set(PV) & {r["PV"] for r in rows}:
        raise ValueError("New PV overlaps v1")
    models = {}
    for block, data in grouped(rows, lambda r: r["block"]).items():
        for subset, batch in (("pooled", data), ("separate", [r for r in data if r["policy"] == "drop_outer"])):
            for code, columns in SPECS.items():
                x = [(encode(r, columns), gold[r["id"]] == "risk") for r in batch]
                models[block, subset + "_" + code] = (fit(x), columns)
    return models


def evaluate(row, models):
    pred, q_pred, q, scanned = window_predictions(row)
    for (block, model), (tree, columns) in models.items():
        if row["block"] == block:
            pred[model] = tree.predict(encode(row, columns))
    ref = solve(row)
    first = Block.from_row(row).replay(ref["before"], ref["after"], ref["witness"])
    if first != ref["earliest"] or pred["full"] != ref["label"]:
        raise ValueError(f"Unexpected counterexample: {row['id']}")
    return dict(id=row["id"], pred=pred, q=q, q_pred=q_pred, reset_window=scanned,
                length=len(row["prefix"]), **ref)


def summarize(pairs, rows):
    batch = [rows[key] for pair in pairs for key in pair["ids"]]
    def hits(field, answer, method):
        return sum(all(rows[i][field][method] == rows[i][answer] for i in p["ids"]) for p in pairs)
    risk = scores(batch)
    for method, result in risk.items():
        result["both"] = hits("pred", "label", method)
    standalone = {m: dict(correct=sum(r["q_pred"][m] == r["q"] for r in batch),
                          both=hits("q_pred", "q", m)) for m in batch[0]["q_pred"]}
    return dict(pairs=len(pairs), cases=len(batch), risk=risk, standalone_q=standalone,
                earliest_max=max(r["earliest"] for r in batch),
                full_scans=sum(r["length"] for r in batch),
                since_reset_scans=sum(r["reset_window"] for r in batch))


def run(out):
    models = train()
    inputs, pairs = {}, []
    for pair, tasks in generate():
        pairs.append(pair)
        inputs.update({t["id"]: t for t in tasks})
    if len(inputs) != 2 * len(pairs):
        raise ValueError("Input reuse")
    # Save the anonymous inputs separately. Neither pair ID, order nor goal is a tree feature.
    jsonl(out / "inputs.jsonl.gz", (inputs[k] for k in sorted(inputs)))
    rows = {k: evaluate(inputs[k], models) for k in sorted(inputs)}
    jsonl(out / "observations.jsonl.gz", rows.values())
    jsonl(out / "pairs.jsonl.gz", pairs)
    for pair in pairs:
        a, b = (rows[k] for k in pair["ids"])
        positives = {"opposite": 1, "both_risk": 2, "both_preserved": 0}[pair["kind"]]
        if (a["label"] == "risk") + (b["label"] == "risk") != positives:
            raise ValueError(f"Unexpected labels in {pair['pair']}")
        if pair["kind"] == "opposite" and a["q"] == b["q"]:
            raise ValueError("Expected distinct end Q in opposite pair")
    jsonl(out / "failures.jsonl.gz", (dict(id=k,
          risk=[m for m, pred in r["pred"].items() if pred != r["label"]],
          standalone_q=[m for m, pred in r["q_pred"].items() if pred != r["q"]])
          for k, r in rows.items() if any(p != r["label"] for p in r["pred"].values())
          or any(p != r["q"] for p in r["q_pred"].values())))
    kinds = grouped(pairs, lambda p: p["kind"])
    stress = kinds["opposite"]
    jsonl(out / "strata.jsonl.gz",
          (dict(key=key, **summarize(group, rows)) for key, group in
           grouped(stress, lambda p: (p["block"], p["pv"], p["tail"])).items()))
    return dict(cohorts={kind: summarize(group, rows) for kind, group in kinds.items()},
                by_tail={t: summarize(group, rows) for t, group in grouped(stress, lambda p: p["tail"]).items()},
                n_inputs=len(inputs), n_pairs=len(pairs), pv=PV)


if __name__ == "__main__":
    command(run, __doc__)
