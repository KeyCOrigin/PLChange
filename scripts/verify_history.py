"""Reproduce Exp50–60, plus older evaluations by default. Requires only Python, no API."""
import argparse
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZipInfo

from plcbench.workspace import ROOT,read,write,dump,sha
from scripts.history_demo import export,catalog_rows
from scripts.history_intake import EV,STAGES,STORE
from scripts.history_after import combined

OUT = EV/"60-review"


def pack(save=False):
    groups = [("233cd","agent"),("ce972","agent"),("ce972","reader"),("ce972","compact"),
              ("56361","reader"),("56361","agent"),("a9728","selective")]
    assets = {}
    with TemporaryDirectory() as temp:
        base = Path(temp)
        for prefix,method in groups:
            export(prefix,method,base/(prefix+"-"+method))
        for p in base.rglob("*"):
            if p.is_file():
                assets[str(p.relative_to(base))]=p.read_bytes()
    assets["README.txt"]=(
        "PLChange · 本地仿真案例，所有生成版本均为离线实验改动，勿部署。\\n"
        "233cd 的模型首版改错定时参数，补测后通过。ce972 包含同一题的三种处理方式。"
        "56361 是开发题，a9728 来自第二批独立新题。\\n"
        "v0.xml 是上游程序单元。v1 起为从 v0 制作的独立补丁，附统一差异与原始许可。"
        "input 保存题目与候选。trace 记录每一步的动作、反例及版本摘要。"
        "source 记录仓库、提交与路径。真实历史中的其他代码改动不在验收范围。\\n"
    ).replace("\\n","\n").encode()
    assets["manifest.json"]=(dump({k:sha(v) for k,v in assets.items()})+"\n").encode()
    path=OUT/"examples.zip"
    if save:
        with ZipFile(path,"w") as z:
            for name,content in sorted(assets.items()):
                meta=ZipInfo(name)
                meta.create_system=3
                meta.external_attr=0o100644<<16
                z.writestr(meta,content)
    with ZipFile(path) as z:
        if sorted(z.namelist())!=sorted(assets) or any(z.read(k)!=v for k,v in assets.items()):
            raise ValueError("Bundle drift")
    print(len(groups),"exported paths,",len(assets),"files verified.")


def audit(save=False):
    index=read(STORE/"notices.json")
    sources=[]
    for split,t in catalog_rows():
        if split in STAGES:
            notice=index[t["id"]]
            for side in ("parent","commit"):
                n=notice[side]
                if n["rev"]!=t[side] or sha((STORE/split/t["id"]/n["notice"]).read_bytes())!=n["sha"]:
                    raise ValueError("Notice drift")
        sources.append(dict(split=split,task=t["id"],repo=t["repo"],file=t["path"],kind=t["kind"],
                            parent=f'https://github.com/{t["repo"]}/blob/{t["parent"]}/{t["path"]}',
                            change=f'https://github.com/{t["repo"]}/commit/{t["commit"]}',
                            pull=f'https://github.com/{t["repo"]}/pull/{t["pull"]["number"]}' if t["pull"] else None))
    if len({r["change"] for r in sources})!=len(sources):
        raise ValueError("Repeated source")
    ledger={}
    def add(stage,rows):
        if len(rows)!=len({(k,v["request"]) for k,v in rows}) or any("error" in v for _,v in rows):
            raise ValueError("Repeated or incomplete model records")
        ledger[stage]=dict(requests=len(rows),usd=str(sum(Decimal(str(r.get("usd",r.get("cost")))) for _,r in rows)))
    for stage in STAGES:
        rows=combined(stage)
        add(stage,[(r["id"],v) for r in rows for v in r["logs"].values()])
        if any(len(run["events"])>5 or run["writes"]>3 or run["probes"]>2
               for row in rows for run in row["runs"].values()):
            raise ValueError("Budget violation")
    add("regression",[(r["id"],r) for r in read(EV/"56-reading/responses.json")])
    import gzip
    extra=json.loads(gzip.decompress((EV/"59-transfer/runs.json.gz").read_bytes()))
    add("new",[(r["id"],v) for r in extra for v in r["logs"].values()])
    failures=read(EV/"56-reading/attempts.json")
    summary=dict(groups=ledger,completed=sum(r["requests"] for r in ledger.values()),
        reported_usd=str(sum(Decimal(r["usd"]) for r in ledger.values())),
        unavailable_receipts=len(failures),local_reservations_usd=str(sum(Decimal(r["reserve"]) for r in failures)))
    for name,value in [("sources.json",sources),("usage.json",summary)]:
        if save:
            write(OUT/name,value)
        if read(OUT/name)!=value:
            raise ValueError("Source or usage drift")
    print(len(sources),"historical edits",summary)


def check(recent=False):
    if not __debug__:
        raise ValueError("Run without -O")
    env=dict(os.environ)
    env.pop("OPENROUTER_API_KEY",None)
    steps = [
        ("history_run","dev"),("history_after","dev"),("history_run","first"),("history_after","first"),
        ("history_native",),("history_stress",),("history_reading",),("history_active",),
        ("history_resolution",),("history_transfer",),("history_native","--extra"),("history_view",)]
    if recent:
        subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests"],env=env,check=True,cwd=ROOT)
    else:
        steps.insert(0,("verify_research",))
    for step in steps:
        print("Checking",*step,flush=True)
        subprocess.run([sys.executable,"-B","-m","scripts."+step[0],*step[1:]],cwd=ROOT,env=env,check=True)
    pack()
    audit()
    print("Offline historical verification passed.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recent",action="store_true",help="Current experiments and all unit tests")
    p.add_argument("--pack",action="store_true",help="Rebuild bundled examples, sources and receipts")
    a=p.parse_args()
    if a.pack:
        pack(True)
        audit(True)
    else:
        check(a.recent)
