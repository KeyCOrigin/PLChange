"""Pin, select and verify the first untouched-repository XML run."""
import argparse
from collections import defaultdict
from pathlib import Path
import subprocess
from xml.etree.ElementTree import ParseError
from xml.parsers.expat import ExpatError

from plcbench.workspace import ROOT, read, sha, write
from plcbench.slices import generate
from scripts.build_feeds import OUT, DATA, materialize, check
from scripts.agent_xml import run

BLIND = ROOT / "evidence/36-blind"
FILES = ROOT / "fixtures/holdout"
REGISTRY = OUT / "reserve.json"
SOURCES = ["plcbench/" + x + ".py" for x in ("slices", "repair_xml", "feedback", "router", "workspace")]
SOURCES += ["scripts/" + x + ".py" for x in ("build_feeds", "agent_xml", "sealed_xml")]
SOURCES += ["evidence/31-corpus/reserve.json", "evidence/31-corpus/tasks.json"]


def freeze():
    return {k: sha((ROOT/k).read_bytes()) for k in SOURCES}


def collect(clones):
    items, failures = {}, {}
    prior = {x["blob"] for x in read(DATA / "sources.json").values()}
    if set(read(REGISTRY)) & {s["repository"] for s in read(DATA/"sources.json").values()}:
        raise ValueError("Duplicate repository")
    FILES.mkdir(exist_ok=False)
    for repo, entry in sorted(read(REGISTRY).items()):
        owner = repo.split("/")[0]
        clone = clones / owner
        commit = entry["commit"]
        if not clone.exists():
            subprocess.run(["git", "clone", "--filter=blob:none", "--no-checkout", "--depth=1", "-q",
                            f"https://github.com/{repo}.git", str(clone)], check=True)
        def git(*args):
            return subprocess.check_output(["git", "-C", clone, *args])
        paths = git("ls-tree", "--name-only", commit).decode().splitlines()
        license_path = next((k for k in paths if k.lower() in ("license", "license.md", "license.txt")), None)
        license_bytes = git("show", f"{commit}:{license_path}") if license_path else b""
        for i, (name, expected) in enumerate(sorted(entry["files"].items()), 1):
            key = f"{owner}/{i}.xml"
            if b"permission is hereby granted" not in license_bytes.lower():
                failures[key] = "missing MIT notice"
                continue
            if expected in prior or git("rev-parse", commit+":"+name).decode().strip() != expected:
                failures[key] = "duplicate or source mismatch"
                continue
            raw = git("show", commit+":"+name)
            try:
                list(generate(raw, []))
            except (ValueError, ParseError, ExpatError) as exc:
                failures[key] = type(exc).__name__ + ": " + str(exc)[:100]
                continue
            prior.add(expected)
            (FILES/owner).mkdir(exist_ok=True)
            (FILES/owner/"LICENSE").write_bytes(license_bytes)
            (FILES/key).write_bytes(raw)
            items[key] = dict(repository=repo, commit=commit, license="MIT", path=name, blob=expected,
                              license_digest=sha(license_bytes), sha256=sha(raw))
    write(FILES/"sources.json", items)
    write(BLIND/"rejected.json", failures)


def select():
    train = read(OUT / "tasks.json")
    templates = {x["template"] for x in train}
    pairs = {(x["template"], tuple(x["target"])) for x in train}
    groups = defaultdict(list)
    for task in read(BLIND / "tasks.json"):
        groups[task["file"].split("/")[0]].append(task)
    chosen, notes = [], {}
    for repo, ts in sorted(groups.items()):
        ordered = sorted(ts, key=lambda t: (t["template"] in templates, -t["signals"], t["id"]))
        selected = set()
        for t in ordered:
            if t["template"] in selected:
                continue
            chosen.append(t["id"])
            selected.add(t["template"])
            notes[t["id"]] = dict(repo=repo, known_template=t["template"] in templates,
                                  known_pair=(t["template"], tuple(t["target"])) in pairs)
            if len(selected) == 2:
                break
    return dict(tasks=chosen, cohort="36-first", policies=["first", "rule", "limit2", "qwen-one", "deepseek-one"],
                seed=0, feedback=[True], overlap=notes)


def validate():
    if freeze() != read(BLIND/"freeze.json"):
        raise ValueError("Frozen implementation drift")
    files = read(FILES/"sources.json")
    registry = read(REGISTRY)
    remaining = {f"{repo.split('/')[0]}/{i}.xml" for repo, row in registry.items()
                 for i in range(1, 1+len(row["files"]))}
    for path, src in files.items():
        source = registry[src["repository"]]
        if (src["commit"] != source["commit"] or source["files"][src["path"]] != src["blob"]):
            raise ValueError("Unregistered source")
        remaining.remove(path)
    if set(read(BLIND/"rejected.json")) != remaining:
        raise ValueError("Missing source")
    check(FILES, BLIND)
    if select() != read(BLIND/"design.json"):
        raise ValueError("Sampling drift")


def hashes():
    return {p.relative_to(BLIND).as_posix(): sha(p.read_bytes()) for p in sorted(BLIND.rglob("*.json"))
            if p.name != "seal.json"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--collect", type=Path)
    p.add_argument("--seal", action="store_true")
    a = p.parse_args()
    if a.freeze:
        if (BLIND/"freeze.json").exists():
            raise ValueError("Already frozen")
        write(BLIND/"freeze.json", freeze())
    elif a.collect:
        if freeze() != read(BLIND/"freeze.json"):
            raise ValueError("Policy drift")
        collect(a.collect)
        print(materialize(FILES, BLIND))
        write(BLIND/"design.json", select())
        validate()
    else:
        validate()
        if read(BLIND/"runs/design.json") != select():
            raise ValueError("Run roster mismatch")
        run(BLIND/"runs", data=FILES, catalog=BLIND)
        if a.seal and not (BLIND/"seal.json").exists():
            write(BLIND/"seal.json", hashes())
        if read(BLIND/"seal.json") != hashes():
            raise ValueError("First run changed")
