"""Restricted CASE adapter. Parse a bounded typed fragment into data, emit anonymous ST only."""
import re

from .callgraph import IDENT,arguments
from .extract import boolean

INPUTS=("bactivate","bproductpresent","bemergencystop")
OUTPUTS=("bfault","bprocessing","bprocesscomplete")
TIMERS=("tonwaittimeout","tonprocesstimer","toncompletedelay")
TOKEN=re.compile(r"\s*(?:"
                 r"(?P<if>if)\s+(?P<predicate>[^;]{1,180}?)\s+then\b|"
                 r"(?P<case>case)\s+(?P<index>"+IDENT+r")\s+of\b|"
                 r"(?P<branch>[0-4])\s*:|"
                 r"(?P<end>end_if|end_case|else|return)\b\s*;?|"
                 r"(?P<write>"+IDENT+r")\s*:=\s*(?P<rhs>[^;]{1,180});|"
                 r"(?P<timer>"+IDENT+r")\s*\((?P<args>[^;]{1,180})\)\s*;)")


def chart(unit):
    """Accept one integer CASE, Boolean assignments, IFs and explicit constant TON enables."""
    variables={k:v for k,v in unit.variables.items() if v["type"] in ("int","bool")}
    names=list(variables)
    for n in INPUTS+OUTPUTS:
        if variables[n]["type"]!="bool":
            raise ValueError("Wrong interface")
    for k,v in variables.items():
        if (v["kind"] not in ("var_input","var_output","var") or
                (v["value"] or "").strip() not in ("","false","0")):
            raise ValueError("Unsupported init")
    for n in TIMERS:
        if unit.variables[n]["type"]!="ton":
            raise ValueError("Unsupported block")
    exprs={n:i for i,n in enumerate(names)}
    wires={n+".q":i for i,n in enumerate(TIMERS)}

    def expr(text):
        ports=exprs.copy()
        tree=boolean(text,wires,ports)
        if ports!=exprs:
            raise ValueError("Unknown operand")
        return tree

    body=unit.src.rsplit("end_var",1)[1]
    body=body[:body.index("end_case")+len("end_case")]
    stack=[]
    nodes=[]
    pos=0
    while pos<len(body):
        m=TOKEN.match(body,pos)
        if not m or len(nodes)>256:
            raise ValueError("Unsupported CASE statement")
        pos=m.end()
        if m["if"]:
            nodes.append(["if",expr(m["predicate"])])
            stack.append("end_if")
        elif m["case"]:
            if stack or variables[m["index"]]["type"]!="int":
                raise ValueError("Bad switch")
            nodes.append(["case",exprs[m["index"]]])
            stack.append("end_case")
        elif m["branch"]:
            if stack!=["end_case"]:
                raise ValueError("Bad branch")
            nodes.append(["branch",int(m["branch"])])
        elif m["end"]:
            if m["end"]=="else" and stack[-1:]!=["end_if"]:
                raise ValueError("Unexpected else")
            if m["end"] not in ("return","else") and (not stack or stack.pop()!=m["end"]):
                raise ValueError("Unbalanced")
            nodes.append([m["end"]])
        elif m["write"]:
            key,rhs=m["write"],m["rhs"].strip()
            if key in INPUTS or key not in exprs:
                raise ValueError("Bad assignment")
            if variables[key]["type"]=="int":
                if not re.fullmatch("[0-4]",rhs):
                    raise ValueError("Integer expression")
                value=["integer",int(rhs)]
            else:
                value=expr(rhs)
            nodes.append(["assign",exprs[key],value])
        else:
            k=TIMERS.index(m["timer"])
            args=arguments(m["args"])
            if args!={"in":"false"} and args!={"in":"true","pt":("twaittimeout","tprocesstime","tcompletedelay")[k]}:
                raise ValueError("Unrecognized timer path")
            nodes.append(["invoke",k,int(args["in"]=="true")])
    if stack or [t[1] for t in nodes if t[0]=="branch"]!=list(range(5)):
        raise ValueError("Unexpected arms")
    return dict(nodes=nodes,types=[variables[k]["type"] for k in names],
                inputs=[exprs[k] for k in INPUTS],outputs=[exprs[k] for k in OUTPUTS])


