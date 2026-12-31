"""Post-hoc context ablations on the sealed first cohort, including repeat drift."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import re
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import gzip
from collections import Counter

from scripts.ticket_run import (CACHE,EV,STAGES,Session,Router,bill,read,write,sha,dump,project_for,
                                episode,save_check,stats)
from scripts.ticket_native import records

OUT=EV/"68-context"
ARMS=("repeat","title","masked","norank")


class Hint:
    def __init__(self,session,lines):
        self.session=session
        self.lines=lines

    def ask(self,prompt,**options):
        return self.session.ask(prompt+"\nDiagnostic only. The evaluation site is one of source lines "+
                                dump(self.lines)+". Choose one of those lines.",**options)


def compile_case(t,row,index,router,saved,base):
    p,old,goals,text=project_for(t)
    session=Session("context/"+t["id"],router,saved,unwrap=True)
    # Apply masking to every file, not only the hidden changed file.
    pattern=r"(?i)(?<!\w)(?:"+"|".join(re.escape(s) for s in sorted(p.names,key=len,reverse=True))+r")(?!\w)"
    masked=re.sub(pattern,"[module]",text)
    title=text.splitlines()[0]
    named=[i for i,s in enumerate(p.names) if re.search(r"(?i)(?<!\w)"+re.escape(s)+r"(?!\w)",text)]
    rec=dict(id=t["id"],truth=row["truth"],original=row["locator"],named=named,
             chars=len(text),file_count=len(p.files),choices={},runs={},logs=session.logs)
    order=index%len(ARMS)
    for arm in ARMS[order:]+ARMS[:order]:
        note={"title":title,"masked":masked}.get(arm,text)
        prompt=p.locator(note,[])
        if arm=="norank":
            head,packet=prompt.rsplit("\n",1)
            obj=json.loads(packet)
            del obj["lexical_top"]
            prompt=head.replace(" The lexical ranking is fallible.","")+"\n"+dump(obj)
        act,key=session.ask(prompt,True)
        if arm=="repeat" and key!=row["first_request"]:
            raise ValueError("Requested repeat differs")
        rec["choices"][arm]=dict(model=act.get("file",-1),local=p.rank(note,[])[0],key=key)
    if t["reason"]=="admitted":
        ix=t["accept"][0]["file"]
        allowed=[a["line"] for a in t["accept"] if a["file"]==ix]
        for name,s in [("file",session),("line",Hint(session,allowed))]:
            rec["runs"][name]=episode(p,old,goals,text,"write","binary",s,base/t["id"]/name,turns=1,fixed=ix)
    return rec


def table(rows):
    def count(part):
        correct={r["id"] for r in part if r["choices"]["repeat"]["model"] in r["truth"]}
        data=dict(n=len(part),original=sum(r["original"] in r["truth"] for r in part),
                  repeat_changed=sum(r["original"]!=r["choices"]["repeat"]["model"] for r in part))
        for name in ARMS:
            for what in ("local","model"):
                ids={r["id"] for r in part if r["choices"][name][what] in r["truth"]}
                data[name+"_"+what]=dict(n=len(ids),gain=sorted(ids-correct),loss=sorted(correct-ids))
        return data
    groups={"all":rows}
    for r in rows:
        for key in ("named" if set(r["named"])&set(r["truth"]) else "not_named",
                    "long" if r["chars"]>=1200 else "short",r["id"].rsplit("-",1)[0]):
            groups.setdefault(key,[]).append(r)
    return dict(usage=bill(rows),location={k:count(part) for k,part in groups.items()},
                edits={k:stats({r["id"]:r["runs"][k] for r in rows if k in r["runs"]}) for k in ("file","line")})


def show(report):
    for k,row in report["location"].items():
        print(k,row["n"],row["original"],row["repeat_changed"],*[row[a+"_model"]["n"] for a in ARMS],
              *[row[a+"_local"]["n"] for a in ARMS[:-1]])
    print([(k,len(v["passed"])) for k,v in report["edits"].items()],report["usage"])


def check(live=False,source=False):
    path=OUT/"records.json.gz"
    if live and path.exists():
        raise ValueError("Already recorded")
    rows=[] if live else json.loads(gzip.decompress(path.read_bytes()))
    if source or live:
        original={r["id"]:r for r in records("first")}
        tasks=[t for t in read(STAGES["first"]/"intake.json") if t["id"] in original]
        store={r["id"]:r["logs"] for r in rows}
        router=Router(CACHE/"context-ledger","0.75") if live else None
        with TemporaryDirectory() as d:
            base=CACHE/"episodes/context" if live else Path(d)
            def run(pair):
                i,t=pair
                rec=compile_case(t,original[t["id"]],i,router,store.get(t["id"]),base)
                if live:
                    print(rec["id"],len(rec["logs"]),flush=True)
                return rec
            with ThreadPoolExecutor(5) as pool:
                rows=list(pool.map(run,enumerate(tasks)))
    report=table(rows)
    if live:
        path.write_bytes(gzip.compress(dump(rows).encode(),mtime=0))
        write(OUT/"report.json",report)
    if read(OUT/"report.json")!=report or gzip.decompress(path.read_bytes()).decode()!=dump(rows):
        raise ValueError("Changed context trials")
    show(report)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true")
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    check(a.live,a.source)
