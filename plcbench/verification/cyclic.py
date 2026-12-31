"""Normalize single cyclic BOOL programs while keeping both raw engineering files."""
import re
import string
from xml.etree import ElementTree as ET


def _program(raw):
    if len(raw) > 1_000_000 or b"<!" in raw:
        raise ValueError("Unsupported program size or declarations")
    root = ET.fromstring(raw)
    for e in root.iter():
        e.tag = e.tag.rsplit("}", 1)[-1]
    pous = root.findall("types/pous/pou")
    configs = root.findall("instances/configurations/configuration")
    if len(pous) != 1 or pous[0].get("pouType") != "program" or len(configs) != 1:
        raise ValueError("Require one cyclic program and configuration")
    pou = pous[0]
    resources = configs[0].findall("resource")
    tasks = configs[0].findall("resource/task")
    instances = configs[0].findall(".//pouInstance")
    if (len(resources) != 1 or len(tasks) != 1 or len(instances) != 1
            or tasks[0].find("pouInstance") is not instances[0]
            or instances[0].get("typeName") != pou.get("name")
            or set(tasks[0].attrib) - {"name", "interval", "priority"}
            or root.findall(".//globalVars") or root.findall(".//addData")):
        raise ValueError("Unsupported task dependencies")
    interval = tasks[0].get("interval", "")
    if not re.fullmatch(r"PT\d+(?:\.\d+)?S", interval) or float(interval[2:-1]) <= 0:
        raise ValueError("Require a fixed positive cycle in seconds")
    symbols = {}
    for group in pou.find("interface"):
        for node in group:
            key = node.get("name", "")
            if (not re.fullmatch("[A-Za-z_][A-Za-z0-9_]*", key)
                    or key.lower() in {v.lower() for v in symbols}):
                raise ValueError("Invalid or duplicate PLC variable")
            symbols[key] = group.tag
    return root, pou, interval, symbols


def normalize(old, new):
    pair = [_program(raw) for raw in (old, new)]
    if pair[0][2] != pair[1][2]:
        raise ValueError("Different task intervals")
    names = {}
    roles = {}
    for _, _, _, symbols in pair:
        for name, role in symbols.items():
            if name in names:
                if roles[name] != role:
                    raise ValueError("Variable role changed")
            else:
                if len(names) >= 26 or name.lower() in {x.lower() for x in names}:
                    raise ValueError("Ambiguous variable mapping")
                names[name] = string.ascii_uppercase[len(names)]
                roles[name] = role
    converted = []
    for root, pou, _, symbols in pair:
        for item in pou.findall("interface/*/variable"):
            item.set("name", names[item.get("name")])
        for item in pou.findall("body/LD/*/variable"):
            if item.text not in symbols:
                raise ValueError("Undeclared variable")
            item.text = names[item.text]
        ld = pou.find("body/LD")
        for rail in ld.findall("rightPowerRail"):
            if not rail.findall("connectionPointIn/connection"):
                ld.remove(rail)
        root.remove(root.find("instances"))
        pou.set("pouType", "functionBlock")
        converted.append(ET.tostring(root))
    return converted, {"symbols": names, "period": pair[0][2]}
