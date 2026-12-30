"""Offline OpenPLC project intake. Interpret a restricted Boolean contract, never eval."""
import argparse
import ast
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil

from .ldcheck import compare
from .openplc import LD, Diagram, compile_rung, declarations
from .workspace import read, sha, write


def inventory(path):
    if not path.is_dir() or path.is_symlink():
        raise ValueError("Expected a project directory")
    files = {}
    for p in sorted(path.rglob("*")):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise ValueError("Refuse link or special file")
        if p.is_file():
            files[p.relative_to(path).as_posix()] = sha(p.read_bytes())
    return files


class Program(Diagram):
    """OpenPLC JSON LD, cyclic main, typed contacts and explicit external bits."""

    def __init__(self, raw, external=()):
        text = raw.decode()
        start = text.index("{")
        self.header = text[:start]
        self.body, end = json.JSONDecoder().raw_decode(text, start)
        self.footer = text[end:]
        if (self.body["name"] != "main" or not self.body["rungs"] or self.render() != raw
                or self.footer.strip() != "END_PROGRAM"):
            raise ValueError("Require lossless main.ld")
        header = re.sub(r"\(\*.*?\*\)", "", self.header, flags=re.S)
        # MX is an internal address unless explicitly made external.
        header = re.sub(r" AT %MX\d+\.\d+", "", header)
        self.inputs, self.retained, self.types = declarations(header)
        if (len(set(external)) != len(external) or any(
                self.types.get(x) != "BOOL" or x in self.inputs + self.retained for x in external)):
            raise ValueError("Invalid external bit list")
        self.inputs.extend(external)
        self.state = tuple(x for x in self.types if x not in self.inputs)
        if len(self.inputs) > 8 or len(self.state) > 10 or len(self.retained) > 5:
            raise ValueError("Exhaustive verification size limit")
        self.inferred, self.plans, self.dependencies = [], [], []
        for i, rung in enumerate(deepcopy(self.body["rungs"]), 1):
            try:
                for node in rung["nodes"]:
                    if node["type"] in ("contact", "coil"):
                        v = node["data"]["variable"]
                        if "type" not in v and self.types.get(v["name"]) == "BOOL":
                            v["type"] = {"value": "BOOL"}
                            self.inferred.append([i, v["name"]])
                plan = compile_rung(rung, self.types, self.inputs)
            except (KeyError, ValueError, TypeError, IndexError) as e:
                raise ValueError(f"Rung {i}: {e}") from e
            self.plans.append(plan)
            self.dependencies.append(dict(write=plan[-2][1], reads=[
                v for k, v, _, _ in plan if k == "contact"]))
        written = {n for p in self.plans for k, n, _, _ in p if k in ("coil", "block")}
        if set(self.state) != written:
            raise ValueError("Declare read-only bits explicitly: " + str(sorted(set(self.state)-written)))


def expression(node, known, state):
    """Build an interpreter from whitelisted syntax. All operands are Boolean."""
    sub = lambda n: expression(n, known, state)
    if isinstance(node, ast.Name) and node.id in known:
        return lambda now, old: now[node.id]
    if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id == "prev" and node.attr in state):
        return lambda now, old: old[node.attr]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        child = sub(node.operand)
        return lambda now, old: not child(now, old)
    if isinstance(node, ast.BoolOp):
        combine = all if isinstance(node.op, ast.And) else any
        terms = list(map(sub, node.values))
        return lambda now, old: combine(f(now, old) for f in terms)
    if (isinstance(node, ast.Compare) and len(node.ops) == 1
            and isinstance(node.ops[0], (ast.Eq, ast.NotEq))):
        a, b = sub(node.left), sub(node.comparators[0])
        return lambda now, old: (a(now, old) == b(now, old)) ^ isinstance(node.ops[0], ast.NotEq)
    raise ValueError("Invalid expression or unknown variable: " + ast.unparse(node))


def compile_spec(graph, equations, overrides):
    if not overrides.keys() <= set(graph.state):
        raise ValueError("Unknown output override")
    known = set(graph.inputs)
    steps = []
    for name, text in equations:
        if name in known or name not in graph.state:
            raise ValueError("Duplicate or unknown assignment " + name)
        source = overrides.get(name, text)
        if not isinstance(source, str) or len(source) > 1000:
            raise ValueError("Invalid Boolean expression")
        steps.append((name, expression(ast.parse(source, mode="eval").body, known, graph.state)))
        known.add(name)
    if known != set(graph.types):
        raise ValueError("Missing state equation")

    def scan(old, inputs):
        now = dict(inputs)
        for name, evaluate in steps:
            now[name] = evaluate(now, old)
        return {k: now[k] for k in graph.state}
    return scan


class Package:
    def __init__(self, src, spec):
        self.src, self.spec = Path(src), spec
        self.files = inventory(self.src)
        task, = (cfg := read(self.src / "project.json")["data"]["configuration"]["resource"])["tasks"]
        inst, = cfg["instances"]
        if (inst["program"], inst["task"], task["triggering"], task["interval"]) != (
                "main", task["name"], "Cyclic", "T#20ms") or cfg.get("globalVariables"):
            raise ValueError("Require one 20 ms cyclic task without globals")
        self.raw = (self.src / LD).read_bytes()
        self.graph = Program(self.raw, spec.get("external", []))
        if sha(self.raw) != spec["ld_sha256"]:
            raise ValueError("Contract is for a different program")
        self.before = compile_spec(self.graph, spec["scan"], {})
        self.jobs = {}
        for name, job in spec["tasks"].items():
            if not job["ticket"].strip() or not job["change"]:
                raise ValueError("Empty task")
            self.jobs[name] = compile_spec(self.graph, spec["scan"], job["change"])
        if not self.jobs:
            raise ValueError("No tasks")

    def grade(self, graph, task=None):
        fn = self.before if task is None else self.jobs[task]
        return compare(lambda prev, inputs, _: fn(prev, inputs), graph)

    def inspect(self):
        baseline = self.grade(self.graph)
        if not baseline["passed"]:
            raise ValueError("Original disagrees with specification: " + str(baseline["counterexample"]))
        tasks = {k: self.grade(self.graph, k) for k in self.jobs}
        if any(r["passed"] for r in tasks.values()):
            raise ValueError("Change with no observable effect")
        g = self.graph
        return dict(files=self.files, source=self.spec["source"], inputs=g.inputs, state=list(g.state),
                    inferred=g.inferred, dependencies=g.dependencies, baseline=baseline, tasks=tasks)

    def reset(self, dest):
        if dest.resolve().is_relative_to(self.src.resolve()) or inventory(self.src) != self.files:
            raise ValueError("Unsafe destination or source drift")
        shutil.copytree(self.src, dest, symlinks=True)
        if inventory(dest) != self.files:
            raise ValueError("Reset altered bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("spec", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    package = Package(args.project, read(args.spec))
    result = package.inspect()
    if args.out.resolve().is_relative_to(package.src.resolve()):
        raise ValueError("Output must be outside source")
    args.out.mkdir(parents=True, exist_ok=False)
    package.reset(args.out / "project")
    write(args.out / "spec.json", package.spec)
    write(args.out / "report.json", result)
    print(json.dumps(dict(tasks=len(package.jobs), original=result["baseline"]["passed"])))


if __name__ == "__main__":
    main()
