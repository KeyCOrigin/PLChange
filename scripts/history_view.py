"""Audit the embedded read-only case viewer against the sealed histories."""
import argparse
import gzip
import json

from plcbench.workspace import read,dump
from scripts.history_intake import EV,load_pair
from scripts.history_run import DEST,note,outcome
from scripts.history_after import combined

PAGE = EV/"60-review/replay.html"


def view():
    rows = []
    with gzip.open(EV/"58-resolution/trials.json.gz","rt",encoding="utf-8") as stream:
        compact = {r["id"]:r["runs"]["compact"] for r in json.load(stream)["cases"] if r["real"]}
    for t,r in zip(read(DEST["first"]/"tasks.json"),combined("first"),strict=True):
        _,sites,goal = load_pair("first",t)
        paths = {}
        for m in ("agent","reader","rule","compact"):
            trial = compact[t["id"]] if m=="compact" else r["runs"][m]
            steps = []
            for e in trial["events"]:
                step = {k:v for k,v in e.items() if k in ("actor","status","turn","action","required",
                        "stimulus","observed","version","checked")}
                if "site" in e:
                    s = sites[e["site"]]
                    step.update(before=s["old"],after=e["value"],line=s["line"],site=e["site"])
                steps.append(step)
            paths[m]=dict(steps=steps,passed=outcome(trial),writes=trial["writes"],probes=trial["probes"])
        rows.append(dict(id=t["id"],note=note(t),repo=t["repo"],file=t["path"].split("/")[-1],
                         sites=[dict(line=s["line"],text=s["prefix"]+s["old"]+s["suffix"]) for s in sites],
                         kind=t["kind"],n=t["n"],modes=paths,
                         recovered=paths["reader"]["passed"] and not paths["agent"]["passed"]))
    return sorted(rows,key=lambda r:(not r["recovered"],not r["id"].startswith("ce972"),r["file"]))


def check(save=False):
    html=PAGE.read_text(encoding="utf-8")
    marker='<script id="cases" type="application/json">'
    header,tail=html.split(marker)
    _,rest=tail.split("</script>",1)
    rows=view()
    revised=header+marker+dump(rows).replace("<",r"\u003c")+"</script>"+rest
    if save:
        PAGE.write_text(revised,encoding="utf-8")
    if PAGE.read_text(encoding="utf-8")!=revised:
        raise ValueError("Viewer data out of date")
    print(len(rows),"cases",sum(t["recovered"] for t in rows),"rescues")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
