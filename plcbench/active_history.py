"""Choose the test sequence before each submission. The goal stays behind a callback."""
from functools import lru_cache
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .delegate import duration, label, select_action, tests, words
from .history import mutate, reread
from .workspace import dump,sha

SCHEDULES = ("forward","reverse","split","isolate")


def handoff(p):
    if p.route in ("clear","forced"):
        return False
    text = p.note.lower()
    if p.sites[0]["kind"]=="time":
        return bool(duration(text) or re.search(r"increas|decreas|extend|shorter|longer|faster|slower|reduc",text))
    tokens = set(re.findall(r"\b[A-Z]{2,5}\b",p.note))-{"ENH","FIX","TST","BUG","MNT","WIP","DEV","FIS"}
    return bool(max(p.scores)>0 or tokens or re.search(r"\b(enable|disable|inver\w*|negat\w*|active.low)\b",text))


class Verifier:
    """Return one measurement on probe or the earliest mismatch in the proposed permutation."""
    def __init__(self,goal):
        self._goal = goal

    def probe(self,point):
        i,j = point
        return self._goal[i][j]

    def check(self,actual,order):
        if (len(order)!=sum(map(len,actual)) or len(set(order))!=len(order)
                or any(not (0<=i<len(actual) and 0<=j<len(actual[i])) for i,j in order)):
            raise ValueError("Incomplete verification schedule")
        for n,(i,j) in enumerate(order,1):
            wanted = self.probe((i,j))
            if wanted!=actual[i][j]:
                return (i,j),wanted,n
        return None,None,len(order)


def planner(p):
    # Bit sets count dissenting public hypotheses. No target or previous oracle order is available.
    points = [(i,j) for i,row in enumerate(p.base) for j in range(len(row))]
    masks = {x:sum(1<<a for a,table in enumerate(p.tables) if table[x[0]][x[1]]) for x in points}

    @lru_cache(1024)
    def order(remaining,chosen,mode):
        if mode=="forward":
            return tuple(points)
        if mode=="reverse":
            return tuple(reversed(points))
        if mode not in SCHEDULES:
            raise ValueError("Unknown schedule")
        active = sum(1<<k for k in remaining)
        def rank(x):
            count = (active&masks[x]).bit_count()
            n = len(remaining)-count if p.tables[chosen][x[0]][x[1]] else count
            if not n:
                return len(remaining)+1
            return n if mode=="isolate" else abs(len(remaining)-2*n)
        return tuple(sorted(points,key=rank))
    return order


def execute(old,p,verifier,schedule,mode,opening=None,export=None):
    remaining = list(range(len(p.actions)))
    events = []
    writes,probes,cost = 0,0,0
    result = "budget"
    with TemporaryDirectory() as tmp:
        d = Path(tmp) if export is None else Path(export)
        d.mkdir(exist_ok=export is None)
        (d/"v0.xml").write_bytes(old)
        for turn in range(5):
            left = 5-turn
            bank = tests(p,remaining) if turn and left>1 and probes<2 else []
            model = turn==0 and opening is not None
            act = opening if model else select_action(p,remaining,bank,"balanced",left,3-writes)
            e = dict(turn=turn+1,remaining=len(remaining),action=act,actor="model" if model else "local")
            events.append(e)
            if set(act)=={"probe"} and act["probe"] in range(len(bank)):
                point = bank[act["probe"]]
                y = verifier.probe(point)
                e["status"] = "tested"
                probes+=1
            elif set(act)=={"edit"} and act["edit"] in remaining:
                k = act["edit"]
                i,v = p.actions[k]
                # Commit to a complete verification plan before observing the hidden behavior.
                plan = schedule(tuple(remaining),k,mode)
                e["plan"] = sha(dump(plan).encode())
                writes+=1
                path = d/f"v{writes}.xml"
                path.write_bytes(mutate((d/"v0.xml").read_bytes(),p.sites[i],v))
                buf = path.read_bytes()
                actual = reread(old,buf,p.sites,(i,v))
                if actual!=p.tables[k]:
                    raise ValueError("Unexpected on-disk program")
                point,y,n = verifier.check(actual,plan)
                cost+=n
                e.update(checked=n,version=writes,digest=sha(buf),site=i,value=v,base=0)
                if point is None:
                    e["status"] = result = "verified"
                    break
                e.update(status="failed",observed=actual[point[0]][point[1]])
                remaining.remove(k)
            else:
                e["status"]="invalid"
                continue
            i,j = point
            e.update(required=y,stimulus=label(p,i,j))
            remaining = [k for k in remaining if p.tables[k][i][j]==y]
            e["left"] = len(remaining)
            if not remaining:
                raise ValueError("Inconsistent feedback")
            if writes==3:
                break
    return dict(events=events,status=result,writes=writes,probes=probes,
                checked=cost,mode=mode,model=opening is not None)
