"""Paired feature removal on identical catalogs. Controls and conditional inputs never count."""
from collections import Counter
from ..networks.site import extract
from ..networks.projection import extract as former
from ..networks.callgraph import Project
from .common import command,jsonl,grouped
from . import exp203,exp205


def run(out):
    rows=[]
    full={r["repo"]:r for r in exp205.inventory()}
    for repo,fs,_ in exp203.projects():
        for name in ("full","old_parser","no_records","no_time","no_globals"):
            if name=="full":
                r=full[repo]
            elif name=="old_parser":
                r=former(Project({k:v for k,v in fs.items() if not k.lower().endswith((".tcdut",".plcproj",".tctto"))}),extended=True)
            else:
                r=extract(fs,records=name!="no_records",timing=name!="no_time",shared=name!="no_globals")
            rows.append(dict(repo=repo,mode=name,keys={t["key"]:t["cohort"] for t in r["cases"]},
                             lost=sorted({t["key"] for t in full[repo]["cases"]}-{t["key"] for t in r["cases"]}),
                             rejected=Counter(t["status"] for t in r["rejected"])))
    jsonl(out/"ablation.jsonl.gz",rows)
    return {k:dict(repos=sum(bool(t["keys"]) for t in v),lost=sum(len(t["lost"]) for t in v),
                   kinds=Counter(x for t in v for x in t["keys"].values()))
            for k,v in grouped(rows,lambda r:r["mode"]).items()}


if __name__=="__main__":
    command(run,__doc__)
