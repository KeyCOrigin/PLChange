"""Independent scan interpreter for anonymized control slices. Times are absolute milliseconds."""
from dataclasses import dataclass
import operator

OPS={"and":operator.and_,"or":operator.or_,"xor":operator.xor,"=":operator.eq,
     "<>":operator.ne,"<":operator.lt,">":operator.gt,">=":operator.ge,"<=":operator.le,
     "+":operator.add,"-":operator.sub,"/":lambda a,b:int(a/b),"mod":lambda a,b:a-int(a/b)*b}


@dataclass
class State:
    kind:str
    previous:int=0
    source:int=0
    pt:int=0
    q:int=0
    elapsed:int=0
    start:object=None
    latched:bool=False

    def invoke(self,t,enable,preset):
        if enable is not None:
            self.source=int(enable)
        if preset is not None:
            self.pt=preset
        x=self.source
        if self.kind in ("r_trig","f_trig"):
            sample=x if self.kind=="r_trig" else 1-x
            self.q=int(sample and not self.previous)
            self.previous=sample
            return
        rising=x and not self.previous
        falling=self.previous and not x
        self.previous=x
        reset=(self.kind=="ton" and not x) or (self.kind=="tof" and x)
        if reset:
            self.start=None
            self.elapsed=0
            self.latched=False
        elif self.start is None:
            if (falling if self.kind=="tof" else rising):
                self.start=t
                self.elapsed=0
        elif not self.latched:
            self.elapsed=min(self.pt,t-self.start)
            self.latched=t-self.start>=self.pt
        if self.kind=="ton":
            self.q=int(self.latched)
        elif self.kind=="tof":
            self.q=int(x or self.start is not None and not self.latched)
        elif self.kind=="tp":
            self.q=int(self.start is not None and not self.latched)
            if self.latched and not x:
                self.start=None
                self.elapsed=0
                self.latched=False
        else:
            raise ValueError("state_kind")


def run(model,job,reset=None,*,variant="ordered",record=False):
    """Return tuples of end-of-scan Q, any high Q after a call, total calls, and repeated calls."""
    if variant not in ("ordered","cold_registers","old_q","once"):
        raise ValueError("variant")
    values=model["first"].copy()
    stages=[State(k) for k in model["stages"]]
    reg=model["register"]
    results=[]
    log=[]

    def read(e):
        tag,i=e[0],e[1]
        if tag=="v":
            return values[i]
        if tag=="const":
            return i
        if tag=="q":
            return prior[i] if variant=="old_q" else stages[i].q
        if tag=="et":
            return stages[i].elapsed
        if tag=="not":
            return 1-int(read(i))
        v=int(OPS[tag](read(i),read(e[2])))
        if abs(v)>2147483647:
            raise ValueError("integer_overflow")
        return v

    def execute(seq):
        nonlocal high
        for n in seq:
            op,i=n[:2]
            if op=="set":
                values[i]=read(n[2])
            elif op=="call":
                if variant=="once" and visits[i]:
                    continue
                visits[i]+=1
                stages[i].invoke(now,read(n[2]) if n[2] else None,read(n[3]) if n[3] else None)
                high|=stages[i].q<<i
                if record:
                    events.append([i,stages[i].source,stages[i].pt,stages[i].q,stages[i].elapsed])
            elif op=="if":
                for cond,body in i:
                    if read(cond):
                        execute(body)
                        break
                else:
                    execute(n[2])
            elif op=="case":
                selector=read(i)
                for labels,body in n[2]:
                    if selector in labels:
                        execute(body)
                        break
                else:
                    execute(n[3])
            else:
                raise ValueError("opcode")

    for index,(now,signals) in enumerate(zip(job["times"],job["signals"],strict=True)):
        if variant=="cold_registers":
            values[:]=model["first"]
        if index==job["cut"] and reset is not None:
            if reset<len(stages):
                stages[reset]=State(stages[reset].kind)
            elif reg is not None and reset==len(stages):
                values[reg]=model["first"][reg]
            else:
                raise ValueError("unknown_reset")
        for j,k in enumerate(model["ports"]):
            values[k]=(signals>>j)&1
        high=0
        visits=[0]*len(stages)
        prior=[s.q for s in stages]
        events=[]
        execute(model["ops"])
        q=sum(t.q<<j for j,t in enumerate(stages))
        if reg is not None and values[reg]!=model["first"][reg]:
            high|=1<<len(stages)
            q|=1<<len(stages)
        duplicate=sum((v>1)<<j for j,v in enumerate(visits))
        if len(stages)>4:
            results.append(q|(high<<10)|(sum(visits)<<20)|(int(bool(duplicate))<<30))
        else:
            results.append(q|(high<<4)|(sum(visits)<<8)|(duplicate<<20))
        if record:
            log.append(dict(scan=index,time=now,signals=signals,events=events,values=values.copy(),
                            q=q,high=high,visits=visits))
    return (results,log) if record else results


def channel(trace,position=0):
    return "".join(format((v>>position)&15,"x") for v in trace)
