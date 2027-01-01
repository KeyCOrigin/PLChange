"""Exp85b follow-up. Direct complementary questions and isolated state subproblems."""
from ..audit.common import command, grouped, jsonl, read_rows
from ..core.data import ROOT
from .cases import prompts, question, semantics
from .freeze import freeze
from .local import MODELS, YES_SYSTEM
from .score import FIRST, load_scores, summarize, truth

BASE = ROOT / "evidence/85b-readout"
VIEWS = "HSKGMCmc"


def direct(row, view, flip):
    pre, given, _ = question(row, "S" if view in "SKGmc" else "H", False).split("\n")
    question_text = ("Will Q always agree for all common future input sequences?" if flip else
                     "Can Q differ at a future scan end for some common future input sequence?")
    condition = "less than PV" if row["block"] == "CTU" else "greater than 0"
    context = f"{pre}\n{given}\n"
    if view in "HS":
        context += "Copy this state and set h=0 in the copy only. "
    elif view == "K":
        context = (f"{row['block']}, PV={row['PV']}. {given} "
                   f"Future Q can differ exactly when h=1 AND m=0 AND CV is {condition}. "
                   "Otherwise Q always agrees. ")
    elif view == "G":
        from ..audit.blocks import Block
        cv, m, h = Block.from_row(row).run(row["prefix"])
        room = cv < row["PV"] if row["block"] == "CTU" else cv > 0
        context = (f"State: h={h}, m={m}, room={int(room)}. "
                   "Future Q can differ exactly when h=1 AND m=0 AND room=1. Otherwise Q always agrees. ")
    elif view in "Mm":
        question_text = f"After the history, is m equal to {int(flip)}?"
    elif view in "Cc":
        question_text = ("After the history, is CV equal to " + ("PV?" if row["block"] == "CTU" else "0?")
                         if flip else f"After the history, is CV {condition}?")
    else:
        raise ValueError(view)
    return context + question_text + " Answer Yes or No."


def prepare(out):
    data = [dict(r, split="regression") for r in read_rows(FIRST / "plan/cases.jsonl.gz")
            if r["split"] == "prospective"]
    return freeze(out, data, *prompts(data, direct, VIEWS), system=YES_SYSTEM, views=VIEWS)


def target(row, proof, view):
    cv, m, _ = proof["before"]
    if view in "Mm":
        positive = m == 0
    elif view in "Cc":
        positive = cv != (row["PV"] if row["block"] == "CTU" else 0)
    else:
        return proof["label"]
    # In the shared scorer, "risk" encodes a positive answer to the first question.
    return "risk" if positive else "preserved"


def run(out):
    cases = {x["id"]: x for x in read_rows(BASE / "plan/cases.jsonl.gz")}
    refs = {key: truth(r) for key, r in cases.items()}
    summary = {}
    for name in MODELS:
        values = load_scores(BASE, name)
        if set(values) != {(k, v) for k in cases for v in VIEWS}:
            raise ValueError("Missing observations")
        rows = [dict(id=k, view=v, pair=cases[k]["pair"], kind=cases[k]["kind"],
                     label=target(cases[k], refs[k], v), **scores)
                for (k, v), scores in values.items()]
        jsonl(out / f"{name}.jsonl.gz", rows)
        jsonl(out / f"{name}-errors.jsonl.gz", (r for r in rows if
              r["forward"] != r["reverse"] or r["prediction"] != r["label"]))
        summary[name] = {k: summarize(rs) for k, rs in grouped(rows, lambda r: r["view"]).items()}
    return summary


if __name__ == "__main__":
    import sys
    planning = "--plan" in sys.argv
    if planning:
        sys.argv.remove("--plan")
    command(prepare if planning else run, __doc__)
