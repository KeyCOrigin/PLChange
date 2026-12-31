"""Matched repeated first proposals on one selected issue. No new blind denominator."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import gzip

from scripts.ticket_run import (Session,Router,EV,STAGES,CACHE,episode,project_for,read,write,dump,sha,bill)

OUT=EV/"69-single"
ARMS=("full","remove_proposal","observations","title","reverse","title_retrieve")
MODELS=("deepseek","qwen")


class Fixed:
    def __init__(self,session,prompt):
        self.session=session
        self.prompt=prompt

    def ask(self,unused,**opts):
        return self.session.ask(self.prompt,**opts)


def generate(router,stored,base):
    t,=[t for t in read(STAGES["first"]/"intake.json") if t["id"]=="BROTLib--MONETcommon-246"]
    p,old,goals,text=project_for(t)
    ix=p.rank(text,[])[0]
    title=text.splitlines()[0]
    no_proposal=text[:text.index("**Proposed:**")].strip()
    observations=text[:text.index("**Cause")].strip()
    prompts={}
    for arm in ARMS:
        supplied={"remove_proposal":no_proposal,"observations":observations,"title":title,"title_retrieve":title}.get(arm,text)
        prompt=p.writer(ix,supplied if arm=="title_retrieve" else text,[],reverse=arm=="reverse")
        head,wire=prompt.rsplit("\n",1)
        data=json.loads(wire)
        data["issue"]=supplied
        prompts[arm]=(head+"\n"+dump(data),[item[0] for item in data["rows"]])
    if len(set(a for a,b in prompts.values()))!=len(ARMS):
        raise ValueError("Duplicated intervention")
    def run(item):
        k,model,arm=item
        name=f"{k}-{model}-{arm}"
        session=Session(t["id"]+"/"+name,router,stored.get(name),model,unwrap=True)
        packet,lines=prompts[arm]
        events=episode(p,old,goals,text,"write","binary",Fixed(session,packet),base/name,turns=1,fixed=ix)
        truth=t["accept"][0]["line"]
        if router:
            print(name,events[0]["result"],flush=True)
        return dict(id=name,model=model,arm=arm,rep=k,logs=session.logs,events=events,
                    position=lines.index(truth)+1 if truth in lines else None,lines=sha(dump(lines).encode()))
    trials=[(i,m,arm) for i in range(4) for arm in ARMS[i:]+ARMS[:i] for m in MODELS]
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(run,trials))


def summarize(rows):
    result={}
    for m in MODELS:
        result[m]={}
        for arm in ARMS:
            part=[r for r in rows if r["arm"]==arm and r["model"]==m]
            if len(part)!=4 or len({r["rep"] for r in part})!=4:
                raise ValueError("Missing attempt")
            logs=[v for r in part for v in r["logs"].values()]
            result[m][arm]=dict(position=part[0]["position"],passed=sum(r["events"][0]["result"]=="passed" for r in part),
                                outcomes=dict(Counter(r["events"][0]["result"] for r in part)),
                                unique_answers=len({v["response_sha"] for v in logs}),
                                providers=dict(Counter(v.get("provider","missing") for v in logs)))
    return dict(models=result,usage=bill(rows))


def check(live=False,source=False):
    path=OUT/"records.json.gz"
    if live and path.exists():
        raise ValueError("Records already saved")
    rows=[] if live else json.loads(gzip.decompress(path.read_bytes()))
    if live or source:
        store={r["id"]:r["logs"] for r in rows}
        router=Router(CACHE/"single-ledger","0.35") if live else None
        with TemporaryDirectory() as d:
            rows=generate(router,store,CACHE/"episodes/single" if live else Path(d))
    report=summarize(rows)
    if live:
        path.write_bytes(gzip.compress(dump(rows).encode(),mtime=0))
        write(OUT/"report.json",report)
    if read(OUT/"report.json")!=report or gzip.decompress(path.read_bytes()).decode()!=dump(rows):
        raise ValueError("Mismatch")
    print(report["usage"])
    for m,parts in report["models"].items():
        print(m,{k:(v["passed"],v["position"]) for k,v in parts.items()})
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true")
    p.add_argument("--source",action="store_true")
    args=p.parse_args()
    check(args.live,args.source)
