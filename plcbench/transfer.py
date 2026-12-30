"""Pinned whole-program Boolean replays for the second set of cross-repository tests."""
from copy import deepcopy
import json
from pathlib import Path
import re

from .openplc import Diagram, Project, LD, compile_rung, declarations
from .workspace import ROOT, read, sha

DATA = ROOT / "fixtures/transfer"


def specification(task, prev, inputs, changed):
    """Explicit scan equations. Only the grader knows these functions."""
    group = task.split("-")[0]
    change = task if changed else None
    if group == "station":
        beam, good, bad = (inputs[k] for k in ("beam_clear", "pass_flag", "fail_flag"))
        return dict(green_out=beam and (not bad if change == "station-green" else good),
                    red_out=(not beam and not bad) if change == "station-red" else (beam and bad))
    if group == "garage":
        top, bottom, remote = (inputs[k] for k in ("top_limit", "bottom_limit", "remote_open"))
        op, close, stop = (inputs[k] for k in ("open_pb", "close_pb", "stob_pb"))
        up = (op or prev["motor_up"] or remote) and not (stop or top or prev["motor_down"])
        down = ((close and prev["ready"]) or prev["motor_down"]) and not (stop or bottom or up)
        ready = (prev["ready"] or not (op or close or remote or stop)) and not (up or down)
        return dict(motor_up=up, motor_down=down, ready=ready, shut_lamp=bottom,
                    open_lamp=not remote if change == "garage-remote" else top,
                    ajar_lamp=(top and bottom) if change == "garage-ajar" else not (top or bottom))
    if group == "logic":
        a, b, c, d = (inputs["S"+str(i)] for i in range(1, 5))
        return dict(H1_Und=a and b, H3_Nicht=not a,
                    H2_Oder=c or (not b if change == "logic-route" else d),
                    H4_Kombi=((not a and not b) or not c) if change == "logic-panel" else (a and b or c))
    if group == "vote":
        a, b, c = inputs["S1"], inputs["S2"], inputs["S3"]
        votes = (not a, b, not c) if change == "vote-majority" else (a, b, c)
        return dict(H1_Licht=(a == b) if change == "vote-equal" else (a != b),
                    H2_Mehrheit=sum(votes) >= 2)
    if group == "memory":
        start, run = inputs["S1_Ein"], inputs["S0_Aus"]
        a, b = prev["K1_Motor"], prev["K2_Motor"]
        return dict(K1_Motor=(not run and (not start or a)) if change == "memory-off" else run and (start or a),
                    K2_Motor=(not start or (not run and b)) if change == "memory-on" else start or (run and b))
    raise ValueError(task)


class FieldDiagram(Diagram):
    def __init__(self, raw, group):
        text = raw.decode()
        pos = text.index("{")
        self.header = text[:pos]
        self.body, end = json.JSONDecoder().raw_decode(text, pos)
        self.footer = text[end:]
        if self.render() != raw or self.body["name"] != "main" or self.footer.strip() != "END_PROGRAM":
            raise ValueError("Noncanonical LD")
        # Treat the three garage MX bits and two station flag registers as externally driven.
        decl = re.sub(r"\(\*.*?\*\)", "", self.header)
        if group == "garage":
            decl = decl.replace("%MX", "%IX")
        self.inputs, self.retained, self.types = declarations(decl)
        if group == "station":
            self.inputs.extend(["pass_flag", "fail_flag"])
        self.state = tuple(k for k in self.types if k not in self.inputs)
        rungs = self.body["rungs"]
        self.inferred = []
        if group == "garage":
            rungs = deepcopy(rungs)
            for i, rung in enumerate(rungs, 1):
                for n in rung["nodes"]:
                    if n["type"] not in ("contact", "coil"):
                        continue
                    var = n["data"]["variable"]
                    if "type" not in var and self.types.get(var["name"]) == "BOOL":
                        self.inferred.append([i, var["name"]])
                        var["type"] = {"value": "BOOL"}
        self.plans = [compile_rung(r, self.types, self.inputs) for r in rungs]


class Trial(Project):
    def __init__(self, task):
        self.task = task
        self.group, self.output, rebind, ticket = read(DATA / "jobs.json")[task]
        self.job = dict(output=self.output, allow_rebind=rebind, ticket=ticket)
        self.name = self.expected
        self.src = DATA / self.group / "project"
        source = read(DATA / "sources.json")[self.group]
        self.files = {Path(k).relative_to("project"): v["sha256"]
                      for k, v in source["files"].items() if k.startswith("project/")}
        self.original = (self.src / LD).read_bytes()
        if sha(self.original) != self.files[LD]:
            raise ValueError("Modified source ladder")
        self.template = FieldDiagram(self.original, self.group)
        self.sites = dict(self.template.contacts(self.output))
        self.bindings = {node["data"]["variable"]["name"]: node["data"]["variable"]
                         for rung in self.template.body["rungs"] for node in rung["nodes"]
                         if node["type"] == "contact"}
        if not self.sites:
            raise ValueError("No edits")
        self.reopen(self.src)

    def expected(self, prev, inputs, changed):
        return specification(self.task, prev, inputs, changed)

    def reopen(self, directory):
        paths = list(directory.rglob("*"))
        if directory.is_symlink() or any(p.is_symlink() for p in paths):
            raise ValueError("Symlink in worktree")
        files = {p.relative_to(directory): p.read_bytes() for p in paths if p.is_file()}
        if files.keys() != self.files.keys() or any(sha(files[p]) != self.files[p] for p in files if p != LD):
            raise ValueError("Modified project files")
        cfg = json.loads(files[Path("project.json")])["data"]["configuration"]["resource"]
        task, = cfg["tasks"]
        inst, = cfg["instances"]
        if (inst["program"], inst["task"], task["triggering"], task["interval"]) != (
                "main", task["name"], "Cyclic", "T#20ms"):
            raise ValueError("Invalid task configuration")
        graph = FieldDiagram(files[LD], self.group)
        allowed = deepcopy(self.template)
        sites = dict(graph.contacts(self.output))
        if self.sites.keys() != sites.keys():
            raise ValueError("Edit scope changed")
        for key, data in allowed.contacts(self.output):
            data["variant"] = sites[key]["variant"]
            if self.job["allow_rebind"]:
                data["variable"] = self.bindings[sites[key]["variable"]["name"]]
        if allowed.render() != files[LD]:
            raise ValueError("Out of scope edit")
        return graph
