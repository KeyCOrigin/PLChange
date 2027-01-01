"""Propose and reconstruct constrained, falsifiable timing hypotheses."""
from itertools import product
import math

from ..audit.common import command, jsonl
from ..core.data import ROOT, sha
from ..native.networks import networks
from ..networks.native import st_expr

BASE = ROOT / "evidence/103-hypotheses"
FIELDS = ("01", "01234567", "01234567", "01234", "12345678")
RULE = ("16711", "06711", "15711")
SYSTEM = "Design one test for a PLC simulator. Reply with five consecutive digits, without punctuation or words."


def periods(net):
    first, other = net["blocks"]
    pt = first[1]
    if first[0] != "ton" or not pt:
        raise ValueError("Expected a positive upstream TON preset")
    return ((pt+3)//4, (pt+1)//2, pt, (max(pt, other[1])+2)//3, 20)


def job(net, code):
    if len(code) != 4 or any(x not in legal for x, legal in zip(code, FIELDS)):
        raise ValueError("Bad experiment")
    level, start, stop, i = map(int, code)
    dt, high = periods(net)[i], (1 << net["ports"])-1
    return dict(probe=code, cut=8, times=[t*dt for t in range(16)],
                signals=[high * (level if start <= t <= 8+stop else 1-level) for t in range(16)])


def universe(net):
    for digits in product(*FIELDS[:4]):
        yield job(net, "".join(digits))


def prompt(net, masked):
    lines = []
    for i, (kind, pt, expr) in enumerate(net["blocks"]):
        wire = "?" if masked else st_expr(expr, net["ports"])
        lines.append(f"stage{i} = {kind.upper()}(input={wire}" + (f", PT={pt}ms" if pt else "") + ")")
    return "\n".join(lines + [
        "Each scan executes stage0 then stage1. Both copies start cold at scan 0.",
        "Just before scan 8 reset only stage0 of copy B to cold. Copy A continues.",
        "Find a pulse and period making stage1.Q differ between copies in scans 8..15.",
        "Predict the FIRST difference on stage1.Q, counting scan 8 as step 1.",
        "Choose five digits in order:",
        "1. Pulse level (0 or 1) on all external inputs, opposite outside. Feedback uses actual Q.",
        "2. Start scan (0..7).",
        "3. Last scan minus 8 (0..7), inclusive.",
        "4. Index (0..4) of scan period in ms: " + ", ".join(f"{i}={dt}" for i, dt in enumerate(periods(net))) + ".",
        "5. Predicted first different step (1..8).",
        "Give only the five digits."])


def plan(out):
    _, nets = networks()
    prompts, pairs = {}, []
    for k, net in sorted(nets.items()):
        row = dict(key=k)
        for label in ("full", "masked"):
            text = prompt(net, label == "masked")
            pid = sha(text.encode())
            prompts[pid] = text
            row[label] = pid
        pairs.append(row)
    jsonl(out / "prompts.jsonl.gz", (dict(key=k, text=v) for k, v in sorted(prompts.items())))
    jsonl(out / "pairs.jsonl.gz", pairs)
    return dict(structures=len(pairs), prompts=len(prompts), rule=RULE, system=SYSTEM,
                fields=FIELDS, beam=3)


def advance(beams, scores, allowed):
    """Scores are raw next-token logits aligned to the current beam order."""
    candidates = []
    for (prefix, weight), logits in zip(beams, scores, strict=True):
        if not all(math.isfinite(x) for x in logits):
            raise ValueError("Non-finite digit score")
        top = max(logits)
        norm = top + math.log(sum(math.exp(x-top) for x in logits))
        for digit, logit in zip(allowed, logits, strict=True):
            candidates.append((prefix+digit, weight+logit-norm))
    return sorted(candidates, key=lambda x: (-x[1], x[0]))[:3]


def replay(steps, fields=FIELDS):
    beams = [("", 0.)]
    for step, digits in zip(steps, fields, strict=True):
        if step["prefixes"] != [p for p, _ in beams]:
            raise ValueError("Invalid beam trace")
        beams = advance(beams, step["logits"], digits)
    return [p for p, _ in beams]


if __name__ == "__main__":
    command(plan, __doc__)
