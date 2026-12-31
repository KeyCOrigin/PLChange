"""Rebuild and rescore real-ticket comparison events, including redacted failures."""
import argparse
from pathlib import Path

from scripts.ticket_crosscheck import EV, STAGES, check as rescore, unpack

OUT=EV/"81-review"/"native"


def events():
    for stage in ("75-gap","77-repair","78-stress","79-redacted","80-transfer","81-review","82-controls"):
        tag=stage[:2]
        rows=unpack(EV/"81-review/controls.json.gz" if tag=="82" else EV/stage/"records.json.gz")
        for row in rows["real"] if tag=="78" else rows:
            if tag=="78":
                runs=dict(row["ablations"])
                for token,run in row["runs"].items():
                    for arm,edits in run.items():
                        runs[token+"/"+arm]=edits
            else:
                runs=dict(row["runs"])
            if tag in ("75","81"):
                runs["all_candidates"]=row["target_trials"]
            if tag=="79":
                del runs["local"]  # Reference to exactly the Exp78 control.
            for arm,edits in runs.items():
                for step,e in enumerate(edits,1):
                    if "checked" in e and e.get("result") in ("passed","failed"):
                        yield row["id"],[tag,arm,step],e


def check(source=False,compiler=None,save=False):
    panels=[("first",STAGES["first"]),("transfer",EV/"71-transfer"),("holdout",EV/"80-transfer")]
    return rescore(source,compiler,save,out=OUT,stream=events,panels=panels)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",action="store_true")
    p.add_argument("--build",nargs=2,type=Path,metavar=("MATIEC","IEC2C"))
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    check(a.source,[v.resolve() for v in a.build] if a.build else None,a.save)
