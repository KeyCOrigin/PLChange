"""Small structured ST front end. Parse control boundaries before doing any data slicing."""
from dataclasses import dataclass
import re

from .callgraph import IDENT,NAME,VARS,literal

# Unsupported tokens stay in the stream. They can only disappear with a dead assignment.
TIME=r"(?:time|t)#[0-9][a-z0-9_.]*"
LEX=re.compile(r"\s+|:=|=>|<>|<=|>=|\.\.|"+TIME+"|"+NAME+r"|\d+|.")
OPS={"or":1,"xor":2,"and":3,"&":3,"=":4,"<>":4,"<":4,">":4,"<=":4,">=":4,"+":5,"-":5,"/":6,"mod":6}
ENDS={"end_if","elsif","else","end_case"}
LOOPS={"for","while","repeat","goto","jump","exit","continue","end_for","end_while","until"}
STATES={"ton","tof","tp","r_trig","f_trig"}
TIMED={"ton","tof","tp"}


def name(token):
    return bool(re.fullmatch(NAME,token))


def const(value,kind="int"):
    return ["const",value,kind]


def names(expr):
    if expr[0]=="id":
        yield expr[1]
    for a in expr[1:]:
        if isinstance(a,list):
            yield from names(a)


def expression(tokens):
    """Opaque expressions may survive syntax parsing but must not be executed."""
    if not tokens or len(tokens)>192:
        return ["unsupported"]
    i=0
    def read(level):
        nonlocal i
        t=tokens[i]
        i+=1
        if t=="(":
            v=read(0)
            if tokens[i]!=")":
                raise ValueError
            i+=1
        elif t=="not":
            v=["not",read(7)]
        elif t in ("true","false"):
            v=const(int(t=="true"),"bool")
        elif t=="-" and tokens[i].isdecimal():
            v=const(-int(tokens[i]))
            i+=1
        elif t.isdecimal():
            v=const(int(t))
        elif literal(t) is not None:
            v=const(literal(t),"time")
        elif name(t):
            v=["id",t]
        else:
            raise ValueError
        while i<len(tokens) and OPS.get(tokens[i],-1)>=level:
            op=tokens[i]
            i+=1
            v=["and" if op=="&" else op,v,read(OPS[op]+1)]
        return v
    try:
        result=read(0)
        if i==len(tokens):
            return result
    except (ValueError,IndexError):
        pass
    return ["unsupported"]


def tokens(s):
    return [m[0] for m in LEX.finditer(s) if not m[0].isspace()]


def actuals(parts):
    """Return named inputs, outputs and a possible single positional input."""
    args={}
    outputs={}
    start=level=0
    for i,t in enumerate(parts+[","]):
        level+=int(t=="(")-int(t==")")
        if level<0:
            raise ValueError("unbalanced_argument")
        if t!="," or level:
            continue
        group=parts[start:i]
        start=i+1
        if not group:
            if parts:
                raise ValueError("empty_argument")
            continue
        if len(group)>1 and name(group[0]) and group[1] in (":=","=>"):
            k,op=group[:2]
            if k in args or k in outputs:
                raise ValueError("duplicate_argument")
            if op=="=>":
                if len(group)==2:
                    continue
                if len(group)!=3 or not name(group[2]):
                    raise ValueError("output_target")
                outputs[k]=group[2]
            else:
                args[k]=expression(group[2:])
        elif not args and not outputs:
            args[""]=expression(group)
        else:
            raise ValueError("positional_arguments")
    if level:
        raise ValueError("unbalanced_argument")
    return args,outputs


def declarations(u):
    """Augment the existing declaration parser for IEC addresses and local enumerations."""
    d=dict(u.variables)
    enums={}
    for m in VARS.finditer(u.src):
        for entry in m[3].split(";"):
            a=re.fullmatch(r"\s*("+IDENT+r")\s+at\s+(%[iqm][a-z0-9.*]*)\s*:\s*("+IDENT+
                           r")\s*(?::=\s*(.+))?\s*",entry,re.S)
            if a:
                d[a[1]]=dict(kind="var_input" if a[2][1]=="i" else m[1],type=a[3],
                             value=a[4],address=a[2])
            enum=re.fullmatch(r"\s*("+IDENT+r")\s*:\s*\(\s*("+IDENT+r"(?:\s*,\s*"+IDENT+
                              r")+)\s*\)\s*(?::=\s*("+IDENT+r"))?\s*",entry)
            if enum:
                items=[x.strip() for x in enum[2].split(",")]
                for j,k in enumerate(items):
                    if k in enums or k in d:
                        raise ValueError("ambiguous_enum")
                    enums[k]=j
                d[enum[1]]=dict(kind=m[1],type="int",value=enum[3] or "0")
    return d,enums


