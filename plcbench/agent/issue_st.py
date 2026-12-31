"""Bounded ST expression experiments. No eval, external functions or PLC runtime."""
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import product
import math
import re
from xml.etree import ElementTree as ET


NAME = r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*"
TIME = r"(?:t|time)#\d+(?:ms|s|m|h)\b"
TOKEN = re.compile(rf"{TIME}|{NAME}|\d+(?:\.\d+)?|<=|>=|<>|[+*=(),<>-]",re.I|re.ASCII)
BIND = {"or":1,"xor":2,"and":3,"=":4,"<>":4,"<":5,">":5,"<=":5,">=":5,
        "+":6,"-":6,"*":7}
BLOCK = re.compile(r"<(?:ST|Declaration)>\s*<!\[CDATA\[(.*?)\]\]>",re.S)
ROW = re.compile(rf"(?:(IF|ELSIF|WHILE)\s+(.+?)\s+(THEN|DO)|"
                 rf"(FOR\s+{NAME}\s*:=\s*\d+\s+TO)\s+(.+?)\s+((?:BY\s+\d+\s+)?DO)|"
                 rf"({NAME}(?:\s*:\s*(?:BOOL|L?REAL|U?D?INT|TIME))?\s*:=\s*)(.+?)([,;]))",re.I)


def literal(token):
    if "#" in token:
        v,unit=re.fullmatch(r"(?:t|time)#(\d+)(ms|s|m|h)",token).groups()
        n=int(v)*{"ms":1,"s":1000,"m":60000,"h":3600000}[unit]
        if n>2147483647:
            raise ValueError("Duration overflow")
        return n
    if token in ("true","false"):
        return token=="true"
    return float(token) if "." in token else int(token)


@lru_cache(maxsize=16384)
def parse(text):
    if not text.strip() or len(text)>240 or any(x in text for x in ("\n","\r","(*","*)","//","<!--","]]>")):
        raise ValueError("Unsafe or empty expression")
    tokens=[]
    pos=0
    for match in TOKEN.finditer(text):
        if text[pos:match.start()].strip():
            raise ValueError("Unsupported ST token")
        tokens.append(match.group().lower())
        pos=match.end()
    if text[pos:].strip() or not 0<len(tokens)<=80:
        raise ValueError("Invalid token count")
    tokens.append("")
    i=0

    def take(want=None):
        nonlocal i
        tok=tokens[i]
        if not tok or (want is not None and tok!=want):
            raise ValueError("Unexpected token")
        i+=1
        return tok

    def expr(power=0):
        tok=take()
        if tok=="(":
            node=expr()
            take(")")
        elif tok in ("not","-","+"):
            node=("u"+tok,expr(8))
        elif tok[0].isdigit() or "#" in tok or tok in ("true","false"):
            node=("const",literal(tok))
        elif tok in ("min","max","limit","len") and tokens[i]=="(":
            take("(")
            args=[expr()]
            for _ in range({"min":1,"max":1,"limit":2,"len":0}[tok]):
                take(",")
                args.append(expr())
            take(")")
            if tok=="len":
                if args[0][0]!="var":
                    raise ValueError("Only named string lengths")
                node=("var","len("+args[0][1]+")")
            else:
                node=(tok,*args)
        elif re.fullmatch(NAME,tok) and tok not in BIND and tok not in ("if","then","end_if","else","do"):
            node=("var",tok)
        else:
            raise ValueError("Expected an operand")
        while BIND.get(tokens[i],-1)>=power:
            op=take()
            node=(op,node,expr(BIND[op]+1))
        return node

    node=expr()
    if tokens[i]:
        raise ValueError("Trailing expression")
    return node


def interpret(node,x):
    op,*args=node
    if op=="var":
        return x[args[0]]
    if op=="const":
        return args[0]
    v=[interpret(a,x) for a in args]
    a=v[0]
    if op=="unot":return not a
    if op=="u-":return -a
    if op=="u+":return a
    b=v[1]
    if op=="and":return a and b
    if op=="or":return a or b
    if op=="xor":return a!=b
    if op=="=":return a==b
    if op=="<>":return a!=b
    if op=="<":return a<b
    if op==">":return a>b
    if op=="<=":return a<=b
    if op==">=":return a>=b
    if op=="+":return a+b
    if op=="-":return a-b
    if op=="*":return a*b
    if op=="min":return min(a,b)
    if op=="max":return max(a,b)
    if op=="limit":return min(max(a,b),v[2])
    raise ValueError("Unknown operator")


def signature(node,variables,constants,expected=None):
    op,*args=node
    if op=="var":
        name=args[0]
        kind=variables.get(name,"num" if name.startswith("len(") else expected or "bool")
        variables[name]=kind
    elif op=="const":
        kind="bool" if type(args[0]) is bool else "num"
        if kind=="num":
            constants.add(args[0])
    else:
        bool_ops=("and","or","xor","unot")
        kind="bool" if op in (*bool_ops,"=","<>","<",">","<=",">=") else "num"
        subtype="bool" if op in bool_ops else "num"
        if op in ("=","<>") and any(a[0]=="const" and type(a[1]) is bool for a in args):
            subtype="bool"
        for a in args:
            signature(a,variables,constants,subtype)
    if expected and kind!=expected:
        raise ValueError("Mixed expression domains")
    return kind


def same(a,b):
    if type(a) is bool or type(b) is bool:
        return type(a)==type(b) and a==b
    return math.isclose(a,b,abs_tol=1e-10,rel_tol=1e-10)


