"""Metered OpenRouter ticket predictions. No provider reasoning text is retained."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import http.client
import json
import os
from pathlib import Path
import time

from plcbench.router import MODELS
from plcbench.tickets import message, tickets, CODES
from plcbench.workspace import ROOT, dump, read, sha, write

CACHE = ROOT/".plchange-evidence/e38/intent"
ROUTES = ("qwen-none", "deepseek-none", "deepseek-low")
RESERVE = Decimal("0.010")
CAP = Decimal("0.25")
BATCH = {"development":"40-temporal", "holdout":"43-first"}


def payload(route, text):
    family, effort = route.split("-")
    return dict(model=MODELS[family], messages=[dict(role="user",content=message(text))],
                reasoning=dict(effort=effort,exclude=True), temperature=0, max_tokens=1024,
                provider=dict(max_price=dict(prompt=1,completion=3)),
                response_format=dict(type="json_object"))


def decode(raw):
    try:
        parsed = json.loads(raw)
        if isinstance(parsed,dict) and set(parsed)=={"code"} and parsed["code"] in CODES:
            return parsed["code"]
    except (TypeError,ValueError):
        pass
    return None


def send(body):
    # Never follow redirects or copy the response headers, error body or hidden text.
    conn = http.client.HTTPSConnection("openrouter.ai", timeout=45)
    try:
        conn.request("POST","/api/v1/chat/completions",body,
                     {"Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"].strip(),
                      "Content-Type":"application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            return dict(error=f"http_{resp.status}")
        data=json.loads(resp.read(512000))
        item,u=data["choices"][0],data["usage"]
        raw=item["message"].get("content") or ""
        cost=Decimal(str(u["cost"]))
        if not cost.is_finite() or cost<0:
            raise ValueError("Invalid billing")
        row=dict(code=decode(raw), answer_sha256=sha(raw.encode()), finish=item["finish_reason"],
                 model=data["model"], provider=data.get("provider"), usd=str(cost),
                 input=u["prompt_tokens"], output=u["completion_tokens"],
                 reasoning_tokens=(u.get("completion_tokens_details") or {}).get("reasoning_tokens"))
        if row["code"] is not None:
            row["answer"]=raw
        return row
    finally:
        conn.close()


def call(item, dispatch=send):
    import fcntl
    group, key, route, text = item
    body = dump(payload(route,text)).encode()
    if len(body)>5000:
        raise ValueError("Input exceeds reservation")
    fingerprint=sha(body)
    path=CACHE/(sha(dump([group,key,route,fingerprint]).encode())+".json")
    with (CACHE/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if path.exists():
            row=read(path)
            if row.get("pending"):
                raise RuntimeError("Inspect outstanding reservation before resuming")
            return row
        spent=sum(Decimal(read(p)["charge"]) for p in CACHE.glob("*.json"))
        if spent+RESERVE>CAP:
            raise RuntimeError("Shared intent budget exhausted")
        write(path,dict(pending=True,charge=str(RESERVE)))
    start=time.monotonic()
    try:
        row=dispatch(body)
    except Exception as e:
        row=dict(error=type(e).__name__)
    row.update(id=key,route=route,request=fingerprint,ms=round(1000*(time.monotonic()-start)),
               charge=row.get("usd",str(RESERVE)))
    tmp=path.with_suffix(".tmp")
    write(tmp,row)
    tmp.replace(path)
    if Decimal(row["charge"])>RESERVE:
        raise RuntimeError("Unexpected price")
    return row


def bundle(name, tasks, folder, live=False):
    jobs = [(name,t["id"],route,t["text"]) for t in tasks for route in ROUTES]
    path=folder/"responses.json"
    if live and not path.exists():
        if not os.environ.get("OPENROUTER_API_KEY","").strip():
            raise ValueError("Missing key")
        CACHE.mkdir(mode=0o700,parents=True,exist_ok=True)
        with ThreadPoolExecutor(max_workers=3) as executor:
            results=list(executor.map(call,jobs))
        write(path,results)
    saved=read(path)
    for job,r in zip(jobs,saved,strict=True):
        _,key,route,text=job
        expected=sha(dump(payload(route,text)).encode())
        if (r["id"],r["route"],r["request"])!=(key,route,expected):
            raise ValueError("Ticket request drift")
        if r.get("code") is not None and (decode(r["answer"])!=r["code"]
                   or sha(r["answer"].encode())!=r["answer_sha256"]):
            raise ValueError("Recorded answer drift")
    return saved


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("split",choices=BATCH)
    p.add_argument("--live",action="store_true")
    a=p.parse_args()
    records=bundle(a.split,tickets(a.split),ROOT/"evidence"/BATCH[a.split],a.live)
    print(len(records),"requests,", sum(bool(r.get("code")) for r in records),"valid,",
          sum(Decimal(r.get("usd","0")) for r in records),"reported USD")
