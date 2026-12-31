"""A bounded edit/test environment. Only observation() is exposed to a policy."""
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from .router import MODELS, request
from .feedback import active, decode_command, variant
from ..core.contacts import reload_feed
from ..core.data import dump, sha

TURNS = 6
WRITES = 4
PROBES = 6
INSTRUCTIONS = """Repair the Boolean feed in an offline ladder XML. Some sensors have reversed polarity. Restore the unknown target truth table by toggling contact negations. You only see test observations. Input strings are ordered by signal index. Sites are zero-based [signal index, negated]. A path is an AND of its contacts, the feed is OR over paths. Each test is [input string, required bit]. A failed write may add a counterexample. Version 0 is original. Each versions entry lists all sites flipped vs original. Return one JSON object only: {"probe":["000","111"]} to request up to 3 NEW input strings of the correct width, OR {"base":0,"flip":[0,1]} to toggle 1-4 site IDs on ANY prior version. Do not repeat files. Prefer consistent repairs. Use tests when uncertain. Last turn must edit.
"""


def observe(feed):
    return dict(width=len(feed.signals), sites=[[feed.signals.index(v), n] for v, n in feed.sites],
                paths=feed.paths)


def prompt(obs):
    return INSTRUCTIONS + dump(obs)


def predict(obs, edits, bits):
    values = [(bits[j] == "1") ^ neg ^ (i in edits) for i, (j, neg) in enumerate(obs["sites"])]
    return int(any(all(values[i] for i in p) for p in obs["paths"]))


def options(obs):
    candidates = []
    for k in range(1, min(4, len(obs["sites"])) + 1):
        for sites in combinations(range(len(obs["sites"])), k):
            action = list(sites)
            if action not in obs["versions"]:
                candidates.append(action)
    return candidates


def control(obs, policy, rng):
    if policy == "active":
        return active(obs)
    if policy in {f"limit{k}" for k in range(TURNS)}:
        used = PROBES - obs["probes_left"]
        return active(dict(obs, probes_left=max(0, int(policy[-1])-used)))
    actions = options(obs)
    if not actions:
        return {"stop": True}
    if policy == "random":
        action = rng.choice(actions)
    elif policy == "first":
        action = actions[0]
    elif policy == "rule":
        action = min(actions, key=lambda a: sum(predict(obs, a, v) != y for v, y in obs["tests"]))
    else:
        raise ValueError(policy)
    return dict(base=0, flip=action)


def public_answer(result, single=False):
    record = {k: v for k, v in result.items() if k != "answer"}
    text = result.get("answer", "")
    record["answer_sha256"] = sha(text.encode())
    try:
        obj = json.loads(text)
        if single:
            return decode_command(obj), record
        if isinstance(obj, dict) and set(obj) in ({"base", "flip"}, {"probe"}):
            return obj, record
    except (ValueError, TypeError):
        pass
    record["invalid_json_or_schema"] = True
    return {}, record


def inspect_action(action, obs):
    if not isinstance(action, dict):
        return "invalid_action"
    if set(action) == {"probe"}:
        bits = action["probe"]
        if (not isinstance(bits, list) or not 1 <= len(bits) <= min(3, obs["probes_left"])
                or obs["turns_left"] == 1 or any(not isinstance(x, str) or len(x) != obs["width"]
                or set(x)-set("01") for x in bits) or len(bits) != len(set(bits))
                or set(bits) & {x[0] for x in obs["tests"]}):
            return "invalid_probe"
        return None
    if set(action) != {"base", "flip"}:
        return "invalid_action"
    base, flips = action["base"], action["flip"]
    if (type(base) is not int or not 0 <= base < len(obs["versions"]) or not isinstance(flips, list)
            or not 1 <= len(flips) <= 4 or any(type(i) is not int or not 0 <= i < len(obs["sites"])
                                               for i in flips) or len(flips) != len(set(flips))):
        return "invalid_edit"
    updated = sorted(set(obs["versions"][base]) ^ set(flips))
    if updated in obs["versions"]:
        return "duplicate_version"
    return None


