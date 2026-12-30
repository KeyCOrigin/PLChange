"""After the blind run: group related edits, preview known inputs, rank surviving proposals."""
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

from .experiment import Decisions
from .ldagent import evaluate, neighbors
from .ldcheck import passes_example
from .openplc import FLIP, LD
from .transfer import FieldDiagram
from .workspace import dump, sha


def edit_sets(project, graph, grouped):
    singles = list(project.actions(graph))
    for action in singles:
        yield [action]
    if not grouped:
        return
    contacts = dict(graph.contacts(project.output))
    together = defaultdict(list)
    for a in singles:
        site = a["site"]
        node = contacts[site]
        if "bind" in a:
            yield [a, dict(site=site, variant=FLIP[node["variant"]])]
        else:
            together[node["variable"]["name"]].append(a)
    for actions in together.values():
        if len(actions) > 1:
            yield actions


def apply(project, graph, edits):
    """Every field must be offered by the original editor."""
    contacts = dict(graph.contacts(project.output))
    if not edits or any(a not in list(project.actions(graph)) for a in edits):
        raise ValueError("Out-of-scope edit")
    changes = {}
    for a in edits:
        site = a["site"]
        if site not in contacts:
            raise ValueError("Missing site")
        key = (site, "variable" if "bind" in a else "variant")
        if key in changes:
            raise ValueError("Duplicate field")
        changes[key] = project.bindings[a["bind"]] if "bind" in a else a["variant"]
    result = deepcopy(graph)
    for site, node in result.contacts(project.output):
        for field in ("variable", "variant"):
            if (site, field) in changes:
                node[field] = changes[site, field]
    return result.render()


def score(project, graph, tests):
    return [passes_example(project.name, graph, x) for x in tests]


def extended_neighbors(examples):
    extra = neighbors(examples)
    known = [dict(inputs=x["inputs"], retain=x["retain"]) for x in examples]
    for trace in known:
        for a, b in combinations(sorted(trace["inputs"][-1]), 2):
            probe = deepcopy(trace)
            vector = probe["inputs"][-1]
            vector[a], vector[b] = not vector[a], not vector[b]
            if probe not in known and probe not in extra:
                extra.append(probe)
    return extra


def prepare(project, graphs, seen, examples, grouped, lookahead, uses=None, treatment=None):
    """Only local simulations on displayed examples. No exhaustive acceptance labels here."""
    extra = extended_neighbors(examples) if treatment == "radius2" else neighbors(examples)
    past = [dict(known=score(project, g, examples), local=score(project, g, extra)) for g in graphs]

    def order(row):
        return (sum(row["known"]), sum(row["local"]))

    if uses is not None:
        for i, scores in enumerate(past):
            scores["prior_children"] = uses[i]
    for index in sorted(range(len(graphs)),
                        key=lambda i: (order(past[i]), -past[i].get("prior_children", 0)), reverse=True):
        parent = graphs[index]
        candidates, bodies = [], []
        def add(edits):
            raw = apply(project, parent, edits)
            digest = sha(raw)
            if digest in seen:
                return
            record = dict(actions=edits, digest=digest)
            if lookahead:
                preview = FieldDiagram(raw, project.group)
                record.update(known=score(project, preview, examples), local=score(project, preview, extra))
            candidates.append(record)
            bodies.append(raw)

        moves = list(edit_sets(project, parent, grouped))
        for edits in moves:
            add(edits)
        if (treatment == "paired" and lookahead and
                not any(all(c["known"]) for c in candidates)):
            # Escalate only when ordinary edits cannot satisfy all observed witnesses.
            # Each repeated signal may occur at several distinct contact sites.
            groups = [move for move in moves if len(move) == 2 and all("variant" in a for a in move)]
            for left, right in combinations(groups, 2):
                add(left + right)
        if candidates:
            if lookahead:
                top = max(map(order, candidates))
                eligible = [i for i, r in enumerate(candidates) if order(r) == top]
            else:
                eligible = list(range(len(candidates)))
            return dict(base=index, parents=past, probes=extra, candidates=candidates,
                        eligible=eligible), bodies
    return None, []


