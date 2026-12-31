"""Offline model-selected edits to isolated OpenPLC projects, with deterministic replay."""
import argparse
from copy import deepcopy
from difflib import unified_diff
import json
from pathlib import Path
import shutil
import string
from tempfile import TemporaryDirectory

from .experiment import Decisions, fingerprint, policy, validate_budget
from .ldcheck import compare, passes_example
from ..core import equal
from .openplc import FIXTURES, LD, Project
from ..core.data import dump, read, sha, write

RANK_MODES = ("ranked", "retain", "probe")
MODES = ("serial", "history", *RANK_MODES)
RANKING = "rank edits by Yes minus No logits, one forward pass per alternative unless forced"


def patch(original, candidate):
    return "".join(unified_diff(original.decode().splitlines(True), candidate.decode().splitlines(True),
                                fromfile="a/" + LD.as_posix(), tofile="b/" + LD.as_posix()))


def proposals(project, graph, visited):
    """One user-level edit per candidate. Never run a candidate to construct a menu."""
    for action in project.actions(graph):
        candidate = project.edit(graph, action)
        if sha(candidate) not in visited:
            yield action, candidate


def neighbors(examples):
    """Vary one final-scan input or one initial retained bit of a known trace."""
    result = []
    known = [dict(inputs=x["inputs"], retain=x["retain"]) for x in examples]
    for trace in known:
        for section in ("inputs", "retain"):
            for key in sorted(trace["inputs"][-1] if section == "inputs" else trace["retain"]):
                probe = deepcopy(trace)
                bits = probe["inputs"][-1] if section == "inputs" else probe["retain"]
                bits[key] = not bits[key]
                if probe not in known and probe not in result:
                    result.append(probe)
    return result


def select_base(project, versions, visited, examples, mode):
    if mode == "serial":
        index = len(versions) - 1
        return index, list(proposals(project, versions[index], visited)), {}
    # Only score versions that have already been written. No hidden states or
    # total mismatches are available to the search policy. In retain mode a tie
    # first rewards keeping earlier counterexamples fixed, then the older file.
    scores = []
    probes = neighbors(examples) if mode == "probe" else []
    details = dict(probes=probes, results=[]) if mode == "probe" else {}
    for graph in versions:
        passed = tuple(passes_example(project.name, graph, x) for x in examples)
        if mode == "probe":
            extra = [passes_example(project.name, graph, x) for x in probes]
            details["results"].append(dict(witnesses=list(passed), neighbors=extra))
            scores.append((sum(passed), sum(extra)))
        else:
            scores.append((sum(passed), passed if mode == "retain" else ()))
    for index in sorted(range(len(versions)), key=scores.__getitem__, reverse=True):
        available = list(proposals(project, versions[index], visited))
        if available:
            return index, available, details
    return 0, [], details


def prompt_for(project, graph, actions, history, base):
    contacts = {site: [d["variable"]["name"], d["variant"]]
                for site, d in graph.contacts(project.output)}
    menu = dict(zip(string.ascii_uppercase, actions))
    if not menu or len(menu) != len(actions):
        raise ValueError("Invalid menu size")
    last = history[-1]
    prompt = (
        "Edit one contact in an offline OpenPLC LD file to meet the ticket. "
        "default passes true, negated passes false, bind changes the source. "
        "Choose only one listed letter. Stored versions are numbered from zero.\n"
        f"Ticket: {project.job['ticket']}\n"
        f"File: {LD.as_posix()} version {base}. Contacts: {dump(contacts)}\n"
        f"Last edit: {dump(last['action'])}. Last failure: {dump(last['result']['counterexample'])}\n"
        f"Base failure: {dump(history[base]['result']['counterexample'])}\n"
        f"Available edits: {dump(menu)}\nReply with the letter."
    )
    return prompt, list(menu)