@dataclass
class Statement:
    op:str
    line:int
    key:str=""
    expr:object=None
    arms:object=None
    otherwise:object=None


class Reader:
    def __init__(self,u):
        self.u=u
        regions=list(VARS.finditer(u.src))
        if not regions:
            raise ValueError("no_declarations")
        pos=regions[-1].end()
        tail=u.src[pos:]
        end=re.search(r"\bend_"+u.kind+r"\b",tail)
        body=tail[:end.start()] if end else tail
        if len(body)>70000:
            raise ValueError("body_limit")
        self.words=[]
        self.pos=[]
        for m in LEX.finditer(body):
            if not m[0].isspace():
                self.words.append(m[0])
                self.pos.append(pos+m.start())
        if len(self.words)>12000:
            raise ValueError("token_limit")
        self.i=0

    def look(self,n=0):
        return self.words[self.i+n] if self.i+n<len(self.words) else ""

    def consume(self,t):
        if self.look()!=t:
            raise ValueError("expected_"+t)
        self.i+=1

    def until(self,term):
        start=self.i
        while self.look() and self.look()!=term:
            if self.look() in ENDS|LOOPS|{"if","case",";"}:
                raise ValueError("unsupported_control")
            self.i+=1
        result=self.words[start:self.i]
        self.consume(term)
        return result

    def labels(self):
        j=0
        result=[]
        while self.look(j).isdecimal() or name(self.look(j)):
            result.append(self.look(j))
            if self.look(j+1)==":":
                return result
            if self.look(j+1)!=",":
                break
            j+=2
        return []

    def seq(self,depth=0,arm=False):
        if depth>18:
            raise ValueError("control_depth")
        nodes=[]
        while self.look() and self.look() not in ENDS:
            if arm and self.labels():
                break
            line=self.u.loc(self.pos[self.i])["line"]
            op=self.look()
            self.i+=1
            if op==";":
                continue
            if op in LOOPS or op in ("method","action"):
                raise ValueError("unsupported_control")
            if op in ("case","if"):
                arms=[]
                selector=None
                if op=="case":
                    selector=expression(self.until("of"))
                    while labels:=self.labels():
                        self.i+=2*len(labels)
                        arms.append(([expression([t]) for t in labels],self.seq(depth+1,True)))
                else:
                    arms.append((expression(self.until("then")),self.seq(depth+1)))
                    while self.look()=="elsif":
                        self.i+=1
                        arms.append((expression(self.until("then")),self.seq(depth+1)))
                default=[]
                if self.look()=="else":
                    self.i+=1
                    default=self.seq(depth+1)
                self.consume("end_"+op)
                if not arms:
                    raise ValueError("empty_control")
                nodes.append(Statement(op,line,expr=selector,arms=arms,otherwise=default))
            elif op=="return":
                nodes.append(Statement(op,line))
            elif name(op) and self.look() in ("[","."):
                # A write to part of a composite invalidates whole-object reads.
                # It is removable only outside the selected dependency cone.
                rest=self.until(";")
                if ":=" not in rest:
                    raise ValueError("indexed_statement")
                nodes.append(Statement("set",line,op,["unsupported"]))
            elif name(op) and self.look()==":=":
                self.i+=1
                nodes.append(Statement("set",line,op,expression(self.until(";"))))
            elif name(op) and self.look()=="(":
                parts=self.until(";")
                if not parts or parts[-1]!=")":
                    raise ValueError("call_syntax")
                args,outs=actuals(parts[1:-1])
                nodes.append(Statement("call",line,op,args,outs))
            else:
                raise ValueError("unsupported_statement")
        return nodes

    def parse(self):
        if self.look()=="begin":
            self.i+=1
        ops=self.seq()
        if self.look():
            raise ValueError("trailing_control")
        return ops
