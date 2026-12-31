"""Exp44: fixed-provider 2x2 format x effort regression, offline by default."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import http.client
import json
import os

from plcbench.tickets import CODES, FIELDS, tickets
from plcbench.timing import episode
from plcbench.workspace import ROOT, dump, read, sha, write
from scripts.adaptive_xml import archive
from scripts.evaluate_intent import totals, comparison
from scripts.intent_calls import CACHE, call, decode, payload

DEST = ROOT/"evidence/44-format"
ARMS = ("code-none", "code-low", "fields-none", "fields-low")
PROVIDER = "Relace"
HEADER = ("将离线仿真监测需求转为四个配置字段，扫描周期20毫秒。只返回JSON对象，"
          "四个键按下述顺序分别为mode（单字符）、threshold（整数）、level（整数）、carry（整数）。")


def request(arm, text):
    if arm not in ARMS:
        raise ValueError("Unexpected condition")
    style, effort = arm.split("-")
    data = payload("deepseek-"+effort, text)
    data["provider"].update(only=[PROVIDER], allow_fallbacks=False)
    if style == "fields":
        msg = data["messages"][0]
        msg["content"] = HEADER+"\n"+msg["content"].split("\n", 1)[1]
    return dump(data).encode()


def parse(arm, raw):
    if arm.startswith("code-"):
        return decode(raw)
    try:
        record = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(record, dict) or set(record) != set(FIELDS):
        return None
    if type(record["mode"]) is not str or any(type(record[k]) is not int for k in FIELDS[1:]):
        return None
    value = "".join(str(record[k]) for k in FIELDS)
    return value if value in CODES else None


def send(arm, body):
    conn = http.client.HTTPSConnection("openrouter.ai", timeout=45)
    try:
        conn.request("POST", "/api/v1/chat/completions", body,
                     {"Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"].strip(),
                      "Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            return dict(error=f"http_{response.status}")
        data = json.loads(response.read(512000))
        choice, usage = data["choices"][0], data["usage"]
        raw = choice["message"].get("content") or ""
        usd = Decimal(str(usage["cost"]))
        if not usd.is_finite() or usd < 0:
            raise ValueError("Invalid billing")
        code = parse(arm, raw)
        record = dict(code=code, answer_sha256=sha(raw.encode()), model=data["model"],
                      provider=data["provider"], finish=choice["finish_reason"], usd=str(usd),
                      input=usage["prompt_tokens"], output=usage["completion_tokens"],
                      reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"))
        if code is not None:
            record["answer"] = raw
        return record
    finally:
        conn.close()


def jobs():
    samples = [t for t in tickets("holdout") if t["style"] == "narrative"]
    return [(t, arm) for i, t in enumerate(samples)
            for arm in ARMS[i%4:]+ARMS[:i%4]]


def query(job):
    t, arm = job
    # Share Exp40's locked ledger. Namespace by the exact bytes sent to the provider.
    body = request(arm, t["text"])
    if len(body) > 5000:
        raise ValueError("Input exceeds reservation")
    digest = sha(body)
    route = "deepseek-"+arm.split("-")[1]
    item = ("format44-"+digest, t["id"], route, t["text"])
    result = call(item, lambda _: send(arm, body))
    result["template_request"] = result.pop("request")
    result.update(request=digest, arm=arm)
    return result


def collect(live, *, folder=DEST, work=None):
    path = folder/"responses.json"
    if work is None:
        work = jobs()
    if live and not path.exists():
        if not os.environ.get("OPENROUTER_API_KEY", "").strip():
            raise ValueError("Missing key")
        CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
        first = query(work[0])
        if first.get("provider") != PROVIDER:
            raise ValueError(first.get("error", "Unexpected provider"))
        rows = [first]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i in range(1, len(work), 6):
                rows.extend(pool.map(query, work[i:i+6]))
                print(len(rows), "recorded", sum("error" in r for r in rows), "errors", flush=True)
                if sum("error" in r for r in rows) >= 4:
                    raise RuntimeError("Inspect routing and billing before continuing")
        write(path, rows)
    rows = read(path)
    for (t, arm), r in zip(work, rows, strict=True):
        body = request(arm, t["text"])
        route = "deepseek-"+arm.split("-")[1]
        if (t["id"], arm, sha(body), route) != (r["id"], r["arm"], r["request"], r["route"]):
            raise ValueError("Request drift")
        if r["template_request"] != sha(dump(payload(route, t["text"])).encode()):
            raise ValueError("Template drift")
        if "error" in r:
            if r.get("code") or "answer" in r:
                raise ValueError("Failed request has an answer")
            continue
        if (r["provider"], r["model"]) != (PROVIDER, json.loads(body)["model"]):
            raise ValueError("Provider or model drift")
        if r.get("code") is not None and (parse(arm, r["answer"]) != r["code"] or
                                        sha(r["answer"].encode()) != r["answer_sha256"]):
            raise ValueError("Answer drift")
    return rows


def check(live=False, save=False):
    rows = collect(live)
    results, correct, valid, cases = {}, {}, {}, []
    truth = {t["id"]:t["target"] for t, _ in jobs()}
    for arm in ARMS:
        members = [r for r in rows if r["arm"] == arm]
        valid[arm] = {r["id"] for r in members if r.get("code")}
        correct[arm] = set()
        errors = Counter()
        solved = set()
        for r in members:
            k, prior = r["id"], r.get("code")
            target = truth[k]
            a = episode(target, prior, strategy="partition", steps=1)
            b = episode(target, prior, strategy="partition", steps=6)
            if a["passed"] != (target == prior):
                raise ValueError("Initial verdict inconsistent")
            if a["passed"]:
                correct[arm].add(k)
            if b["passed"]:
                solved.add(k)
            if prior:
                errors.update(f for f,x,y in zip(FIELDS, target, prior) if x != y)
            cases.append(dict(arm=arm, id=k, target=target, prior=prior, first=a, repair=b))
        results[arm] = dict(usage=totals(members), passed=len(correct[arm]), errors=dict(errors),
                            failures=sorted(set(truth)-correct[arm]), residual=sorted(set(truth)-solved))
    contrasts = {}
    for a,b in [(1,0),(3,2),(2,0),(3,1)]:
        x,y = ARMS[a], ARMS[b]
        contrasts[x+"_vs_"+y] = dict(all=comparison(set(truth), correct[x], correct[y]),
                                     valid=comparison(valid[x]&valid[y], correct[x], correct[y]))
    report = dict(conditions=results, pairs=contrasts)
    archive(DEST/"trials.json.gz", dump(cases).encode(), save)
    if save:
        write(DEST/"report.json", report)
    if report != read(DEST/"report.json"):
        raise ValueError("Format regression drift")
    for name,s in results.items():
        u = s["usage"]
        print(name, s["passed"], "invalid", len(u["invalid"]), "remaining", len(s["residual"]),
              "reasoning", u["reasoning"], "USD", u["usd"])
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live", action="store_true")
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    check(args.live, args.save)
