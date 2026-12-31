"""Exp46: replay only identical model prefixes. Restore and compare each resulting XML."""
import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.handoff import Handoff, TRIGGERS, REJECTED
from plcbench.repair_xml import execute
from plcbench.workspace import ROOT, read, write, dump
from scripts.adaptive_xml import archive
from scripts.agent_xml import summarize
from scripts.build_feeds import DATA, OUT, load
from scripts.new_sources import OUT as CROSS, select
from scripts.sealed_xml import FILES, BLIND

EV = ROOT/"evidence"
DEST = EV/"46-recovery"


def reasons(row):
    counts = Counter()
    for e in row["events"]:
        if e["status"] not in REJECTED:
            continue
        counts[e["status"]] += 1
        if e["status"] == "invalid_probe":
            obs, bits = e["observation"], e["action"]["probe"]
            if obs["turns_left"] == 1:
                counts["last_turn"] += 1
            if len(bits) > obs["probes_left"]:
                counts["exceeds_budget"] += 1
            if set(bits) & {v for v,_ in obs["tests"]}:
                counts["previous_input"] += 1
            if len(set(bits)) < len(bits):
                counts["repeated_input"] += 1
            if any(len(v)!=obs["width"] or set(v)-set("01") for v in bits):
                counts["bad_bits"] += 1
    return counts


def simulate(raw, task, row, trigger):
    position = 0

    def replay(obs):
        nonlocal position
        event = row["events"][position]
        if obs != event["observation"] or "error" in event["api"]:
            raise ValueError("Cannot reuse model response on a different history")
        position += 1
        return event["action"]

    choose = Handoff(replay, trigger)
    result = execute(raw, task, "handoff", chooser=choose)
    for i,e in enumerate(row["events"][:position]):
        if result["events"][i] != {k:v for k,v in e.items() if k != "api"}:
            raise ValueError("Replay prefix changed")
    return dict(actors=choose.actors, model_calls=position, result=result,
                prefix_usd=str(sum(Decimal(str(e["api"]["cost"])) for e in row["events"][:position])))


def compare(data, catalog, runs, model, cases):
    tasks = {t["id"]:t for t in read(catalog/"tasks.json")}
    original, rejected = [], Counter()
    groups = {t:[] for t in TRIGGERS}
    for key in read(runs/"design.json")["tasks"]:
        task = tasks[key]
        raw, _ = load(task, data)
        row = read(runs/(model+"-one-feedback")/(key+".json"))
        execute(raw, task, model+"-one", recorded=row)
        original.append(row)
        rejected.update(reasons(row))
        variants = {}
        for trigger in TRIGGERS:
            r = simulate(raw, task, row, trigger)
            variants[trigger] = r
            groups[trigger].append(r)
        base = read(runs/"limit2-feedback"/(key+".json"))
        if dict(variants["always"]["result"],policy="limit2") != base:
            raise ValueError("Budget control drift")
        cases.append(dict(source=str(runs.relative_to(ROOT)), model=model, id=key,
                          original=row["status"], variants=variants))
    ok = {r["id"] for r in original if r["status"]=="verified"}
    report = dict(original=summarize(original), reasons=dict(rejected), alternatives={})
    for trigger,entries in groups.items():
        rows = [r["result"] for r in entries]
        solved = {r["id"] for r in rows if r["status"]=="verified"}
        report["alternatives"][trigger] = dict(
            passed=len(solved), gained=sorted(solved-ok), lost=sorted(ok-solved),
            remaining=sorted(r["id"] for r in rows if r["id"] not in solved),
            calls=sum(x["model_calls"] for x in entries),
            prefix_usd=str(sum(Decimal(x["prefix_usd"]) for x in entries)),
            handoffs=sum("limit2" in x["actors"] for x in entries),
            writes=sum(r["writes"] for r in rows), probes=sum(r["probes"] for r in rows))
    return report


def check(save=False):
    report, cases = {}, []
    with TemporaryDirectory() as tmp:
        select(Path(tmp))
        for cohort, data, catalog, runs in [
            ("33", DATA, OUT, EV/"33-compare/single"),
            ("36", FILES, BLIND, BLIND/"runs"),
            ("43", Path(tmp), CROSS, CROSS/"runs")
        ]:
            report[cohort] = {}
            for model in ("qwen", "deepseek"):
                r = compare(data, catalog, runs, model, cases)
                report[cohort][model] = r
                print(cohort, model, r["original"]["passed"],
                      [(k,v["passed"],len(v["lost"]),v["calls"]) for k,v in r["alternatives"].items()],
                      r["reasons"])
    archive(DEST/"trials.json.gz",dump(cases).encode(),save)
    if save:
        write(DEST/"report.json",report)
    if read(DEST/"report.json") != report:
        raise ValueError("Recovery drift")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