def choose(project, parent, choices, examples, history, base, decisions, mode):
    actions = [a for a, _ in choices]
    if mode not in RANK_MODES or decisions.kind == "first" or len(choices) == 1:
        prompt, labels = prompt_for(project, parent, actions, history, base)
        pick = decisions.choose(prompt, labels)
        return choices[labels.index(pick)], dict(prompt=prompt, decision=decisions.items[-1])

    contacts = dict(parent.contacts(project.output))
    known = [dict(example=x, passes=passes_example(project.name, parent, x)) for x in examples]
    scores = []
    for action in actions:
        node = contacts[action["site"]]
        old = node["variable"]["name"]
        new = action.get("bind", old)
        before, after = node["variant"], action.get("variant", node["variant"])
        prompt = (
            "Review one proposed change to a simulated PLC ladder. A default contact passes high. "
            "A negated contact passes low. The change may be one part of a larger fix.\n"
            f"Request: {project.job['ticket']}\n"
            f"Last attempted change: {dump(history[-1]['action'])}\n"
            f"Observed examples and current results: {dump(known)}\n"
            f"Proposal for {project.output}: change {old} ({before}) to {new} ({after}).\n"
            "Does this edit help implement the request? Answer Yes or No."
        )
        decisions.choose(prompt, ["Yes", "No"])
        decision = decisions.items[-1]
        logits = decision["logits"]
        scores.append(dict(prompt=prompt, action=action, decision=decision,
                           margin=logits["Yes"] - logits["No"]))
    index = max(range(len(scores)), key=lambda i: scores[i]["margin"])
    return choices[index], dict(ranking=scores)


def evaluate(project, graph, examples):
    previous = [passes_example(project.name, graph, x) for x in examples]
    result = compare(project.name, graph)
    if result["passed"] and not all(previous):
        raise ValueError("Inconsistent closure and regression results")
    witness = result["counterexample"]
    if witness:
        if passes_example(project.name, graph, witness):
            raise ValueError("Nonreproducible failure")
        if witness not in examples:
            examples.append(witness)
    return result, previous


def episode(project, work, options, model, recorded=None, checkpoint=None):
    """Restore the chosen parent, edit the physical LD, then score only the reopened file."""
    shutil.copytree(project.src, work)
    initial = project.reopen(work)
    versions = [initial]
    visited = {sha(project.original)}
    examples = []
    result, _ = evaluate(project, initial, examples)
    history = [dict(round=0, action=None, sha256=sha(project.original), result=result)]
    if checkpoint:
        checkpoint(history[-1], initial)
    decisions = Decisions(options["policy"], model, recorded)
    reason = "budget"
    for i in range(1, options["budget"] + 1):
        if result["passed"]:
            raise ValueError("Ticket already satisfied")
        base, choices, diagnostics = select_base(project, versions, visited, examples, options["mode"])
        if not choices:
            reason = "no_untried_edit"
            break
        path = work / LD
        path.write_bytes(versions[base].render())
        parent = project.reopen(work)
        (action, candidate), detail = choose(project, parent, choices, examples, history,
                                             base, decisions, options["mode"])
        if diagnostics:
            detail["diagnostics"] = diagnostics
        path.write_bytes(candidate)
        graph = project.reopen(work)
        raw = graph.render()
        result, previous = evaluate(project, graph, examples)
        visited.add(sha(raw))
        versions.append(graph)
        history.append(dict(round=i, base=base, parent_sha256=history[base]["sha256"],
                            **detail, action=action,
                            sha256=sha(raw), regressions=previous, result=result))
        if checkpoint:
            checkpoint(history[-1], graph)
        if result["passed"]:
            reason = "verified"
            break
    summary = dict(status=reason, edits=len(history)-1, failures=sum(
        not h["result"]["passed"] for h in history[1:]), examples=len(examples),
        backtracks=sum(h["base"] != h["round"]-1 for h in history[1:]),
        calls=sum("logits" in d for d in decisions.items),
        artifact=history[-1]["sha256"] if reason == "verified" else None)
    return history, versions, summary


def configuration(mode, split, budget, info):
    validate_budget(budget)
    if mode not in MODES or split not in ("development", "transfer"):
        raise ValueError("Unknown edit experiment")
    if info.get("kind") == "model" and info.get("protocol") != "interactive":
        raise ValueError("Unexpected model protocol")
    if mode == "ranked" or (mode in RANK_MODES and info.get("kind") == "model"):
        if info.get("kind") != "model":
            raise ValueError("Ranking requires a local model")
        info = dict(info, decoding=RANKING)
    return dict(format="openplc-edit-v1", mode=mode, split=split, budget=budget, policy=info,
                sources=fingerprint(read(FIXTURES / "sources.json")),
                tickets=fingerprint(read(FIXTURES / "jobs.json")))


