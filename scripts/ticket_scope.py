"""Review structural alignment and cross-check a two-output, stateful negative control."""
import argparse
from itertools import product
from pathlib import Path
import re

from plcbench.issue_st import aligned, same
from plcbench.ticket_repair import meta
from scripts.ticket_sources import EV, git, read, write, sha, dump
from scripts.ticket_gap import cases, workspace
from scripts.ticket_crosscheck import pack, unpack
from scripts.history_native import compile_test, MATIEC

OUT=EV/"76-scope"
STIMULI=((False,0.0),(True,12.5),(True,35.98),(False,99.0))
BODIES={
    "old":"remember := valid;\nsaved := SEL(valid, LREAL#0.0, sampleIn);",
    "true_only":"remember := TRUE;\nsaved := SEL(valid, LREAL#0.0, sampleIn);",
    "flag_only":"remember := remember OR valid;\nsaved := SEL(valid, LREAL#0.0, sampleIn);",
    "hold_both":"IF valid THEN\nremember := TRUE;\nsaved := sampleIn;\n"
                "ELSIF NOT remember THEN\nsaved := LREAL#0.0;\nEND_IF;",
}


def depth(raw,line):
    prefix=raw.decode().splitlines()[:line-1]
    body="\n".join(prefix).rsplit("<ST><![CDATA[",1)[-1]
    body=re.sub(r"\(\*.*?\*\)|//[^\n]*","",body,flags=re.S)
    return len(re.findall(r"(?im)^\s*IF\b",body))-len(re.findall(r"(?im)^\s*END_IF\b",body))


def scope():
    report=[]
    for split,t in cases():
        files,old,goals,_=workspace(t)
        checks=[]
        for fn,n in goals:
            path=files[int(fn.split(".")[0])]
            a=old[path]
            b=git(t["repo"],"show",t["commit"]+":"+path)
            x,y=next((x,y) for x,y,_ in aligned(a,b) if x.line==n)
            left,right=meta(x.text)[1],meta(y.text)[1]
            d0,d1=depth(a,n),depth(b,y.line)
            flags=[]
            if re.search("version|build",Path(path).stem,re.I) and re.search("build|version|revision",x.key,re.I):
                flags.append("metadata")
            if x.key in ("if","elsif","while") and left and right and left.keys().isdisjoint(right):
                flags.append("disjoint_conditions")
            if d0!=d1:
                flags.append("branch_depth")
            if t["id"]=="BROTLib--HalfBROT-152":
                def collapse(z):
                    return re.sub(r"\s+","",re.sub(r"//[^\n]*","",z.decode())).lower()
                if ("brestoretarget:=bcalibrated;frestoretarget:=sel(bcalibrated,0.0,ftarget);" not in collapse(a)
                    or "ifbcalibratedthenbrestoretarget:=true;frestoretarget:=ftarget;elsifnotbrestoretargetthenfrestoretarget:=0.0;end_if"
                    not in collapse(b)):
                    raise ValueError("Retention slice changed")
            checks.append(dict(line=n,after_line=y.line,depth=[d0,d1],flags=flags,shared=len(left.keys()&right)))
        report.append(dict(id=t["id"],split=split,sites=checks,ambiguous=any(s["flags"] for s in checks)))
    return report


def sequences():
    for n in range(1,5):
        yield from product(range(len(STIMULI)),repeat=n)


def spec(prefix):
    last=next((STIMULI[i][1] for i in reversed(prefix) if STIMULI[i][0]),None)
    return (last is not None,0.0 if last is None else last)


