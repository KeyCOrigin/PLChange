"""Apply the Exp75 privileged controls to all Exp80 outcomes after the first run."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_gap import diagnose
from scripts.ticket_run import CACHE, EV, read, write, dump

OUT=EV/"81-review"
PREV=EV/"80-transfer"


def check(source=False,save=False):
    path=OUT/"records.json.gz"
    tasks=read(PREV/"intake.json")
    first={r["id"]:r for r in unpack(PREV/"records.json.gz")}
    if save or source:
        with TemporaryDirectory() as d:
            root=CACHE/"episodes/gap81" if save else Path(d)
            rows=[diagnose(t,"holdout",first[t["id"]]["runs"]["baseline"],root/t["id"])
                  for t in tasks]
    else:
        rows=unpack(path)
    if [r["id"] for r in rows]!=list(first):
        raise ValueError("Different roster")
    result={}
    for group in ("all","single_unflagged","shared","disjoint","constant"):
        if group=="single_unflagged":
            part=[r for r in rows if not (first[r["id"]]["multi"] or first[r["id"]]["flags"])]
        else:
            part=[r for r in rows if group=="all" or r["kind"]==group]
        result[group]=dict(n=len(part),possible=sum(r["first_legal_solution"] is not None for r in part),
                           reasons=dict(Counter(r["reason"] for r in part)),
                           passed={m:sum(r["runs"][m][-1]["result"]=="passed" for r in part)
                                   for m in ("baseline","file","site")})
    result["cases"]=[{k:r[k] for k in ("id","kind","sites","reason","first_site_rank","first_legal_solution",
                                        "num_candidates")} for r in rows]
    if save:
        OUT.mkdir(exist_ok=True)
        if path.exists():
            raise FileExistsError(path)
        pack(path,rows)
        write(OUT/"report.json",result)
    if dump(unpack(path))!=dump(rows) or read(OUT/"report.json")!=result:
        raise ValueError("Postmortem mismatch")
    print("Exp80 postmortem",result["all"],result["single_unflagged"])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",action="store_true")
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    check(args.source,args.save)