@dataclass(frozen=True)
class Site:
    line:int
    start:int
    end:int
    key:str
    code:str
    text:str

    def replace(self,source,text):
        parse(text)
        if source[self.start:self.end]!=self.text:
            raise ValueError("Source moved")
        return source[:self.start]+text+source[self.end:]


@lru_cache(maxsize=4096)
def scan(raw):
    if re.search(br"<!\s*(DOCTYPE|ENTITY)",raw,re.I):
        return ()
    try:
        ET.fromstring(raw)
        text=raw.decode("utf8")
    except (ET.ParseError,UnicodeError):
        return ()
    if "<!--" in text:
        text=re.sub(r"<!--.*?-->",lambda m: re.sub("[^\n]"," ",m.group()),text,flags=re.S)
    sites=[]
    for block in BLOCK.finditer(text):
        pos=block.start(1)
        comment=False
        for original in block.group(1).splitlines(keepends=True):
            line=original.split("//")[0]
            if "(*" in line: comment=True
            ignore=comment or "*)" in line
            if "*)" in line: comment=False
            code=line.strip()
            found=ROW.fullmatch(code) if not ignore else None
            if found:
                j=next(i for i in (1,4,7) if found[i])
                start=pos+line.index(code)+found.start(j+1)
                value=found[j+1]
                try:
                    if value.count("(")+1==value.count(")") and value.endswith(")") and found[j+2]==";":
                        value=value[:-1].rstrip()
                    parse(value)
                except ValueError:
                    pass
                else:
                    key=re.sub(r"\s+","",found[j].lower())
                    sites.append(Site(text.count("\n",0,start)+1,start,start+len(value),key,code,value))
            pos+=len(original)
    return tuple(sites)


def vectors(a,b):
    variables={}
    constants=set()
    new=parse(b.text)
    old=parse(a.text)
    kind="bool" if a.key in ("if","elsif","while") else None
    out=signature(new,variables,constants,kind)
    signature(old,variables,constants,out)
    if len(variables)>7 or any(abs(x)>2**31 for x in constants):
        raise ValueError("Too large")
    names=sorted(variables)
    nums={-2,-1,0,1,2,3,5,10,50,100}
    if any(isinstance(c,float) for c in constants) or "limit(" in a.text.lower():
        nums.update([0.25,0.5,0.75,1.5])
    for c in constants:
        nums.update((c-1,c,c+1))
    domains=[(False,True) if variables[k]=="bool" else sorted(n for n in nums
             if n>=0 or not k.startswith("len(")) for k in names]
    if math.prod(map(len,domains))>6144:
        raise ValueError("Grid too large")
    rows=[]
    for v in product(*domains):
        x=dict(zip(names,v))
        before,after=interpret(old,x),interpret(new,x)
        rows.append((x,before,after))
    if all(same(y,z) for _,y,z in rows):
        raise ValueError("No observable behavior change")
    return dict(variables=variables,kind=out,rows=rows)


def aligned(old,new):
    """Only accept isolated or one-to-one same-statement replacements within a diff hunk."""
    a=old.decode("utf8").splitlines()
    b=new.decode("utf8").splitlines()
    left,right=scan(old),scan(new)
    for tag,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if tag!="replace":
            continue
        src=[s for s in left if i<s.line<=j]
        dst=[s for s in right if k<s.line<=l]
        for x in src:
            matches=[y for y in dst if y.key==x.key]
            original=[y for y in src if y.key==x.key]
            if len(matches)==len(original):
                y=matches[original.index(x)]
            else:
                # An adjacent conditional may have been inserted or removed.
                def names(row):
                    return tuple(re.findall(NAME,row.text.lower()))
                paired=[s for s in matches if names(s)==names(x)]
                if not names(x) or len(paired)!=1 or sum(names(s)==names(x) for s in original)!=1:
                    continue
                y=paired[0]
            if x.text==y.text:
                continue
            if parse(x.text)[0]=="var" and parse(y.text)[0]=="var":
                continue
            try:
                result=vectors(x,y)
            except ValueError:
                continue
            if not all(re.search(r"(?i)(?<![\w.])"+re.escape(n.removeprefix("len(").removesuffix(")"))+r"(?![\w.])",
                                 old.decode()) for n in result["variables"]):
                continue
            yield x,y,result


def check_patch(old,path,line,value,goals):
    """Write a separate copy before evaluating. A different site never earns credit."""
    current=next((s for s in scan(old) if s.line==line),None)
    if not current:
        raise ValueError("No editable expression")
    node=parse(value)
    source=old.decode()
    edited=current.replace(source,value).encode()
    if edited==old:
        raise ValueError("Empty change")
    path.write_bytes(edited)
    buf=path.read_bytes()
    actual=next((s for s in scan(buf) if s.line==line),None)
    if not actual or actual.text!=value or actual.replace(buf.decode(),current.text)!=source:
        raise ValueError("Round trip failed")
    selected=goals.get((path.name,line))
    target=selected or next(iter(goals.values()))
    if selected:
        variables=dict(target["variables"])
        signature(node,variables,set(),target["kind"])
        if variables!=target["variables"]:
            raise ValueError("Unknown operand")
    for n,(inputs,previous,required) in enumerate(target["rows"],1):
        got=interpret(node,inputs) if selected else previous
        if not same(got,required):
            return dict(checked=n,bad=dict(inputs=inputs,observed=got,expected=required))
    return dict(checked=len(target["rows"]),bad=None)
