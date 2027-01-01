"""A wait-state path from the AOI source. Inputs are heartbeat and a start request."""
from ..verification.interval import tick


def controller(net, mode, st, wrapper):
    if mode == "free":
        return st, wrapper
    if (mode not in ("latch", "closed") or net["ports"] != 2 or
            [b[0] for b in net["blocks"]] != ["r_trig", "f_trig", "ton"] or
            st.count("stage2(IN := ((bitIn1 AND") != 1):
        raise ValueError("Not the pinned heartbeat program")
    st = st.replace("stage2(IN := ((bitIn1 AND", "stage2(IN := ((running AND")
    st = st.replace(" stage0 :", " running, halted : BOOL;\n stage0 :")
    # The monitor runs before the state transition, including on the error-entry scan.
    update = """IF halted THEN
    running := FALSE;
ELSIF running THEN
    halted := stage2.Q;
ELSIF bitIn1 THEN
    running := TRUE;
END_IF;
"""
    if mode == "latch":
        update = "running := running OR bitIn1;\n"
    return st.replace("END_FUNCTION_BLOCK", update+"END_FUNCTION_BLOCK"), wrapper


def simulate(signals, times, pt, reset, mode, cut=8):
    if mode not in ("free", "latch", "closed"):
        raise ValueError("Invalid path")
    starts = next((i for i, v in enumerate(signals) if v & 2), len(times))
    until = len(times)
    up = down = 0
    age = None
    trace, applied = [], []
    for i, (word, now) in enumerate(zip(signals, times, strict=True)):
        if i == cut:
            if reset == 0:
                up = 0
            elif reset == 1:
                down = 0
            elif reset == 2:
                age = None
        x = word & 1
        r, f = x & (1-up), (1-x) & (1-down)
        up, down = x, 1-x
        active = word >> 1 if mode == "free" else int(starts < i < until)
        applied.append(x+2*active)
        age, q = tick("TON", pt, age, active and not (r or f), now-times[i-1] if i else 0)
        if mode == "closed" and q:
            until = min(until, i+2)
        trace.append(str(r+2*f+4*q))
    return "".join(trace), applied


def start_for(words):
    first = next((i for i, x in enumerate(words) if x & 2), None)
    if first == 0:
        return None
    return [(x & 1) + 2*int(first == i+1) for i, x in enumerate(words)]
