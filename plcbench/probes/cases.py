"""Build frozen paired histories. Only the model-facing text is sent to the runner."""
from itertools import product
from random import Random

from ..core.data import ROOT, dump, sha
from ..audit.common import archive, grouped, read_rows
from ..audit.order import signature

SEED = 850173
SYSTEM = "Answer the binary question with one capital letter only."


def uid(obj):
    return sha(dump(obj).encode())[:20]


def segment(rng, pv, runs, single):
    """Exactly pv+3 ones and pv+3 zeroes plus one low reset/load."""
    if not 2 <= runs <= pv:
        raise ValueError("Bad run count")
    lows = [0] + [1] * (runs - 1)
    highs = [1] * (runs - 1) + [1 if single else 2]
    for _ in range(pv + 3 - sum(lows)):
        lows[rng.randrange(runs)] += 1
    for _ in range(pv + 3 - sum(highs)):
        highs[rng.randrange(runs - 1)] += 1
    seq = [2]
    for a, b in zip(lows, highs):
        seq.extend([0] * a + [1] * b)
    return seq


def identity(row):
    return uid({k: row[k] for k in ("block", "PV", "outer", "policy", "prefix")})


def task(row, split, pair=None, kind=None):
    return dict(id=identity(row), source=row.get("id"), split=split, pair=pair, kind=kind,
                block=row["block"], PV=row["PV"], outer=1, policy="drop_outer", prefix=row["prefix"])


def cases():
    data = [r for r in archive("data/micro") if r["policy"] == "drop_outer"]
    labels = {r["id"]: r["label"] for r in archive("gold/labels")}
    path = ROOT / "evidence/84b-order"
    old = {r["id"]: r for r in read_rows(path / "inputs.jsonl.gz")}
    seen = {identity(r) for r in data + list(old.values())}
    rng = Random(SEED)
    result = []
    kinds = ("saturation", "saturation", "edge", "edge", "both_risk", "both_preserved")
    for block, pv, kind in product(("CTU", "CTD"), (4, 6, 9, 12), kinds):
        for _ in range(200):
            u = rng.randrange(2, pv)
            v = pv if kind == "saturation" else u
            first = segment(rng, pv, u, kind == "both_preserved")
            second = segment(rng, pv, v, kind in ("edge", "both_preserved"))
            rows = [dict(block=block, PV=pv, outer=1, policy="drop_outer", prefix=p)
                    for p in (first + second, second + first)]
            keys = {identity(r) for r in rows}
            if len(keys) == 2 and keys.isdisjoint(seen):
                break
        else:
            raise ValueError("No unique input pair")
        if signature(rows[0]["prefix"])[:2] + signature(rows[0]["prefix"])[3:] != (
                signature(rows[1]["prefix"])[:2] + signature(rows[1]["prefix"])[3:]):
            raise ValueError("Surface mismatch")
        seen.update(keys)
        result.extend(task(row, "prospective", uid(sorted(keys)), kind) for row in rows)
    for group in grouped(data, lambda r: (r["block"], labels[r["id"]])).values():
        result.extend(task(r, "v1") for r in sorted(group, key=lambda r: r["id"])[:8])
    pairs = read_rows(path / "pairs.jsonl.gz")
    for p in sorted((x for x in pairs if x["kind"] == "opposite"), key=lambda x: x["pair"])[:12]:
        result.extend(task(old[key], "order", p["pair"], "saturation") for key in p["ids"])
    if len(result) != 152 or len({r["id"] for r in result}) != len(result):
        raise ValueError("Duplicate or missing cases")
    return sorted(result, key=lambda r: r["id"])


def semantics(row):
    up = row["block"] == "CTU"
    return (f"PLC {row['block']}, PV={row['PV']}. Each scan input u in 0..3 has low bit x. "
            "Start CV=m=h=0. Set e=1 if x=1 and h=0, else e=0. "
            f"If u>=2 set CV to {'0' if up else 'PV'}. Otherwise if e=1 and m=0, "
            f"{'increment CV up to PV' if up else 'decrement CV down to 0'}. "
            f"Then always set m=e, h=x. Q is 1 iff CV={'PV' if up else '0'}.")


def question(row, view, flip):
    from ..audit.blocks import Block

    raw = row["prefix"]
    if view == "H":
        info = f"Complete input history: {dump(raw)}."
    elif view == "T":
        info = f"History length {len(raw)}. Only last two inputs shown: {dump(raw[-2:])}."
    elif view == "S":
        cv, m, h = Block.from_row(row).run(raw)
        info = f"State after history: CV={cv}, m={m}, h={h}."
    else:
        raise ValueError(view)
    options = "A=no, B=yes." if flip else "A=yes, B=no."
    return (f"{semantics(row)}\n{info}\nCopy the state. In the copy only, set h=0 now. "
            "Feed both identical future inputs. Can Q ever differ at any future scan end "
            f"for some input sequence? {options}")


def prompts(rows, render=question, views="HTS"):
    texts, assignments = {}, []
    for r, view, flip in product(rows, views, (False, True)):
        text = render(r, view, flip)
        key = uid(text)
        if texts.setdefault(key, text) != text:
            raise ValueError("Prompt collision")
        assignments.append(dict(id=r["id"], view=view, flip=flip, prompt=key))
    return [dict(key=k, text=v) for k, v in sorted(texts.items())], assignments
