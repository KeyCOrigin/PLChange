"""Build and verify the embedded data for the standalone offline comparison page."""
import argparse
from html.parser import HTMLParser
import json
from zipfile import ZipFile

from plcbench.workspace import ROOT, dump, read

EV = ROOT/"evidence"
OUT = EV/"49-review"
HTML = OUT/"replay.html"


def datasets():
    result = []
    timing = read(EV/"43-first/summary.json")["results"]
    delta = read(EV/"47-deltas/report.json")
    for source, form in [("43","narrative"),("47","narrative"),("43","explicit"),("47","explicit")]:
        if source=="43":
            rows = timing[form]["methods"]
            names = [("无文本搜索","no_text_partition"),("语言规则","rule_partition"),
                     ("DeepSeek · low","low_partition")]
            data = [[label, [rows[name]["budget"][i] for i in (0,1,3,5)], rows[name]["writes"]]
                    for label,name in names]
            n = 18
        else:
            rows = delta[form+"_all"]["methods"]
            names = [("无文本搜索","no_text"),("增量规则","rule"),
                     ("DeepSeek · none","none"),("DeepSeek · low","low")]
            data = [[label,rows[name]["passed"],rows[name]["writes"][-1]] for label,name in names]
            n = 24
        result.append(dict(n=n,rows=data))
    return result


def cases():
    items = []
    with ZipFile(OUT/"cases.zip") as z:
        for t in json.loads(z.read("index.json")):
            prefix = t["path"]
            if "target" in t:
                query = json.loads(z.read(prefix+"ticket.json"))
                run = json.loads(z.read(prefix+"trace.json"))
                agent = "规则" if "rule_partition" in prefix else "DeepSeek low"
                events = []
                for e in run["events"]:
                    proof = e.get("proof",{})
                    if e["action"]=="invalid":
                        events.append(["读单","无有效配置","本轮扣一步"])
                    elif e["action"]=="probe":
                        events.append(["补测",e["choice"],f"末拍输出 {e['answer']}"])
                    elif proof["ok"]:
                        events.append(["验收",e["choice"],"全部可达状态通过"])
                    else:
                        events.append(["反例",e["choice"],f"{proof['trace']}　实际 {proof['got']}，要求 {proof['want']}"])
                title = f"{agent}  ·  {t['initial'] or '无效'} → {t['target']}"
                note = query["text"]
            else:
                r = json.loads(z.read(prefix+"replay/trace.json"))
                title = t["model"].capitalize()+"  ·  "+t["source"]+"  ·  "+r["result"]["id"][:5]
                note = "模型原始运行未通过。按首个动作被拒后接管的策略，保留之前的输入与版本。"
                events = []
                for actor,e in zip(r["actors"],r["result"]["events"],strict=True):
                    act = e["action"]
                    label = "模型" if actor=="proposer" else "规则"
                    action = ("测 "+", ".join(act["probe"])) if "probe" in act else f"v{act['base']} 翻转 {act['flip']}"
                    status = dict(tested="已补测",failed="未通过",duplicate_version="拒绝重复版本",
                                  invalid_probe="拒绝无效补测",verified="全部输入通过")[e["status"]]
                    if "counterexample" in e:
                        x,y = e["counterexample"]
                        status += f"　反例 {x} 应输出 {y}"
                    events.append([label,action,status])
            items.append(dict(title=title,note=note,steps=events,path=prefix))
    return sorted(items,key=lambda t:(0 if "c66848fb" in t["path"] else
                                     1 if "qwen-04838" in t["path"] else 2,t["path"]))


class Page(HTMLParser):
    def handle_starttag(self, tag, attrs):
        if tag in ("iframe","object","embed") or (tag in ("script","img","source") and "src" in dict(attrs)):
            raise ValueError("Expected self-contained artifact")


def check(save=False):
    view = HTML.read_text(encoding="utf-8")
    start = '<script type="application/json" id="records">'
    head, body = view.split(start)
    _, tail = body.split("</script>",1)
    data = dump(dict(groups=datasets(),cases=cases())).replace("<",r"\u003c")
    expected = head+start+data+"</script>"+tail
    if save:
        HTML.write_text(expected,encoding="utf-8")
    if HTML.read_text(encoding="utf-8")!=expected:
        raise ValueError("Embedded report data drift")
    parser = Page()
    parser.feed(expected)
    parser.close()
    print("Offline comparison verified against recorded budgets and every failure bundle.")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
