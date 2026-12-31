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
    "struckig-9":"基准程序的维度参数",
    "TwinCAT_3_Lib-20":"HTTP 流的边界条件",
    "PLC_JobManagementFramework-19":"中止父任务时子执行器仍在工作",
    "PLC_JobManagementFramework-27":"批处理容器复位未完成",
    "AixOCAT-98":"PID 控制器的积分饱和处理",
    "TcOpen-699":"输入对话框的状态切换", "TcOpen-712":"导出组件配置",
    "TcOpen-730":"分离器的出箱传感器", "TcLog-4":"同周期多条日志未落盘",
    "TwinCat-Dynamic-Collections-3":"树映射删除后的平衡",
    "TwinCat-Dynamic-Collections-21":"有序哈希映射故障",
    "lcls-twincat-common-components-32":"功率表读数从伏改为毫伏",
    "lcls-twincat-motion-78":"轴错误时的 PMPS 处理",
    "lcls-twincat-motion-197":"运动状态机卡住",
    "lcls-twincat-vacuum-22":"更新真空计模块及日志"
}


def records(stage):
    return {r["id"]:r["runs"] for r in unpack(EV/stage/"records.json.gz")}


def history(arm,events):
    masked=arm.startswith(("deepseek_","qwen_")) or arm=="old_operands"
    keys=("type","file","line","value","digest","shown","checked","result","query")
    # The unfiltered failure is retained by the judge only, never as a display fallback.
    if not masked:
        keys+=("bad",)
    return [{k:v for k,v in e.items() if k in keys} for e in events]


def dataset():
    cases=[]
    sources={s["id"]:s for s in read(OUT/"sources.json")}
    extra=records("70-repair")
    budgets=records("72-budget")
    fixed=records("77-repair")
    masks={r["id"]:r["ablations"]["old_operands"] for r in unpack(EV/"78-stress/records.json.gz")["real"]}
    models=records("79-redacted")
    visibility={r["id"]:r for r in read(EV/"81-review/visibility.json")["cases"]}
    diagnostic={r["id"]:r for stage in ("75-gap","81-review") for r in unpack(EV/stage/"records.json.gz")}
    controls={r["id"]:r for r in unpack(EV/"81-review/controls.json.gz")}
    flags={r["id"]:[flag for s in r["sites"] for flag in s["flags"]] for r in read(EV/"76-scope/alignment.json")}
    regular=("preflight","agent_witness","local_witness","agent_binary","model_after","probe",
             "local_first","model_first","continue","extend")
    for phase,folder in (("later",EV/"71-transfer"),("original",STAGES["first"]),("holdout",EV/"80-transfer")):
        runs=records(folder)
        for t in read(folder/"intake.json"):
            if t["reason"]!="admitted":
                continue
            uid=t["id"]
            code=uid.split("--")[1]
            if phase=="holdout":
                selected=dict(runs[uid])
                selected["preflight"]=selected.pop("baseline")
                src=dict(issue=t["issue"],change="https://github.com/"+t["repo"]+"/commit/"+t["commit"])
                if "pull" in t:
                    src["pull"]="https://github.com/"+t["repo"]+"/pull/"+str(t["pull"])
                warnings=[f for a in t["accept"] for f in a["flags"]]
            else:
                raw={**runs[uid],**extra.get(uid,{}),**budgets[uid]}
                selected={m:raw[m] for m in regular}
                selected.update(methods=fixed[uid]["methods"],no_text=fixed[uid]["no_text"],
                                old_operands=masks[uid])
                for m,events in models[uid].items():
                    if m!="local":
                        selected[m]=[masks[uid][0],*events]
                src=sources[uid]
                warnings=flags[uid]
            if len(selected["preflight"])>3:
                raise ValueError("Budget drift")
            diag=diagnostic[uid]
            cases.append(dict(uid=uid,code=code,topic=TOPICS[code],phase=phase,files=t["files"],
                         sites=[[s["file"],s["line"]] for s in t["accept"]],source=src,
                         flags=sorted(set(warnings)),kind=controls[uid]["kind"],
                         rank=diag["first_legal_solution"],reason=diag["reason"],
                         visibility=visibility.get(uid),runs={m:history(m,es) for m,es in selected.items()}))
    if len(cases)!=33 or len({c["uid"] for c in cases})!=33:
        raise ValueError("Expected 33 distinct tickets")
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