def execute(raw, task, policy, *, feedback=True, seed=0, router=None, recorded=None,
            chooser=None, trial="dev"):
    """Run or offline replay. Verify request fingerprints, answers, parents and artifacts."""
    if sha(raw) != task["source"]:
        raise ValueError("Source digest")
    feed = reload_feed(raw, task)
    vectors = feed.vectors()
    oracle = dict(zip(vectors, task["target"], strict=True))
    candidates = [v for v in vectors if feed.wires(v) != oracle[v]]
    if not candidates:
        raise ValueError("No change")
    tests = [[candidates[0], oracle[candidates[0]]]]
    versions, events, used, result = [[]], [], 0, "budget"
    rng = random.Random(seed)
    with TemporaryDirectory() as work:
        for turn in range(1, TURNS + 1):
            obs = dict(**observe(feed), tests=deepcopy(tests), versions=deepcopy(versions),
                       turns_left=TURNS+1-turn, writes_left=WRITES+1-len(versions),
                       probes_left=PROBES-used, last=events[-1]["status"] if events else "start")
            message = variant(obs, policy, prompt(obs))
            model = policy.split("-")[0]
            row = dict(turn=turn, observation=obs)
            if recorded is not None:
                prior = recorded["events"][turn-1]
                action = prior["action"]
                if model in MODELS:
                    row["api"] = prior["api"]
                    if row["api"]["request"] != sha(dump(request(model, message)).encode()):
                        raise ValueError("Model prompt drift")
                elif policy.startswith("local"):
                    row["local"] = prior["local"]
                    if row["local"]["prompt"] != sha(message.encode()):
                        raise ValueError("Local prompt drift")
                elif chooser is None and action != control(obs, policy, rng):
                    raise ValueError("Control action drift")
            elif policy.startswith("local"):
                action, row["local"] = chooser(message)
            elif chooser is not None:
                action = chooser(deepcopy(obs))
            elif model in MODELS:
                action, row["api"] = public_answer(router.call(model, message,
                                                   [trial, task["id"], policy, feedback, seed, turn]),
                                                   single=policy.endswith("-one"))
            else:
                action = control(obs, policy, rng)
            row["action"] = action
            events.append(row)
            if row.get("api", {}).get("error"):
                row["status"] = result = "api_error"
                break
            if action == {"stop": True}:
                row["status"] = result = "exhausted"
                break
            error = inspect_action(action, obs)
            if error:
                row["status"] = error
                continue
            if "probe" in action:
                row.update(status="tested", response=[[v, oracle[v]] for v in action["probe"]])
                tests.extend(row["response"])
                used += len(action["probe"])
                continue
            edited = sorted(set(versions[action["base"]]) ^ set(action["flip"]))
            version = len(versions)
            path = Path(work) / f"v{version}.xml"
            path.write_bytes(feed.render(raw, edited))
            buf = path.read_bytes()
            new = reload_feed(buf, task)
            if new.render(buf, edited) != raw:
                raise ValueError("Out-of-scope XML change")
            versions.append(edited)
            actual = [new.wires(v) for v in vectors]
            bad = [v for v, y in zip(vectors, actual) if oracle[v] != y]
            row.update(version=version, sites=edited, sha256=sha(buf), outputs=actual,
                       status="failed" if bad else "verified", mismatches=len(bad))
            if not bad:
                result = "verified"
                break
            if feedback:
                # Never expose the whole target or the hidden mismatch count to the policy.
                v = next((v for v in bad if [v, oracle[v]] not in tests), bad[0])
                row["counterexample"] = [v, oracle[v]]
                if row["counterexample"] not in tests:
                    tests.append(row["counterexample"])
            if version == WRITES:
                break
    report = dict(id=task["id"], policy=policy, feedback=feedback, seed=seed, status=result,
                  writes=len(versions)-1, probes=used, events=events)
    if recorded is not None and dump(recorded) != dump(report):
        raise ValueError("Edited trace or changed run")
    return report