def render(spec,net,st,wrapper):
    """Reconstruct from finite opcodes. Source identifiers never enter the compiler."""
    if net["ports"]!=3 or len(net["blocks"])!=3 or any(b[0]!="ton" for b in net["blocks"]):
        raise ValueError("Expected three stages")
    def number(x,n):
        if type(x)!=int or not 0<=x<n:
            raise ValueError("Invalid integer")
        return x

    def var(x):
        return "local"+str(number(x,len(spec["types"])))

    def term(x):
        op,a,*rest=x
        if op=="port":
            return var(a)
        if op=="integer":
            return str(number(a,5))
        if op=="literal":
            return ("FALSE","TRUE")[number(a,2)]
        if op=="q":
            return f"stage{number(a,3)}.Q"
        if op=="not":
            return "(NOT "+term(a)+")"
        if op not in ("and","or","xor"):
            raise ValueError("Bad logic")
        return f"({term(a)} {op.upper()} {term(rest[0])})"

    head=st.split("stage0(IN",1)[0]
    declarations=[f" {var(i)} : "+{"bool":"BOOL","int":"INT"}[ty]+";" for i,ty in enumerate(spec["types"])]
    lines=[head.rstrip().removesuffix("END_VAR"),*declarations,"END_VAR"]
    lines.extend(f"{var(v)} := bitIn{number(i,3)};" for i,v in enumerate(spec["inputs"]))
    for op,*args in spec["nodes"]:
        if op=="if":
            lines.append("IF "+term(args[0])+" THEN")
        elif op=="case":
            lines.append("CASE "+var(args[0])+" OF")
        elif op=="branch":
            lines.append(str(number(args[0],5))+":")
        elif op=="else":
            lines.append("ELSE")
        elif op in ("return","end_case","end_if"):
            lines.append(op.upper()+";")
        elif op=="invoke":
            i=number(args[0],3)
            pt=number(net["blocks"][i][1],86400001)
            enable=("FALSE","TRUE")[number(args[1],2)]
            lines.append(f"stage{i}(IN:={enable}, PT:=T#{pt}ms);")
        elif op=="assign":
            lines.append(var(args[0])+" := "+term(args[1])+";")
        else:
            raise ValueError("Unknown opcode")
    packed=[f"{1<<i}*p.{var(v).upper()}.value" for i,v in enumerate(spec["outputs"])]
    packed.append("8*(p.STAGE0.Q.value||p.STAGE1.Q.value||p.STAGE2.Q.value)")
    wrapper,n=re.subn(r"out\[t\] = [^;]+;","out[t] = "+"+".join(packed)+";",wrapper)
    if n!=1:
        raise ValueError("Changed runtime")
    return "\n".join(lines+["END_FUNCTION_BLOCK",""]),wrapper


def reference(times,signals,pt,reset=None,cut=8):
    """Independent timestamp simulation, including non-execution and multiple calls in a scan."""
    start=[None]*3
    state=0
    fault=started=detected=False
    values=[]
    pulses=[]
    for i,(now,word) in enumerate(zip(times,signals,strict=True)):
        if i==cut and reset is not None:
            start[reset]=None
        enable,present,stop=[(word>>j)&1 for j in range(3)]
        processing=complete=False
        visible=False

        def done(k):
            if start[k] is None:
                start[k]=now
            elapsed=now-start[k]
            if elapsed>=pt[k]:
                pulses.append([i,k])
                return True
            return False

        if stop:
            fault=True
            state=4
            start[0]=start[1]=None
        elif state==0:
            fault=started=False
            start=[None]*3
            state=enable
        elif state==1:
            expired=done(0)
            if present and not detected:
                detected=True
                state=2
                start[0]=None
            elif expired:
                visible=True
                state=4
                fault=True
            if not enable:
                state=0
        elif state==2:
            processing=True
            if not started:
                start[1]=None
                started=True
            if done(1):
                state=3
                start[1]=None
            if not present:
                state=4
                fault=True
            if not enable:
                state=0
        elif state==3:
            complete=True
            if done(2) or not present:
                detected=False
                start[2]=None
                state=enable
        else:
            fault=True
            start=[None]*3
            if not enable:
                state=0
                detected=False
        values.append(format(int(fault)+2*int(processing)+4*int(complete)+8*int(visible),"x"))
    return "".join(values),pulses
