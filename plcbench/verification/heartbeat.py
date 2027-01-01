"""Offline Exp121b demo. Each report is eight digits Q0 + 2*Q1 + 4*Q2."""
import argparse

from ..audit.common import read_rows
from ..audit.exp97 import check_native
from ..audit.exp121b import BASE
from ..core.data import dump


def action(tag):
    period, *signals = map(int, tag.split("."))
    return dict(period_ms=period, signals=signals, cut=8)


def decide(readings, grid="dense"):
    if len(readings) > 2 or any(len(x) != 8 or set(x)-set("01234567") for x in readings):
        raise ValueError("Expected up to two eight-digit reports in 0..7")
    check_native(BASE)
    table, = [r for r in read_rows(BASE/"controllers.jsonl.gz") if r["grid"] == grid]
    if not readings:
        return dict(status="request", action=action(table["first"]), candidates=[0, 1, 2])
    option = table["responses"].get(readings[0])
    if option is None:
        return dict(status="inconsistent")
    if "stage" in option:
        if len(readings) > 1:
            raise ValueError("The first observation already determined the stage")
        stage = option["stage"]
    elif len(readings) == 1:
        return dict(status="request", action=action(option["next"]), candidates=option["candidates"])
    elif readings[1] in option["answers"]:
        stage = option["answers"][readings[1]]
    else:
        return dict(status="inconsistent")
    return dict(status="identified", stage=stage, block=["R_TRIG", "F_TRIG", "TON"][stage])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("readings", nargs="*")
    parser.add_argument("--grid", choices=["original", "adjacent", "dense"], default="dense")
    args = parser.parse_args()
    try:
        print(dump(decide(args.readings, args.grid)))
    except ValueError as exc:
        parser.error(str(exc))