def build():
    st=[]
    c=['#include <stdio.h>','#include "iec_std_lib.h"','#include "accessor.h"',
       '#include "POUS.h"','#include "POUS.c"','TIME __CURRENT_TIME;','int main(void){']
    rows=[[int(k==0),int(STIMULI[v][0]),STIMULI[v][1]] for seq in sequences() for k,v in enumerate(seq)]
    c.append("static const double table[][3]={"+",".join("{"+",".join(map(str,r))+"}" for r in rows)+"};")
    for i,body in enumerate(BODIES.values()):
        tag="MEMOCASE"+str(i)
        st.extend([f"FUNCTION_BLOCK {tag}","VAR_INPUT"," valid : BOOL;"," sampleIn : LREAL;","END_VAR",
                   "VAR_OUTPUT"," remember : BOOL;"," saved : LREAL;","END_VAR",body,"END_FUNCTION_BLOCK",""])
        c.extend(["{",f"{tag}_data__ block={{0}};","for (unsigned i=0;i<sizeof table/sizeof *table;i++){",
                  f"if(table[i][0]){{block=({tag}_data__){{0}}; {tag}_init__(&block,0);}}",
                  "block.VALID.value=table[i][1]; block.SAMPLEIN.value=table[i][2];",f"{tag}_body__(&block);",
                  'printf("%d %.17g\\n",!!block.REMEMBER.value,block.SAVED.value);',"}}"])
    return "\n".join(st).encode(),"\n".join(c+["return ferror(stdout);","}"]).encode()


def measure(raw):
    output=iter(raw.decode().splitlines())
    miss=[]
    results={}
    for mode in BODIES:
        accepted=[]
        for seq in sequences():
            ok=True
            for i in range(1,len(seq)+1):
                bit,value=next(output).split()
                actual=bool(int(bit)),float(value)
                truth=spec(seq[:i])
                if not all(same(a,b) for a,b in zip(actual,truth)):
                    ok=False
                    miss.append(dict(mode=mode,seq=seq,step=i,actual=actual,expected=truth))
            if ok:
                accepted.append(seq)
        results[mode]=dict(passed=len(accepted),n=sum(1 for _ in sequences()),passes_retry=(2,0) in accepted,
                           first_failure=next((list(v["seq"]) for v in miss if v["mode"]==mode),None))
    if next(output,None) is not None:
        raise ValueError("Excess native output")
    return results,miss


def check(source=False,compiler=None,save=False):
    path=OUT/"alignment.json"
    summary=scope() if source or save else read(path)
    st,c=build()
    if compiler:
        values,receipt=compile_test(st,c,*compiler)
    else:
        values=(OUT/"outputs.txt").read_bytes()
    result,miss=measure(values)
    info=dict(implementations=result,st=sha(st),harness=sha(c),outputs=sha(values),
              steps=len(values.splitlines()),disagreements=len(miss),
              flagged=[r["id"] for r in summary if r["ambiguous"]],
              multi=[r["id"] for r in summary if len(r["sites"])>1])
    if save:
        if not compiler or path.exists():
            raise ValueError("Use the compiler and a new output directory")
        write(path,summary)
        write(OUT/"compiler.json",receipt)
        write(OUT/"report.json",info)
        (OUT/"outputs.txt").write_bytes(values)
        (OUT/"memory.st").write_bytes(st)
        pack(OUT/"mismatches.json.gz",miss)
    if (read(path)!=summary or read(OUT/"report.json")!=info or read(OUT/"compiler.json")["rev"]!=MATIEC
        or (OUT/"outputs.txt").read_bytes()!=values or (OUT/"memory.st").read_bytes()!=st
        or dump(unpack(OUT/"mismatches.json.gz"))!=dump(miss)):
        raise ValueError("Retention check changed")
    if result["true_only"]["passes_retry"] or result["hold_both"]["passed"]!=340:
        raise ValueError("Negative or positive control failed")
    print("Flagged for review",info["flagged"])
    print("Memory projection",info["steps"],"scans",result)
    return info


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--source",action="store_true")
    p.add_argument("--build",nargs=2,type=Path)
    a=p.parse_args()
    check(a.source,[v.resolve() for v in a.build] if a.build else None,a.save)
