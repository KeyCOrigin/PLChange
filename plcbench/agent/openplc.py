"""Read and edit the pinned OpenPLC Editor LD subset. No runtime or device access."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re

from ..core import equal
from ..core.data import ROOT, read, sha

FIXTURES = ROOT / "fixtures/openplc"
LD = Path("pous/programs/main.ld")
FLIP = {"default": "negated", "negated": "default"}


def declarations(header):
    lines = iter(line.strip() for line in header.splitlines() if line.strip())
    if next(lines, "") != "PROGRAM main":
        raise ValueError("Require PROGRAM main")
    inputs, retained, types = [], [], {}
    for line in lines:
        if line not in ("VAR_INPUT", "VAR_OUTPUT", "VAR", "VAR RETAIN"):
            raise ValueError("Unsupported variable section")
        for decl in lines:
            if decl == "END_VAR":
                break
            m = re.fullmatch(r"(\w+) : (BOOL|R_TRIG)(?: AT %([IQ])X\d+\.\d+)?(?: := (TRUE|FALSE))?;",
                             decl, flags=re.I)
            if not m:
                raise ValueError(f"Unsupported declaration {decl}")
            name, kind, address, initial = m.groups()
            if name in types or (initial == "TRUE" and line != "VAR_INPUT"):
                raise ValueError("Duplicate or nonzero local declaration")
            types[name] = kind.upper()
            if line == "VAR_INPUT" or address == "I":
                inputs.append(name)
            if line == "VAR RETAIN":
                retained.append(name)
        else:
            raise ValueError("Unclosed section")
    return inputs, retained, types


def compile_rung(rung, types, inputs):
    """Require a directed ladder in topological order with one terminal coil."""
    nodes = rung["nodes"]
    ids = {node["id"]: i for i, node in enumerate(nodes)}
    if not nodes or len(ids) != len(nodes):
        raise ValueError("Missing or duplicate nodes")
    parents = [[] for _ in nodes]
    children = Counter()
    for edge in rung["edges"]:
        a, b = ids[edge["source"]], ids[edge["target"]]
        if a >= b or a in parents[b]:
            raise ValueError("Cyclic, unordered or duplicate wire")
        for side, index in (("source", a), ("target", b)):
            pin = edge[side + "Handle"]
            if pin not in {h["id"] for h in nodes[index]["data"]["handles"] if h["type"] == side}:
                raise ValueError("Invalid pin")
        parents[b].append(a)
        children[a] += 1

    plan = []
    for i, node in enumerate(nodes):
        kind, d = node["type"], node["data"]
        variant = d.get("variant")
        name = d["variable"]["name"]
        if i in (0, len(nodes) - 1):
            if kind != "powerRail" or variant != ("left" if i == 0 else "right"):
                raise ValueError("Bad rails")
        elif kind == "parallel":
            variant = d["type"]
            if variant not in ("open", "close"):
                raise ValueError("Unknown parallel node")
        elif kind in ("contact", "coil", "block"):
            expected = "R_TRIG" if kind == "block" else "BOOL"
            if types.get(name) != expected or d["variable"]["type"]["value"].upper() != expected:
                raise ValueError("Unbound or mistyped variable")
            if kind == "block":
                variant = variant["name"]
                if variant != expected or d["executionControl"]:
                    raise ValueError("Unsupported block")
            elif kind == "contact" and variant not in FLIP:
                raise ValueError("Unsupported contact")
            elif kind == "coil" and (i != len(nodes)-2 or name in inputs
                                     or variant not in ("default", "set", "reset")):
                raise ValueError("Invalid coil")
        else:
            raise ValueError(f"Unsupported node {kind}")
        incoming = 0 if i == 0 else 2 if kind == "parallel" and variant == "close" else 1
        outgoing = 0 if i == len(nodes)-1 else 2 if kind == "parallel" and variant == "open" else 1
        if (len(parents[i]), children[i]) != (incoming, outgoing):
            raise ValueError("Disconnected or ambiguous ladder")
        plan.append((kind, name, variant, tuple(parents[i])))
    if len(nodes) < 3 or nodes[-2]["type"] != "coil":
        raise ValueError("Expected single terminal coil")
    return plan


class Diagram:
    def __init__(self, raw):
        text = raw.decode("utf-8")
        start = text.index("{")
        self.header = text[:start]
        self.body, end = json.JSONDecoder().raw_decode(text, start)
        self.footer = text[end:]
        if (self.footer.strip() != "END_PROGRAM" or self.body["name"] != "main"
                or not self.body["rungs"] or self.render() != raw):
            raise ValueError("Unsupported program or lossy reserialization")
        self.inputs, self.retained, self.types = declarations(self.header)
        self.state = tuple(k for k in self.types if k not in self.inputs)
        self.plans = [compile_rung(r, self.types, self.inputs) for r in self.body["rungs"]]

    def render(self):
        body = json.dumps(self.body, indent=2, ensure_ascii=False, allow_nan=False)
        return (self.header + body + self.footer).encode("utf-8")

    def scan(self, state, vector):
        values = dict(zip(self.state, state, strict=True))
        values.update(zip(self.inputs, vector, strict=True))
        for plan in self.plans:
            wires = []
            for kind, name, variant, parents in plan:
                power = not parents or any(wires[i] for i in parents)
                if kind == "contact":
                    power = power and (values[name] ^ (variant == "negated"))
                elif kind == "block":
                    values[name], power = power, power and not values[name]
                elif kind == "coil":
                    if variant == "default":
                        values[name] = power
                    elif power:
                        values[name] = variant == "set"
                wires.append(power)
        return tuple(values[k] for k in self.state)

    def contacts(self, output):
        for i, rung in enumerate(self.body["rungs"], 1):
            if self.plans[i-1][-2][1] == output:
                for j, node in enumerate(rung["nodes"]):
                    if node["type"] == "contact":
                        yield f"r{i}n{j}", node["data"]


class Project:
    """An immutable original plus a list of permitted changes, outside the worktree."""

    def __init__(self, name):
        self.name = name
        self.job = read(FIXTURES / "jobs.json")[name]
        self.src = FIXTURES / name / "project"
        self.files = {Path(k).relative_to("project"): v["sha256"] for k, v in
                      read(FIXTURES / "sources.json")[name]["files"].items() if k.startswith("project/")}
        self.original = (self.src / LD).read_bytes()
        if sha(self.original) != self.files[LD]:
            raise ValueError("Modified original LD")
        self.template = Diagram(self.original)
        self.output = self.job["output"]
        self.sites = dict(self.template.contacts(self.output))
        self.bindings = {}
        for rung in self.template.body["rungs"]:
            for n in rung["nodes"]:
                if n["type"] == "contact":
                    var = n["data"]["variable"]
                    self.bindings[var["name"]] = var
        if not self.sites:
            raise ValueError("No editable contacts")
        self.reopen(self.src)

    def reopen(self, directory):
        """Validate all project bytes, including the exact scope of every cumulative edit."""
        if directory.is_symlink() or any(p.is_symlink() for p in directory.rglob("*")):
            raise ValueError("No symlinks in project")
        contents = {p.relative_to(directory): p.read_bytes()
                    for p in directory.rglob("*") if p.is_file()}
        if (contents.keys() != self.files.keys() or
                any(sha(buf) != self.files[k] for k, buf in contents.items() if k != LD)):
            raise ValueError("Project file outside edit scope")
        cfg = json.loads(contents[Path("project.json")])["data"]["configuration"]["resource"]
        task, = cfg["tasks"]
        instance, = cfg["instances"]
        if (instance["program"], instance["task"], task["triggering"], task["interval"]) != (
                "main", task["name"], "Cyclic", "T#20ms"):
            raise ValueError("Task binding changed")
        graph = Diagram(contents[LD])
        current = dict(graph.contacts(self.output))
        if current.keys() != self.sites.keys():
            raise ValueError("Changed contact sites")
        # Reconstruct the only allowed bytes from the pinned template, never mask whole nodes.
        allowed = deepcopy(self.template)
        for key, data in allowed.contacts(self.output):
            found = current[key]
            data["variant"] = found["variant"]
            if self.job["allow_rebind"]:
                data["variable"] = self.bindings[found["variable"]["name"]]
        if allowed.render() != contents[LD]:
            raise ValueError("Change outside approved fields")
        return graph

    def actions(self, graph):
        for site, data in graph.contacts(self.output):
            yield dict(site=site, variant=FLIP[data["variant"]])
            if self.job["allow_rebind"]:
                for name in sorted(self.bindings):
                    if name != data["variable"]["name"]:
                        yield dict(site=site, bind=name)

    def edit(self, graph, action):
        if not any(equal(action, a) for a in self.actions(graph)):
            raise ValueError("Operation is not in the edit menu")
        result = deepcopy(graph)
        data = dict(result.contacts(self.output))[action["site"]]
        if "variant" in action:
            data["variant"] = action["variant"]
        else:
            data["variable"] = self.bindings[action["bind"]]
        return result.render()
