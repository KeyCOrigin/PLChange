"""Offline reproduction for Exp38–49, including the earlier workbench by default."""
import argparse
from decimal import Decimal
import os
import subprocess
import sys

from plcbench.workspace import ROOT, read, sha, write

EV = ROOT/"evidence"
RESULT = EV/"49-review"


def integrity():
    for group, manifest, base in [
        ("43-first","freeze",ROOT),("43-first","seal",EV/"43-first"),
        ("43-xml","freeze",ROOT),("43-xml","seal",EV/"43-xml"),
        ("47-deltas","freeze",ROOT),("47-deltas","seal",EV/"47-deltas"),
        ("48-lexicon","seal",ROOT)
    ]:
        locked = read(EV/group/(manifest+".json"))
        for name,digest in locked.items():
            if sha((base/name).read_bytes())!=digest:
                raise ValueError(f"Sealed file changed in {group}: {name}")
    protocol = EV/"38-protocol"
    roster, baseline = read(protocol/"reserve.json"),read(protocol/"baseline.json")
    if (set(roster)&set(baseline["previous_repositories"]) or len(roster)!=baseline["blind_repositories"]
            or sum(len(x["files"]) for x in roster.values())!=baseline["blind_files"]):
        raise ValueError("Repository overlap or roster drift")
    if read(EV/"39-budget/report.json")["limit2"]["passed"]!=baseline["xml_pass"]:
        raise ValueError("Baseline drift")
    print("Pinned source lists, policies and result seals passed.",flush=True)


def usage(save=False):
    groups = {}
    for stage in ("40-temporal","43-first","43-xml","44-format","47-deltas","48-lexicon"):
        if stage=="43-xml":
            rows = [dict(usd=e["api"]["cost"],**e["api"])
                    for p in sorted((EV/stage/"runs").glob("*-one-feedback/*.json"))
                    for e in read(p)["events"]]
        else:
            rows = read(EV/stage/"responses.json")
        if any("error" in r or "usd" not in r for r in rows):
            raise ValueError("Missing usage record")
        groups[stage] = dict(calls=len(rows),usd=str(sum(Decimal(str(r["usd"])) for r in rows)),
                             input=sum(r["input"] for r in rows),output=sum(r["output"] for r in rows))
    combined = dict(groups=groups,calls=sum(r["calls"] for r in groups.values()),
                    usd=str(sum(Decimal(r["usd"]) for r in groups.values())))
    if save:
        write(RESULT/"usage.json",combined)
    if read(RESULT/"usage.json")!=combined:
        raise ValueError("Billing drift")
    print(combined["calls"], "prior calls,",combined["usd"],"reported USD. No requests on replay.")
    return combined


def main(recent=False):
    if not __debug__:
        raise RuntimeError("Run without -O")
    integrity()
    env = dict(os.environ)
    env.pop("OPENROUTER_API_KEY",None)
    modules = [
        ("adaptive_xml",), ("evaluate_intent","development"), ("planner_study",), ("negative_sampling",),
        ("evaluate_intent","holdout"), ("new_sources",), ("format_stress",), ("matched_sampling",),
        ("replay_handoff",), ("delta_study",), ("lexicon_study",), ("route_study",), ("casebook",), ("compare_view",)
    ]
    if recent:
        subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests"],cwd=ROOT,env=env,check=True)
    else:
        modules.insert(0,("verify_workbench",))
    for name,*args in modules:
        print("Replaying",name,*args,flush=True)
        result = subprocess.run([sys.executable,"-B","-m","scripts."+name,*args],
                                cwd=ROOT,env=env,stdout=subprocess.PIPE,text=True)
        if result.returncode:
            print(result.stdout)
            result.check_returncode()
        if name=="verify_workbench":
            print(result.stdout.strip())
    usage()
    print("Offline reproduction complete.",flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recent",action="store_true",help="Only unit tests and Exp38–49")
    main(p.parse_args().recent)
