"""Adapt one small PLCopen LD function block per revision to a versioned task."""
import hashlib
import io
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from . import VERSION
from .logic import Analysis, equal

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "PLChange-Exp5D.zip"
ARCHIVE_SHA = "e3a3bb3ce03fca1bce31cb182fa06d23d8d5a994a3e2b04496901c33dc872fd1"
FILES = ("old.xml", "new.xml", "source.json")
GOAL = "Audit a live update and submit report.json with a verdict and reproducible evidence."
RULES = {
    "semantics": "Boolean, all zero initially, XML coil order, immediate writes. Bit 0 is first input.",
    "switch": "Nonempty shared history. Reject removed locals, retain same names, initialize additions to zero.",
    "comparison": "At each subsequent scan end compare switched outputs with NEW from startup.",
    "deliverable": "report.json: risk + differing trace, preserved + exhaustive closure, rejected + removed coils",
    "pass": "Correct verdict, recomputed evidence, matching tool record and artifact.",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
                    encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def xml_ld(raw):
    """Fail closed outside the straight, parallel-contact Exp4 XML subset."""
    if len(raw) > 1_000_000 or b"<!" in raw:
        raise ValueError("Unsupported XML declarations or size")
    root = ET.fromstring(raw)
    for el in root.iter():
        el.tag = el.tag.rsplit("}", 1)[-1]
    pous = root.findall("./types/pous/pou")
    if len(pous) != 1 or pous[0].get("pouType") != "functionBlock" or root.findall(".//configuration"):
        raise ValueError("Require a single function block without runtime configuration")
    pou = pous[0]
    if len(pou.findall("interface")) != 1 or len(pou.findall("body/LD")) != 1:
        raise ValueError("Expected one LD body and an interface")
    groups = {"inputVars": "", "outputVars": "", "localVars": ""}
    for group in pou.find("interface"):
        if group.tag not in groups or group.attrib:
            raise ValueError("Unsupported variable section")
        for v in group:
            name = v.get("name", "")
            if (v.tag != "variable" or set(v.attrib) != {"name"} or not re.fullmatch("[A-Z]", name)
                    or v.find("type/BOOL") is None or len(v) != 1 or len(v[0]) != 1):
                raise ValueError("Only uninitialized single-letter BOOL variables supported")
            groups[group.tag] += name
    pins = "".join(groups.values())
    if len(pins) != len(set(pins)):
        raise ValueError("Duplicate variables")
    paths, wires, seen, rows = {}, {}, set(), []
    for n in pou.find("body/LD"):
        i = n.get("localId")
        parents = [v.get("refLocalId") for v in n.findall("connectionPointIn/connection")]
        if (not i or i in seen or not set(parents) <= seen or n.get("edge", "none") != "none"
                or n.get("storage", "none") != "none" or n.get("executionOrderId", "0") != "0"
                or n.get("negated", "false") not in ("true", "false")):
            raise ValueError("Unsupported node semantics or order")
        seen.add(i)
        var = n.findtext("variable", "")
        if n.tag == "leftPowerRail" and not parents:
            paths[i] = ""
        elif (n.tag == "contact" and len(parents) == 1 and parents[0] in paths
              and len(var) == 1 and var in pins):
            paths[i] = paths[parents[0]] + (var.lower() if n.get("negated") == "true" else var)
        elif (n.tag == "coil" and parents and n.get("negated") != "true"
              and all(paths.get(p) for p in parents)):
            rows.append(" ".join([var] + [paths[p] for p in parents]))
            wires[i] = var
        elif n.tag == "rightPowerRail" and len(parents) == 1 and parents[0] in wires:
            continue
        else:
            raise ValueError(f"Unsupported LD node or wiring: {n.tag}")
    if set(wires.values()) != set(groups["outputVars"] + groups["localVars"]):
        raise ValueError("Every output and local must have one coil")
    return groups["inputVars"], groups["outputVars"], ";".join(rows)


def archived():
    """Match by normalized code in either direction. Do not load archive answers."""
    raw = ARCHIVE.read_bytes()
    if sha(raw) != ARCHIVE_SHA:
        raise ValueError("Unknown archive")
    with ZipFile(io.BytesIO(raw)) as z:
        base = "PLChange-Bench-v1/"
        tasks = list(map(json.loads, z.read(base + "data/T2.jsonl").splitlines()))
        exp = z.read(base + "archive/PLChange-Exp4.zip")
    with ZipFile(io.BytesIO(exp)) as z:
        index = {}
        for p in json.loads(z.read("PLChange/pairs.json")):
            for switch in (0, 1):
                code = (p["old"], p["new"])
                index.setdefault((p["I"], p["O"], code[switch], code[1 - switch]), (p, switch))
        entries = {}
        for t in tasks:
            key = t["I"], t["O"], t["old"], t["new"]
            p, j = index[key]
            names = [f"PLChange/xml/FB{p['id']:03}{k}.xml" for k in (j, 1 - j)]
            source = {
                "id": t["id"], "group": t["group"], "split": t["split"],
                "source": "KeyCOrigin/PLChange@1c18df2 Exp5D/Exp4 " + " -> ".join(names),
                "archive_sha256": ARCHIVE_SHA, "origin": p["origin"],
                "rights": ("PLChange synthetic example. Check redistribution terms before publication."
                           if p["origin"] == "synthetic" else
                           "Adapted from ESBMC-PLC v1.0.0 by P. Dantas, L. C. Cordeiro, W. Junior. "
                           "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ "
                           "https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0 "
                           "Normalized, transformed and converted to LD XML by PLChange."),
            }
            entries[t["id"]] = {"old.xml": z.read(names[0]), "new.xml": z.read(names[1]),
                                "source.json": (dump(source) + "\n").encode()}
    return entries


def manifest(files):
    source = json.loads(files["source.json"])
    if not isinstance(source, dict) or not all(isinstance(source.get(k), str) and source[k].strip()
            for k in ("source", "rights", "id", "group", "split")):
        raise ValueError("Provide source, rights, id, group and split")
    pair = files["old.xml"], files["new.xml"]
    mapping = {}
    if source.get("adapter") == "cyclic-bool-1":
        from .cyclic import normalize
        pair, mapping = normalize(*pair)
    elif source.get("adapter", "exp4") != "exp4":
        raise ValueError("Unknown XML adapter")
    old_i, old_o, old = xml_ld(pair[0])
    new_i, new_o, new = xml_ld(pair[1])
    if (old_i, old_o) != (new_i, new_o):
        raise ValueError("Incompatible interfaces")
    job = dict(I=old_i, O=old_o, old=old, new=new)
    Analysis(job)  # Verify material completeness and cold-start assumption.
    meta = dict(environment=VERSION, runtime="CPython >= 3.11, standard library", goal=GOAL,
                rules=RULES, files={k: sha(v) for k, v in files.items()}, source=source, job=job, **mapping)
    return dict(meta, version=sha(dump(meta).encode()))


def materials(directory):
    return {k: (directory / k).read_bytes() for k in FILES}


def create(files, dest):
    task = manifest(files)
    dest.mkdir(exist_ok=False, parents=True)
    for k in FILES:
        (dest / k).write_bytes(files[k])
    write(dest / "task.json", task)
    return task


def load(directory):
    task = manifest(materials(directory))
    if not equal(task, read(directory / "task.json")):
        raise ValueError("Task files or environment version do not match manifest")
    return task


def reset(package, work):
    task = load(package)
    if work.is_symlink() or package.resolve() == work.resolve():
        raise ValueError("Use a separate work directory")
    if work.exists() and any(work.iterdir()):
        marker = work / ".plcbench"
        known = {*FILES, "task.json", "report.json", ".plcbench"}
        if (not marker.is_file() or marker.read_text() != task["version"]
                or any(p.name not in known or not p.is_file() or p.is_symlink() or p.stat().st_nlink != 1
                       for p in work.iterdir())):
            raise ValueError("Will not overwrite unmanaged files")
    work.mkdir(exist_ok=True, parents=True)
    (work / "report.json").unlink(missing_ok=True)
    for k in (*FILES, "task.json"):
        (work / k).write_bytes((package / k).read_bytes())
    (work / ".plcbench").write_text(task["version"])
    return load(work)