def checksums(folder):
    return {p.relative_to(folder).as_posix(): sha(p.read_bytes()) for p in folder.rglob("*")
            if p.is_file() and p != folder / "hashes.json"}


def execute(folder, options, model=None, replay=False, export=None):
    """Recreate all decisions, bytes, diffs and scores, even with regenerated checksums."""
    if not replay:
        folder.mkdir(parents=True, exist_ok=False)
        write(folder / "config.json", options)
    elif not equal(checksums(folder), read(folder / "hashes.json")):
        raise ValueError("Changed experiment files")
    expected = {"config.json", "summary.json"}
    summary = {}
    for name, job in read(FIXTURES / "jobs.json").items():
        if job["split"] != options["split"]:
            continue
        project = Project(name)
        sub = folder / name
        if replay:
            saved = [read(p) for p in sorted(sub.glob("*.json"))]
            recorded = [item["decision"] for r in saved[1:] for item in r.get("ranking", [r])]
        else:
            sub.mkdir()
            recorded = None
        def checkpoint(row, graph):
            stem = f"{row['round']:02d}"
            write(sub / (stem + ".json"), row)
            if row["round"]:
                diff = patch(project.original, graph.render()).encode()
                (sub / (stem + ".patch")).write_bytes(diff)

        with TemporaryDirectory() as tmp:
            rows, versions, summary[name] = episode(project, Path(tmp)/"project", options,
                                                    model, recorded, None if replay else checkpoint)
        if replay and not equal(rows, saved):
            raise ValueError(f"Replay diverged in {name}")
        for row, graph in zip(rows, versions, strict=True):
            stem = f"{row['round']:02d}"
            expected.add(f"{name}/{stem}.json")
            if row["round"]:
                diff = patch(project.original, graph.render()).encode()
                expected.add(f"{name}/{stem}.patch")
                location = sub / (stem + ".patch")
                if location.read_bytes() != diff:
                    raise ValueError("Changed candidate diff")
        if export is not None:
            export[name] = (project, versions)
    if replay:
        if not equal(summary, read(folder / "summary.json")) or set(checksums(folder)) != expected:
            raise ValueError("Unexpected result or file list")
    else:
        write(folder / "summary.json", summary)
        write(folder / "hashes.json", checksums(folder))
    return summary


def verify(folder, export=None):
    data = read(folder / "config.json")
    options = configuration(data["mode"], data["split"], data["budget"], data["policy"])
    if not equal(data, options):
        raise ValueError("Wrong editing task or configuration")
    return execute(folder, options, replay=True, export=export)


def restore(folder, name, target, step=None):
    selected = {}
    summary = verify(folder, selected)
    if name not in summary or (step is None and not summary[name]["artifact"]):
        raise ValueError("No verified artifact. Specify a recorded round for diagnosis.")
    project, versions = selected[name]
    if step is None:
        step = len(versions) - 1
    if not 0 <= step < len(versions):
        raise ValueError("Unknown round")
    target.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(project.src.parent / "LICENSE", target / "LICENSE")
    work = target / "project"
    shutil.copytree(project.src, work)
    (work / LD).write_bytes(versions[step].render())
    reopened = project.reopen(work)
    report = dict(name=name, round=step, sha256=sha(reopened.render()),
                  result=compare(name, reopened))
    write(target / "validation.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    run = commands.add_parser("run")
    run.add_argument("folder", type=Path)
    run.add_argument("--split", choices=("development", "transfer"), default="development")
    run.add_argument("--mode", choices=MODES, default="serial")
    run.add_argument("--budget", type=int, default=8)
    run.add_argument("--model", type=Path)
    commands.add_parser("verify").add_argument("folder", type=Path)
    out = commands.add_parser("restore")
    out.add_argument("folder", type=Path)
    out.add_argument("name")
    out.add_argument("target", type=Path)
    out.add_argument("--round", type=int)
    args = parser.parse_args()
    if args.operation == "run":
        model, info = policy(args.model)
        options = configuration(args.mode, args.split, args.budget, info)
        result = execute(args.folder, options, model)
        if not equal(result, verify(args.folder)):
            raise ValueError("Fresh replay mismatch")
    elif args.operation == "verify":
        result = verify(args.folder)
    else:
        result = restore(args.folder, args.name, args.target, args.round)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
