"""Perturb only historical inputs. Check instance isolation, missing paths and scope conflicts."""
from collections import Counter
import sys
from ..core.data import ROOT
from ..networks.callgraph import Project
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp140 import source_files

BASE=ROOT/"evidence/141-conflicts"


def mutate(out):
    _,f=next(source_files())
    db,app,unit=f.values()
    name=b"CapDistributorDelayToStart"
    whole=b'"DB_Global".Par.'+name
    rows=[]
    def record(mode,files,expected):
        project=Project(files)
        hits=[r for r in project.timers() if r["name"]=="capstartdelay"]
        rows.append(dict(mode=mode,expected=expected,files=project.sources,
                         observed=[r["ms"] for r in hits],records=hits))
    for shift in (0,31):
        for mode in ("base","rename","db_change","pass_override","missing_parent","missing_db",
                     "alias_write","aggregate_write","ambiguous","noise","conflict","dynamic"):
            a,b,c=db,app,unit
            answer=[1000]
            if mode=="rename":
                def change(src):
                    return src.replace(name,b"NewTime").replace(b"DB_Global",b"OtherTable").replace(
                        b"FB_OpenPointsSupervisor",b"AnotherCell")
                a,b,c=map(change,(a,b,c))
            if mode=="db_change":
                a=a.replace(name+b" := T#1s;",name+b" := T#750ms;")
                answer=[750]
            if mode=="pass_override":
                b=b.replace(whole,b"T#999ms")
                answer=[999]
            if mode in ("missing_parent","missing_db","alias_write","aggregate_write","ambiguous","conflict","dynamic"):
                answer=[None]
            files={"c.scl":c}
            if mode!="missing_db":
                files["d.scl"]=a
            if mode!="missing_parent":
                files["p.scl"]=b
            if mode in ("alias_write","aggregate_write"):
                key=whole if mode=="alias_write" else b'"DB_Global".Par'
                files["x.st"]=b"PROGRAM writer\n"+key+b":=runtime;\nEND_PROGRAM"
            if mode=="ambiguous":
                files["d2.scl"]=a
            if mode=="noise":
                files["x.st"]=b"PROGRAM distractor\nVAR CONSTANT "+name+b": TIME:=T#2s; END_VAR\nEND_PROGRAM"
            if mode=="conflict":
                files["d.scl"]=a.replace(name+b" := T#1s;",name+b" := T#1s;\nPar."+name+b":=T#2s;")
            if mode=="dynamic":
                files["p.scl"]=b.replace(whole,b"ADD("+whole+b",T#1ms)")
            record(f"{mode}-{shift}",{k:b"\n"*shift+v.removeprefix(b"\xef\xbb\xbf")
                                       for k,v in reversed(list(files.items()))},answer)
    jsonl(out/"cases.jsonl.gz",rows)
    return dict(source_mutations=len(rows))


def nested(depth,count,variant):
    end=b"FUNCTION_BLOCK F0\nVAR_INPUT lag:time; END_VAR\nVAR t:TON; END_VAR\nt(IN:=a,PT:=lag);"
    files={"0.st":end}
    for i in range(1,depth):
        files[str(i)+".st"]=(f"FUNCTION_BLOCK F{i}\nVAR_INPUT lag:time; END_VAR\n"
                              f"VAR x:F{i-1}; END_VAR\nx(lag:=lag);").encode()
    typ=f"F{depth-1}"
    names=[f"inst{i}" for i in range(count)]
    expected=[]
    body=[]
    decl=""
    for i,name in enumerate(names):
        v=21+i
        expr=f"T#{v}ms"
        if variant=="constant":
            decl+=f"VAR CONSTANT v{i}: TIME:={expr}; END_VAR\n"
            expr=f"v{i}"
        if variant=="shadow":
            decl+=f"VAR v{i}: BOOL; END_VAR\n"
            expr=f"v{i}"
            v=None
        if variant=="missing" and i%2==0:
            v=None
        if variant=="duplicate":
            expr+=",lag:=T#1ms"
            v=None
        if variant=="write":
            decl+=f"VAR v{i}: TIME:={expr}; END_VAR\n"
            body.append(f"v{i}:=x;")
            expr=f"v{i}"
            v=None
        body.append(name+"("+("" if variant=="missing" and i%2==0 else "lag:="+expr)+");")
        expected.append(v)
    files["app.st"]=(f"PROGRAM main\nVAR {','.join(names)}:{typ}; END_VAR\n"+decl+"\n".join(body)).encode()
    rows=list(Project(files).timers())
    if depth>=12:
        expected=[None]
    return dict(mode=f"{variant}/{depth}/{count}",expected=expected,observed=[r["ms"] for r in rows],
                statuses=[r["status"] for r in rows])


def run(out):
    check_native(BASE/"mutations")
    original=read_rows(BASE/"mutations/cases.jsonl.gz")
    synthetic=[nested(d,n,s) for d in (1,2,4,8,11,12) for n in (1,2,5)
               for s in ("literal","constant","missing","shadow","duplicate","write")]
    rows=original+synthetic
    bad=[r for r in rows if r["observed"]!=r["expected"]]
    jsonl(out/"layers.jsonl.gz",synthetic)
    jsonl(out/"failures.jsonl.gz",bad)
    return dict(source=len(original),generated=len(synthetic),failed=[r["mode"] for r in bad],
                paths=sum(len(r["observed"]) for r in rows),abstained=sum(r["observed"].count(None) for r in rows),
                generated_status=dict(Counter(x for r in synthetic for x in r["statuses"])))


if __name__=="__main__":
    flag="--mutate" in sys.argv
    if flag:
        sys.argv.remove("--mutate")
    command(mutate if flag else run,__doc__)
