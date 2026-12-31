"""Generate bounded polarity changes and deduplicate them within each source repository."""
from collections import Counter, defaultdict
from hashlib import sha1
from itertools import combinations

from ..core.contacts import feeds, reload_feed
from ..core.data import dump, read, sha, write


def generate(raw, failures):
    """Return hidden specifications. Do not include them in the agent observation."""
    digest = sha(raw)
    for feed in feeds(raw, failures):
        vectors = feed.vectors()
        orig = [feed.wires(v) for v in vectors]
        if orig != [feed.path_value(v) for v in vectors]:
            raise ValueError("Source paths disagree with wiring")
        seen = {tuple(orig)}
        for n in range(1, min(len(feed.signals), 3) + 1):
            for subset in combinations(feed.signals, n):
                target = tuple(feed.path_value(v, subset) for v in vectors)
                if target in seen:
                    continue
                edits = [i for i, (v, _) in enumerate(feed.sites) if v in subset]
                if len(edits) > 4:
                    continue
                seen.add(target)
                row = dict(source=digest, ld=feed.index, terminal=feed.terminal, target=list(target))
                row["id"] = sha(dump(row).encode())[:16]
                row["template"] = sha(dump([feed.paths, [[feed.signals.index(v), b]
                                                           for v, b in feed.sites]]).encode())[:16]
                yield row, feed, edits


def certify(raw, task, feed, edits):
    if sha(raw) != task["source"]:
        raise ValueError("Wrong source")
    changed = feed.render(raw, edits)
    result = reload_feed(changed, task)
    if [result.wires(v) for v in result.vectors()] != task["target"]:
        raise ValueError("Infeasible target")
    return sha(changed)


def materialize(source, output):
    files = read(source / "sources.json")
    pool, report, excluded = defaultdict(list), {}, {}
    seen = set()
    for path, item in sorted(files.items()):
        src = source / path
        raw = src.read_bytes()
        blob = sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
        if (blob != item["blob"] or sha(raw) != item["sha256"] or blob in seen or
                sha((src.parent / "LICENSE").read_bytes()) != item["license_digest"]):
            raise ValueError("Source or license mismatch: " + path)
        seen.add(blob)
        excluded[path] = []
        for task, feed, edits in generate(raw, excluded[path]):
            task["file"] = path
            pool[item["repository"]].append((task, feed, edits))

    tasks = []
    for repo, rows in sorted(pool.items()):
        # One copy per repository, template and target. Round robin across templates.
        unique, freq, ranked = set(), Counter(), []
        for row in sorted(rows, key=lambda r: r[0]["id"]):
            key = (row[0]["template"], tuple(row[0]["target"]))
            if key in unique:
                continue
            unique.add(key)
            ranked.append((freq[key[0]], row[0]["id"], row))
            freq[key[0]] += 1
        chosen = sorted(ranked)[:32]
        for _, _, (task, feed, edits) in chosen:
            raw = (source / task["file"]).read_bytes()
            task["witness_sha256"] = certify(raw, task, feed, edits)
            task["signals"] = len(feed.signals)
            task["contacts"] = len(feed.sites)
            tasks.append(task)
        report[repo] = dict(generated=len(rows), distinct=len(unique), kept=len(chosen))
    if len({t["id"] for t in tasks}) != len(tasks):
        raise ValueError("Duplicate task id")
    summary = dict(by_repository=report, repositories=len(report), files=len(files), kept=len(tasks),
                   templates=len({t["template"] for t in tasks}),
                   distinct_template_targets=len({(t["template"], tuple(t["target"])) for t in tasks}),
                   excluded=sum(map(len, excluded.values())))
    output.mkdir(parents=True, exist_ok=True)
    write(output / "tasks.json", tasks)
    write(output / "excluded.json", excluded)
    write(output / "summary.json", summary)
    return summary
