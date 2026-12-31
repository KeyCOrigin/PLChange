"""Separate, hand-written scan specifications and exhaustive paired-state comparison."""
from collections import deque
from itertools import product


def reference(name, previous, inputs, changed):
    """Specifications use no nodes, edges, edited fields or generated expressions."""
    if callable(name):
        return name(previous, inputs, changed)
    if name == "latch":
        start, stop = inputs["Start_Btn"], inputs["Stop_Btn"]
        if changed:
            start, stop = not start, not stop
        return {"System_Active": not stop and (start or previous["System_Active"])}
    if name == "switches":
        keys = [inputs[f"SW{i}"] for i in (1, 2, 3)]
        if changed:
            keys = [not keys[0], keys[1], not keys[2]]
        return {"Lamp": any(keys) and not inputs["Master_Stop"]}
    if name != "conveyor":
        raise ValueError("Missing independent specification")
    start, permit = inputs["START_BUTTON"], inputs["STOP_BUTTON"]
    fault, reset = inputs["FAULT_DETECTED"], inputs["RESET_BUTTON"]
    pulse = start and not previous["StartEdge"]
    ack = reset and not previous["ResetEdge"]
    latched = fault or (previous["FAULT_LATCHED"] and not (ack and previous["RESET_READY"]))
    request = previous["MOTOR"] or (pulse and previous["STARTUP_READY"] and not reset)
    return dict(MOTOR=permit and request and not latched,
                FAULT_LIGHT=not fault if changed else latched,
                START_PULSE=pulse, RESET_PULSE=ack, FAULT_LATCHED=latched,
                STARTUP_READY=previous["STARTUP_READY"] or (not start and permit),
                RESET_READY=previous["RESET_READY"] or not reset,
                StartEdge=start, ResetEdge=reset)


def initial(graph, retained):
    return tuple(retained.get(name, False) for name in graph.state)


def step(name, graph, pair, inputs, changed):
    actual, expected = pair
    result = reference(name, dict(zip(graph.state, expected, strict=True)), inputs, changed)
    if result.keys() != set(graph.state):
        raise ValueError("Incomplete reference")
    return (graph.scan(actual, tuple(inputs[k] for k in graph.inputs)),
            tuple(result[k] for k in graph.state))


def compare(name, graph, changed=True):
    """BFS over all reachable candidate/spec pairs. Continue after the first discrepancy."""
    queue = deque()
    for bits in product((False, True), repeat=len(graph.retained)):
        seed = dict(zip(graph.retained, bits))
        state = initial(graph, seed)
        queue.append(((state, state), seed, []))
    seen = {item[0] for item in queue}
    vectors = [dict(zip(graph.inputs, bits))
               for bits in product((False, True), repeat=len(graph.inputs))]
    transitions = mismatches = 0
    witness = None
    while queue:
        pair, seed, prefix = queue.popleft()
        for inputs in vectors:
            nxt = step(name, graph, pair, inputs, changed)
            transitions += 1
            if nxt[0] != nxt[1]:
                mismatches += 1
                if witness is None:
                    delta = {k: dict(actual=a, expected=e)
                             for k, a, e in zip(graph.state, *nxt) if a != e}
                    witness = dict(retain=seed, inputs=prefix + [inputs], delta=delta)
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, seed, prefix + [inputs]))
    return dict(states=len(seen), transitions=transitions, mismatches=mismatches,
                counterexample=witness, passed=witness is None)


def passes_example(name, graph, example):
    state = initial(graph, example["retain"])
    pair = (state, state)
    for inputs in example["inputs"]:
        pair = step(name, graph, pair, inputs, True)
        if pair[0] != pair[1]:
            return False
    return True
