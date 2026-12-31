"""Trace whether the old target lines were visible to the editor in Exp79."""
import argparse
from collections import Counter
import json

from scripts.ticket_crosscheck import unpack
from scripts.ticket_gap import cases
from scripts.ticket_redacted import packets
from scripts.ticket_run import EV, project_for, write, read

OUT=EV/"81-review"


def inspect(t,row):
    p,old,g,text=project_for(t)
    targets={(a["file"],a["line"]) for a in t["accept"]}
    ix,prompts,sig=packets(p,old,text,row["shown"])
    if ix!=row["file"] or sig!=row["row_sha"]:
        raise ValueError("Different model input")
    content=[json.loads(prompt.rsplit("\n",1)[-1])["rows"] for prompt in prompts.values()]
    if content[0]!=content[1]:
        raise ValueError("Unmatched rows")
    seen={(ix,n) for n,_ in content[0]}
    previous={s.line:s.text for s in p.sites[ix]}
    outcomes={}
    for method,events in row["runs"].items():
        e=events[0]
        n=e.get("line")
        selected=(e.get("file"),n) in targets
        if e["result"]=="invalid":
            if n is None:
                label="no_action"
            elif n not in previous:
                label="missing_site"
            elif e["value"]==previous[n]:
                label="unchanged"
            else:
                label="rejected"
        else:
            label=e["result"] if selected else "other_site"
        outcomes[method]=dict(reason=label,selected=selected)
    return dict(id=t["id"],split=row["split"],in_file=any(i==ix for i,_ in targets),
                visible=bool(seen & targets),count=len(seen),outcomes=outcomes)


def check(source=False,save=False):
    data=unpack(EV/"79-redacted/records.json.gz")
    path=OUT/"visibility.json"
    if save or source:
        index={r["id"]:r for r in data}
        rows=[inspect(t,index[t["id"]]) for _,t in cases()]
    else:
        rows=read(path)["cases"]
    if [r["id"] for r in rows]!=[r["id"] for r in data]:
        raise ValueError("Missing model trial")
    metrics={}
    for split in ("original","later"):
        cohort=[r for r in rows if r["split"]==split]
        methods={}
        for m in cohort[0]["outcomes"]:
            attempts=[r["outcomes"][m] for r in cohort]
            methods[m]=dict(selected=sum(a["selected"] for a in attempts),
                            reasons=dict(Counter(a["reason"] for a in attempts)))
        metrics[split]=dict(n=len(cohort),in_file=sum(r["in_file"] for r in cohort),
                            visible=sum(r["visible"] for r in cohort),first=methods)
        print(split,metrics[split])
    report=dict(panels=metrics,cases=rows)
    if save:
        if path.exists():
            raise FileExistsError(path)
        write(path,report)
    if report!=read(path):
        raise ValueError("First edit review changed")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    args=p.parse_args()
    check(args.source,args.save)
