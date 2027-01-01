"""Small deterministic binary trees for out-of-parameter predictions."""
from collections import Counter, defaultdict
from dataclasses import dataclass

POLICIES = ("cv_only", "drop_both_edges", "drop_outer", "full", "reset", "reset_counter")
PARAMS = ("PV", "outer", "pt_ms", "scan_ms")
BASE = tuple("policy=" + s for s in POLICIES) + PARAMS
FEATURES = {"A": (), "B": BASE, "C": BASE + ("length",), "D": BASE + ("length", "last")}
BLOCKS = ("CTD", "CTU", "TOF", "TON")


def fold(row):
    if row["block"] in ("CTD", "CTU"):
        return f"PV={row['PV']}"
    return f"pt={row['pt_ms']},scan={row['scan_ms']}"


def features(row, names):
    """No IDs, reference labels, groups, traces or post-scan data."""
    prefix = row["prefix"]
    values = {name: row.get(name, 0) for name in PARAMS}
    values.update({"policy=" + p: int(p == row["policy"]) for p in POLICIES})
    values.update(length=len(prefix), last=prefix[-1])
    return tuple(values[name] for name in names)


@dataclass(frozen=True)
class Tree:
    answer: str
    column: int = -1
    threshold: int = 0
    branches: tuple = ()

    def predict(self, x):
        node = self
        while node.branches:
            node = node.branches[int(x[node.column] > node.threshold)]
        return node.answer


def fit(samples, depth=6):
    """Minimize sum of n*p*(1-p) using integer comparisons. Ties keep first split."""
    n = len(samples)
    if not n:
        raise ValueError("Empty training set")
    total = sum(y for _, y in samples)
    majority = "risk" if 2 * total > n else "preserved"
    if depth == 0 or total in (0, n):
        return Tree(majority)
    best_num, best_den = total * (n - total), n
    best = None
    for j in range(len(samples[0][0])):
        counts, positives = Counter(), Counter()
        for x, y in samples:
            counts[x[j]] += 1
            positives[x[j]] += y
        left = yes = 0
        for value in sorted(counts)[:-1]:
            left += counts[value]
            yes += positives[value]
            right, other = n - left, total - yes
            num = yes * (left - yes) * right + other * (right - other) * left
            den = left * right
            if num * best_den < best_num * den:
                best_num, best_den = num, den
                best = j, value
    if best is None:
        return Tree(majority)
    j, value = best
    parts = ([], [])
    for x, y in samples:
        parts[int(x[j] > value)].append((x, y))
    return Tree(majority, j, value, tuple(fit(part, depth - 1) for part in parts))


def holdout(rows, labels, specs=FEATURES, depth=6, split=fold, encode=features):
    """Fit within block. Prediction for a row never uses any label in its fold."""
    predictions = {}
    blocks = defaultdict(list)
    for row in rows:
        if row["block"] in BLOCKS:
            blocks[row["block"]].append(row)
    for block, subset in sorted(blocks.items()):
        groups = [split(r) for r in subset]
        for name, columns in specs.items():
            matrix = [encode(row, columns) for row in subset]
            for group in sorted(set(groups)):
                train = [(x, labels[r["id"]] == "risk")
                         for x, r, g in zip(matrix, subset, groups) if g != group]
                model = fit(train, depth)
                for x, r, g in zip(matrix, subset, groups):
                    if g == group:
                        predictions.setdefault(r["id"], {})[name] = model.predict(x)
    return predictions
