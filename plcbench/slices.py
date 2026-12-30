"""Bounded Boolean feed to a coil or FB pin in an actual PLCopen XML file.

Signals are independent values at entry. No claims about reachability, FB execution
or the rest of the scan. Only the selected contact attributes may change.
"""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product, combinations
import re
from xml.etree import ElementTree as ET
from xml.parsers import expat

from .workspace import dump, sha


def parse(raw):
    if len(raw) > 2_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("XML declaration or size")
    raw.decode("utf-8-sig")
    if b"\x00" in raw:
        raise ValueError("UTF-8 required")
    offsets = []
    parser = expat.ParserCreate(namespace_separator="}")
    def start(tag, attrs):
        if tag.split("}")[-1] != "contact":
            return
        i = parser.CurrentByteIndex
        j = raw.find(b">", i)
        pos = re.search(rb'\snegated\s*=\s*["\x27](true|false)["\x27]', raw[i:j])
        if pos and pos[1].decode() == attrs.get("negated"):
            offsets.append((i + pos.start(1), i + pos.end(1)))
        else:
            offsets.append(None)
    parser.StartElementHandler = start
    parser.Parse(raw, True)
    root = ET.fromstring(raw)
    for e in root.iter():
        e.tag = e.tag.split("}")[-1]
    if root.tag != "project":
        raise ValueError("Expected PLCopen project")
    positions = dict(zip(root.iter("contact"), offsets, strict=True))
    return root, positions


def parents(e):
    links = e.findall("connectionPointIn/connection")
    if not links or any(not c.get("refLocalId") for c in links):
        raise ValueError("Missing incoming wire")
    return tuple(c.get("refLocalId") for c in links)


@dataclass
class Feed:
    index: int
    terminal: str
    # Each path is a sequence of contact offsets in sites. The paths act as OR branches.
    sites: list
    paths: list
    signals: list
    positions: list
    edges: list
    sinks: list

    def view(self):
        return dict(sites=self.sites, paths=self.paths, signals=self.signals)

    def vectors(self):
        return ["".join(v) for v in product("01", repeat=len(self.signals))]

    def path_value(self, vector, inverted=()):
        values = dict(zip(self.signals, vector, strict=True))
        return int(any(all((values[self.sites[i][0]] == "1") ^ self.sites[i][1]
                           ^ (self.sites[i][0] in inverted) for i in path) for path in self.paths))

    def wires(self, vector):
        # Independent evaluation of the reloaded DAG, without using the path list.
        inputs = dict(zip(self.signals, vector, strict=True))
        @lru_cache(None)
        def power(i):
            if i == -1:
                return True
            name, negated = self.sites[i]
            return ((inputs[name] == "1") ^ negated) and any(map(power, self.edges[i]))
        return int(any(map(power, self.sinks)))

    def render(self, raw, edits):
        if (any(type(i) is not int or i < 0 or i >= len(self.sites) for i in edits)
                or len(set(edits)) != len(edits)):
            raise ValueError("Invalid edit scope")
        for i in sorted(edits, reverse=True):
            a, b = self.positions[i]
            raw = raw[:a] + (b"false" if self.sites[i][1] else b"true") + raw[b:]
        return raw


def terminals(ld):
    for node in ld:
        k = node.get("localId")
        if node.tag == "coil":
            yield k, node
        elif node.tag == "block":
            for pin in node.findall("inputVariables/variable"):
                if pin.get("formalParameter"):
                    yield f"{k}.{pin.get('formalParameter')}", pin


def extract(ld, offsets, index, key, terminal):
    nodes = {n.get("localId"): n for n in ld if n.get("localId")}
    if len(nodes) != sum(bool(n.get("localId")) for n in ld):
        raise ValueError("Duplicate id")
    contacts, rails, paths = set(), set(), []

    def walk(k, route):
        if k in route or len(route) > 8 or len(paths) >= 32:
            raise ValueError("Cycle or oversized path set")
        node = nodes.get(k)
        if node is None:
            raise ValueError("Dangling wire")
        if node.tag == "leftPowerRail":
            rails.add(k)
            paths.append(route[::-1])
            return
        if (node.tag != "contact" or node.get("edge", "none") != "none" or not offsets[node]
                or not re.fullmatch(r"[A-Za-z_]\w*", node.findtext("variable", ""))):
            raise ValueError("Non-Boolean or opaque input")
        contacts.add(k)
        if len(contacts) > 8:
            raise ValueError("Over eight contacts")
        for p in parents(node):
            walk(p, route + [k])

    for k in parents(terminal):
        walk(k, [])
    if not contacts or not all(paths):
        raise ValueError("Empty path")
    keys = sorted(contacts, key=lambda k: offsets[nodes[k]])
    ids = {k: i for i, k in enumerate(keys)} | {k: -1 for k in rails}
    sites = [[nodes[k].findtext("variable"), nodes[k].get("negated") == "true"] for k in keys]
    signals = list(dict.fromkeys(v for v, _ in sites))
    if len(signals) > 6:
        raise ValueError("Over six signals")
    return Feed(index, key, sites, [[ids[k] for k in p] for p in paths], signals,
                [offsets[nodes[k]] for k in keys],
                [[ids[p] for p in parents(nodes[k])] for k in keys], [ids[p] for p in parents(terminal)])


def feeds(raw, failures):
    root, offsets = parse(raw)
    for index, ld in enumerate(root.findall("./types/pous/pou/body/LD")):
        for key, sink in terminals(ld):
            try:
                yield extract(ld, offsets, index, key, sink)
            except ValueError as exc:
                failures.append(dict(ld=index, terminal=key, error=str(exc)))


def reload_feed(raw, task):
    root, offsets = parse(raw)
    i, k = task["ld"], task["terminal"]
    ld = root.findall("./types/pous/pou/body/LD")[i]
    matches = [sink for name, sink in terminals(ld) if name == k]
    if len(matches) != 1:
        raise ValueError("Ambiguous terminal")
    return extract(ld, offsets, i, k, matches[0])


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
