"""Materialize all Exp43 model failures, first-rejection fixes and observer counterexamples."""
import argparse
from collections import Counter
import gzip
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from plcbench.slices import reload_feed
from plcbench.tickets import tickets
from plcbench.timing import compile_monitor, timeline, verify
from plcbench.workspace import ROOT, read, sha, write
from scripts.build_feeds import load
from scripts.new_sources import OUT, FILES, select
from scripts.replay_handoff import simulate

EV = ROOT/"evidence"
DEST = EV/"49-review"


def case_files(root):
    work = root/"views"
    work.mkdir()
    tasks = {t["id"]:t for t in select(work)["tasks.json"]}
    sources = read(FILES/"sources.json")
    files = {}
    report = []

    def record(name,data):
        if name in files:
            raise ValueError("Duplicate artifact")
        files[name] = data

    def save(name,obj):
        record(name,(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode())

    for k,t in tasks.items():
        raw,feed = load(t,work)
        for model in ("qwen","deepseek"):
            row = read(OUT/"runs"/(model+"-one-feedback")/(k+".json"))
            if row["status"] == "verified":
                continue
            prefix = "xml/"+model+"-"+k+"/"
            repair = simulate(raw,t,row,"first")
            source = FILES/t["file"]
            record(prefix+"LICENSE",source.with_name("LICENSE").read_bytes())
            save(prefix+"source.json",sources[t["file"]])
            save(prefix+"task.json",t)
            record(prefix+"original.xml",source.read_bytes())
            record(prefix+"v0.xml",raw)
            save(prefix+"first/trace.json",row)
            save(prefix+"replay/trace.json",repair)
            for name,trial in [("first",row),("replay",repair["result"])]:
                for e in trial["events"]:
                    if "version" not in e:
                        continue
                    buf = feed.render(raw,e["sites"])
                    g = reload_feed(buf,t)
                    if (sha(buf)!=e["sha256"] or g.render(buf,e["sites"])!=raw
                          or [g.wires(v) for v in g.vectors()]!=e["outputs"]
                          or (e["outputs"]==t["target"])!=(e["status"]=="verified")):
                        raise ValueError("XML artifact drift")
                    record(prefix+name+"/v"+str(e["version"])+".xml",buf)
            report.append(dict(path=prefix,source=t["file"],model=model,
                               initial=row["status"],replay=repair["result"]["status"]))

    queries = {t["id"]:t for t in tickets("holdout") if t["style"]=="narrative"}
    with gzip.open(EV/"43-first/episodes.jsonl.gz","rt",encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["method"] not in ("rule_partition","low_partition") or r["id"] not in queries or r["by_step"][0]:
                continue
            prefix = "timing/"+r["method"]+"-"+r["id"]+"/"
            target = queries[r["id"]]["target"]
            save(prefix+"ticket.json",queries[r["id"]])
            save(prefix+"trace.json",r["full"])
            version = 0
            words = []
            for e in r["full"]["events"]:
                if e["action"]!="write":
                    continue
                version+=1
                path = root/"monitor.json"
                code = e["choice"]
                write(path,compile_monitor(code))
                if sha(path.read_bytes())!=e["digest"] or verify(code,target)!=e["proof"]:
                    raise ValueError("Monitor artifact drift")
                record(prefix+f"v{version}.json",path.read_bytes())
                if not e["proof"]["ok"]:
                    word = e["proof"]["trace"]
                    words.append(dict(version=version,input=word,observed=timeline(code,word),
                                      expected=timeline(target,word)))
            save(prefix+"witnesses.json",words)
            report.append(dict(path=prefix,initial=r["prior"],target=target,
                               replay=r["full"]["passed"],writes=version))
    save("index.json",report)
    record("README.txt",(
        "PLChange · Exp43 首测错误与确定性返工案例。仅供离线仿真。请勿部署到设备。\n"
        "xml 目录下按模型与题号分组。original.xml 是上游材料，v0.xml 是实验工作副本。"
        "有些工作副本把缺省 negated 补为 false。每题附来源和许可。\n"
        "first 保存首测动作和实际写盘的版本。没有提交文件时只有日志。"
        "replay 保存首次动作被拒后由规则接管的轨迹和版本。两条路径的版本号各自独立。\n"
        "timing 保存情景组首次失败的规则或 DeepSeek low 建议和后续分组搜索。"
        "v1 是首次有效写入，无效动作仍扣步。witnesses 的竖线表示两次扫描之间切换版本。"
        "每个数组一拍一位，比较从切换后开始。目标参数只供验收。\n"
    ).encode())
    save("sha256.json",{p:sha(b) for p,b in files.items()})
    return files,report


def check(save=False):
    with TemporaryDirectory() as temp:
        files,report = case_files(Path(temp))
    path = DEST/"cases.zip"
    if save:
        buf = BytesIO()
        with ZipFile(buf,"w") as z:
            for name,data in sorted(files.items()):
                entry = ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644<<16
                z.writestr(entry,data)
        path.write_bytes(buf.getvalue())
    with ZipFile(path) as z:
        if sorted(files)!=sorted(z.namelist()) or any(z.read(k)!=v for k,v in files.items()):
            raise ValueError("Case bundle drift")
    print("Failure bundles",dict(Counter(r["path"].split("/")[0] for r in report)),
          "artifacts",len(files))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
