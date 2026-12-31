"""Exp48: fixed-provider 2 x 3 regression on all previously seen composite change orders."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re

from plcbench.deltas import patch
from plcbench.timing import episode
from plcbench.workspace import ROOT, dump, read, write, sha
from scripts.adaptive_xml import archive
from scripts.delta_study import samples, OUT as PREVIOUS
from scripts.evaluate_intent import totals, comparison
from scripts.format_stress import PROVIDER, request, send, parse
from scripts.intent_calls import CACHE, call, payload

OUT = ROOT/"evidence/48-lexicon"
CONDITIONS = tuple((word,effort,cap) for word in ("raw","gloss")
                   for effort,cap in (("none",1024),("low",1024),("low",2048)))
NOTE = "本次仿真约定，通电、有电、接通均表示高电平1，失电、没电、断电均表示低电平0。"
VOCAB = re.compile("通电|有电|接通|失电|没电|断电")


def normalize(text):
    return VOCAB.sub(lambda m:"高电平" if m[0] in ("通电","有电","接通") else "低电平",text)


def prepare(t, condition):
    word, effort, cap = condition
    arm = "fields-"+effort
    text = (NOTE+"\n" if word=="gloss" else "")+t["text"]
    data = json.loads(request(arm,text))
    data["max_tokens"] = cap
    body = dump(data).encode()
    if len(body)+1024+3*cap > 10000:
        raise ValueError("Reservation exceeded")
    label = f"{word}_{effort}_{cap}"
    return label, arm, text, body


def query(job):
    t, condition = job
    label, arm, text, body = prepare(t,condition)
    route = "deepseek-"+condition[1]
    item = ("lexicon48-"+sha(body),t["id"],route,text)
    row = call(item, lambda _:send(arm,body))
    row["template_request"] = row.pop("request")
    row.update(condition=label,request=sha(body))
    return row


def collect(tasks, live):
    path = OUT/"responses.json"
    work = [(t,c) for i,t in enumerate(tasks) for c in CONDITIONS[i%6:]+CONDITIONS[:i%6]]
    if live and not path.exists():
        if not os.environ.get("OPENROUTER_API_KEY","").strip():
            raise ValueError("Missing key")
        CACHE.mkdir(mode=0o700,parents=True,exist_ok=True)
        rows = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i in range(0,len(work),6):
                rows.extend(pool.map(query,work[i:i+6]))
                print(len(rows),"receipts",flush=True)
                if sum("error" in r for r in rows) >= 3:
                    raise RuntimeError("Inspect routing and billing")
        write(path,rows)
    rows = read(path)
    for (t,c),r in zip(work,rows,strict=True):
        label,arm,text,body = prepare(t,c)
        route = "deepseek-"+c[1]
        if (r["condition"],r["id"],r["request"],r["route"])!=(label,t["id"],sha(body),route):
            raise ValueError("Request drift")
        if sha(dump(payload(route,text)).encode()) != r["template_request"]:
            raise ValueError("Template drift")
        if r.get("error") and not r.get("code"):
            continue
        if r["provider"]!=PROVIDER or r["model"]!=json.loads(body)["model"]:
            raise ValueError("Unexpected route")
        if r.get("code") and (parse(arm,r["answer"])!=r["code"] or
                              sha(r["answer"].encode())!=r["answer_sha256"]):
            raise ValueError("Answer drift")
    return rows


def check(live=False):
    if live and (OUT/"seal.json").exists():
        raise ValueError("Regression sealed")
    tasks = [t for t in samples() if t["form"]=="narrative" and len(t["changes"])>1]
    rows = collect(tasks,live)
    groups = {k:[] for k in sorted({r["condition"] for r in rows})}
    for r in rows:
        groups[r["condition"]].append(r)
    groups.update(rule=[],normalized=[])
    ids = {t["id"] for t in tasks}
    term = {t["id"] for t in tasks if VOCAB.search(t["note"])}
    cases, stats, solved = [], {}, {}
    for name, group in groups.items():
        answers = {r["id"]:r.get("code") for r in group}
        solved[name] = set()
        for t in tasks:
            k = t["id"]
            if group:
                prior = answers[k]
            else:
                prior = patch(t["old"], normalize(t["note"]) if name=="normalized" else t["note"])
            run = episode(t["target"],prior,strategy="partition")
            if run["events"][0].get("full_acceptance",False):
                solved[name].add(k)
            cases.append(dict(id=k,condition=name,target=t["target"],prior=prior,run=run))
        ok = solved[name]
        stats[name] = dict(first=len(ok), term=len(term&ok), other=len(ok-term), failures=sorted(ids-ok),
                           final=sum(c["run"]["passed"] for c in cases if c["condition"]==name),
                           usage=totals(group))
        print(name,len(ok),len(ok&term),stats[name]["usage"]["finish"],stats[name]["usage"]["usd"])
    contrasts = [("normalized","rule")]
    for a in ("none_1024","low_1024","low_2048"):
        contrasts.append(("gloss_"+a,"raw_"+a))
    for prefix in ("raw_","gloss_"):
        contrasts.extend((prefix+a,prefix+b) for a,b in
                         [("low_2048","low_1024"),("low_1024","none_1024"),("low_2048","none_1024")])
    old = read(PREVIOUS/"report.json")["narrative_multiple"]["methods"]
    repeats = {}
    for effort in ("none","low"):
        name = "raw_"+effort+"_1024"
        repeats[effort] = comparison(ids,solved[name],ids-set(old[effort]["first_errors"]))
    report = dict(methods=stats, terms=sorted(term), nonterms=sorted(ids-term), repeats=repeats,
                  pairs={a+"_vs_"+b:comparison(ids,solved[a],solved[b]) for a,b in contrasts})
    archive(OUT/"trials.json.gz",dump(cases).encode(),live)
    if live:
        write(OUT/"report.json",report)
    if report!=read(OUT/"report.json"):
        raise ValueError("Lexicon regression drift")
    seal = {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in [
            OUT/n for n in ("design.md","responses.json","report.json","trials.json.gz")
        ]+[ROOT/"scripts/lexicon_study.py",PREVIOUS/"seal.json"]}
    if live:
        write(OUT/"seal.json",seal)
    if read(OUT/"seal.json")!=seal:
        raise ValueError("Regression changed")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true")
    check(p.parse_args().live)
