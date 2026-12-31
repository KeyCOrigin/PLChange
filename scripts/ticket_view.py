"""Build a self-contained Chinese comparison from the sealed events. No upstream XML."""
import argparse
from pathlib import Path

from scripts.ticket_crosscheck import EV, STAGES, read, unpack, dump

OUT=EV/"73-review"
TOPICS={
    "HalfBROT-16":"接口引用未赋值", "HalfBROT-114":"手动回零中断后的焦点状态",
    "IAG50cm-15":"镜盖停止条件", "IAG50cm-109":"上电期间停泊指令丢失",
    "MONETRoof-8":"方向异常信号", "MONETRoof-9":"计数器消抖时间",
    "MONETS-58":"油位阈值与采样噪声", "MONETcommon-8":"错误状态与停泊分支",
    "MONETcommon-21":"边界比较与拼写", "MONETcommon-246":"跟踪开始时的偏移突变",
    "HalfBROT-136":"回零启动后的同周期复位", "HalfBROT-152":"回零中断后目标丢失",
    "IAG50cm-69":"复位与上电指令重叠", "IAG50cm-57":"中途取消时仍记录成功",
    "IAG50cm-187":"停泊过程中出现状态滞留", "MONETcommon-96":"上电期间停止未完成",
    "MONETcommon-156":"冷启动时的状态检查", "MONETcommon-10":"面板开合控制",
    "struckig-9":"基准程序的维度参数"
}


def dataset():
    cases=[]
    sources={s["id"]:s for s in read(OUT/"sources.json")}
    extra={r["id"]:r["runs"] for r in unpack(EV/"70-repair/records.json.gz")}
    budgets={r["id"]:r for r in unpack(EV/"72-budget/records.json.gz")}
    for phase,folder in (("later",EV/"71-transfer"),("original",STAGES["first"])):
        records={r["id"]:r["runs"] for r in unpack(folder/"records.json.gz")}
        for t in read(folder/"intake.json"):
            if t["reason"]!="admitted":
                continue
            uid=t["id"]
            code=uid.split("--")[1]
            raw={**records[uid],**extra.get(uid,{}),**budgets[uid]["runs"]}
            selected={}
            for name in ("preflight","agent_witness","local_witness","agent_binary","model_after","probe",
                         "local_first","model_first","continue","extend"):
                selected[name]=[{k:v for k,v in e.items() if k in
                                ("type","file","line","value","digest","bad","shown","checked","result","query")}
                                for e in raw[name]]
            if selected["preflight"][-1]["result"]=="passed" and len(selected["preflight"])>3:
                raise ValueError("Budget drift")
            cases.append(dict(uid=uid,code=code,topic=TOPICS[code],phase=phase,files=t["files"],
                              sites=[[s["file"],s["line"]] for s in t["accept"]],
                              source=sources[uid],flags=budgets[uid]["quality"],runs=selected))
    if len(cases)!=19 or len({c["uid"] for c in cases})!=19:
        raise ValueError("Expected 19 distinct tickets")
    return cases


def check(save=False):
    path=OUT/"replay.html"
    payload=dataset()
    template=Path(__file__).with_name("ticket_replay.html").read_text()
    html=template.replace("__CASES__",dump(payload).replace("<",r"\u003c"))
    if save:
        path.write_text(html)
    if path.read_text()!=html:
        raise ValueError("Replay page is stale")
    print("Offline viewer:",len(payload),"cases",sum(len(c["runs"]) for c in payload),"histories")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