def rank(p, parent, plan, examples, decisions):
    ids = plan["eligible"]
    if len(ids) < 2 or decisions.kind == "first":
        return ids[0], []
    contacts = dict(parent.contacts(p.output))
    layout = {site: [data["variable"]["name"], data["variant"]] for site, data in contacts.items()}
    ranking = []
    for i in ids:
        candidate = plan["candidates"][i]
        prompt = (
            "Review this proposed offline PLC edit. A default contact passes high, negated passes low. "
            "An action changes a specific contact, and grouped changes are simultaneous.\n"
            f"Ticket: {p.job['ticket']}\nContacts at version {plan['base']}: {dump(layout)}\n"
            f"Last counterexample: {dump(examples[-1])}\n"
            f"Proposed edits: {dump(candidate['actions'])}\n"
            "Does this move the file closer to the requested behavior? Answer Yes or No."
        )
        decisions.choose(prompt, ["Yes", "No"])
        d = decisions.items[-1]
        scores = d["logits"]
        ranking.append(dict(index=i, prompt=prompt, decision=d, margin=scores["Yes"]-scores["No"]))
    return max(ranking, key=lambda r: r["margin"])["index"], ranking


def refit(project, options, model, recorded, checkpoint):
    decisions = Decisions(options["policy"], model, recorded)
    examples, graphs, rows = [], [], []
    seen = set()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)/"project"
        shutil.copytree(project.src, work)
        pending = {}
        for i in range(options["budget"]+1):
            g = project.reopen(work)
            digest = sha(g.render())
            if digest in seen or (i and digest != pending["candidates"][pending["choice"]]["digest"]):
                raise ValueError("Stale or repeated candidate")
            result, previous = evaluate(project, g, examples)
            row = dict(round=i, result=result, sha256=digest, regressions=previous, **pending)
            checkpoint(row, g)
            rows.append(row)
            graphs.append(g)
            seen.add(digest)
            if result["passed"]:
                status = "verified"
                break
            if i == options["budget"]:
                status = "budget"
                break
            uses = Counter(r["base"] for r in rows[1:]) if options.get("balance") else None
            plan, bodies = prepare(project, graphs, seen, examples, options["grouped"], options["preview"],
                                   uses, options.get("treatment"))
            if not plan:
                status = "exhausted"
                break
            base = plan["base"]
            (work / LD).write_bytes(graphs[base].render())
            parent = project.reopen(work)
            chosen, ranking = rank(project, parent, plan, examples, decisions)
            actions = plan["candidates"][chosen]["actions"]
            pending = dict(**plan, choice=chosen, ranking=ranking, actions=actions,
                           parent_sha256=rows[base]["sha256"])
            raw = apply(project, parent, actions)
            if raw != bodies[chosen]:
                raise ValueError("Restore changed proposal")
            (work / LD).write_bytes(raw)
    attempts = rows[1:]
    info = dict(status=status, edits=len(attempts), failures=sum(not r["result"]["passed"] for r in attempts),
                backtracks=sum(r["base"] != r["round"]-1 for r in attempts),
                fields=sum(len(r["actions"]) for r in attempts), calls=len(decisions.items),
                tokens=sum(d["input_tokens"] for d in decisions.items),
                model_choices=sum(bool(r["ranking"]) for r in attempts),
                validation_transitions=sum(r["result"]["transitions"] for r in attempts),
                previews=sum(len(r["candidates"]) for r in attempts) if options["preview"] else 0,
                preview_tests=sum(len(a["known"])+len(a["local"]) for r in attempts
                                  for a in r["candidates"] if "known" in a),
                artifact=rows[-1]["sha256"] if status == "verified" else None)
    return rows, graphs, info
