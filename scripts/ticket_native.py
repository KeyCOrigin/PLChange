"""Independently evaluate anonymous, typed expression projections with MATIEC."""
from collections import Counter
import argparse
from pathlib import Path
import json
import gzip
import re
import math

from plcbench.issue_st import parse,scan,interpret
from scripts.ticket_intake import workspace,EV,STAGES,sha,dump,read,write
from scripts.history_native import compile_test

OUT=EV/"66-native"


def normalized(node,names):
    op,*args=node
    if op=="var":
        return "pin"+str(names.index(args[0]))
    if op=="const":
        return str(args[0]).upper() if type(args[0]) is bool else str(float(args[0]))
    subs=[normalized(a,names) for a in args]
    if op in ("min","max","limit"):
        return op.upper()+"("+",".join(subs)+")"
    if op.startswith("u"):
        return "("+op[1:].upper()+" "+subs[0]+")"
    return "("+(" "+op.upper()+" ").join(subs)+")"


def records(split):
    return json.loads(gzip.decompress((STAGES[split]/"records.json.gz").read_bytes()))


def project(split):
    data=[]
    entries={r["id"]:r for r in records(split)}
    for t in read(STAGES[split]/"intake.json"):
        if t["reason"]!="admitted":
            continue
        rec=entries[t["id"]]
        files,old,goals,targets=workspace(t)
        for (file,line),g in goals.items():
            ix=int(file.split(".")[0])
            code=next(s.text for s in scan(old[files[ix]]) if s.line==line)
            names=sorted(g["variables"])
            domains=[g["variables"][n] for n in names]
            rows=[[x[n] for n in names] for x,_,_ in g["rows"]]
            values={"before":[code],"target":[targets[(file,line)]]}
            for events in rec["runs"].values():
                for e in events:
                    if e["file"]==ix and e.get("line")==line and "checked" in e:
                        values.setdefault(e["result"],[]).append(e["value"])
            for kind,variants in values.items():
                for s in sorted(set(variants)):
                    expr=normalized(parse(s),names)
                    data.append(dict(split=split,id=t["id"],file=ix,line=line,kind=kind,expr=expr,
                                     output=g["kind"],domains=domains,rows=rows))
    return data


def harness(projections):
    st=[]
    c=['#include <stdio.h>','#include "iec_std_lib.h"','#include "accessor.h"',
       '#include "POUS.h"','#include "POUS.c"','TIME __CURRENT_TIME;','int main(void){']
    expected=[]
    def dtype(k):
        return {"num":"LREAL","bool":"BOOL"}[k]
    for i,item in enumerate(projections):
        tag="PROJ"+str(i)
        decls=[]
        for j,d in enumerate(item["domains"]):
            decls.append(f" pin{j} : {dtype(d)};")
        expr=item["expr"]
        ast=parse(expr)
        if normalized(ast,["pin"+str(k) for k in range(len(decls))])!=expr:
            raise ValueError("Projection format")
        st.extend(["FUNCTION_BLOCK "+tag,"VAR_INPUT",*(decls or [" unused : BOOL;"]),"END_VAR",
                   "VAR_OUTPUT"," valueOut : "+dtype(item["output"])+";","END_VAR",
                   "valueOut := "+expr+";","END_FUNCTION_BLOCK",""])
        rows=item["rows"]
        inputs=[]
        for seq in rows:
            names={f"pin{j}":x for j,x in enumerate(seq)}
            expected.append(float(interpret(ast,names)))
            inputs.append("{"+",".join(str(float(v)) for v in seq or [0])+"}")
        c.extend(["{",f"static const double r[][{max(1,len(decls))}]={{"+",".join(inputs)+"};",
                  "for (int i=0; i<sizeof(r)/sizeof(*r); i++){",
                  f"{tag}_data__ ctx={{0}};",f"{tag}_init__(&ctx,0);",
                  *(f"ctx.PIN{j}.value=r[i][{j}];" for j in range(len(decls))),
                  f"{tag}_body__(&ctx);",'printf("%.17g\\n",(double)ctx.VALUEOUT.value);',"}}"])
    c+=["return ferror(stdout);","}"]
    return "\n".join(st).encode(),"\n".join(c).encode(),expected


def summarize(data,actual):
    st,c,expected=harness(data)
    native=[float(x) for x in actual.splitlines()]
    if len(expected)!=len(native):
        raise ValueError("Length mismatch")
    groups={}
    failures=[]
    offset=0
    for item in data:
        k=item["split"]+"_"+item["kind"]
        bucket=groups.setdefault(k,dict(blocks=0,scans=0,differences=0))
        bucket["blocks"]+=1
        for seq in item["rows"]:
            ref,got=expected[offset],native[offset]
            offset+=1
            bucket["scans"]+=1
            if not math.isclose(ref,got,abs_tol=1e-10,rel_tol=1e-10):
                bucket["differences"]+=1
                failures.append(dict(id=item["id"],kind=item["kind"],line=item["line"],
                                     x=seq,python=ref,matiec=got))
    return dict(n=offset,groups=groups,differences=len(failures),st=sha(st),c=sha(c),
                source=sha(dump(data).encode()),native=sha(actual)),failures


def verify(build=None,source=False):
    path=OUT/"projections.json.gz"
    dest=OUT/"native.txt.gz"
    errors=OUT/"mismatches.json.gz"
    if build or source:
        data=project("dev")+project("first")
    else:
        data=json.loads(gzip.decompress(path.read_bytes()))
    if build:
        raw,metadata=compile_test(*harness(data)[:2],*build)
        write(OUT/"compiler.json",metadata)
        path.write_bytes(gzip.compress(dump(data).encode(),mtime=0))
        dest.write_bytes(gzip.compress(raw,mtime=0))
    if gzip.decompress(path.read_bytes()).decode()!=dump(data):
        raise ValueError("Projection drift")
    summary,failures=summarize(data,gzip.decompress(dest.read_bytes()))
    if build:
        write(OUT/"report.json",summary)
        errors.write_bytes(gzip.compress(dump(failures).encode(),mtime=0))
    if read(OUT/"report.json")!=summary or dump(failures)!=gzip.decompress(errors.read_bytes()).decode():
        raise ValueError("Native output drift")
    print(summary["n"],"scans",summary["differences"],"differences",summary["groups"])
    return summary


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build",nargs=2,type=Path)
    p.add_argument("--source",action="store_true")
    a=p.parse_args()
    verify([v.resolve() for v in a.build] if a.build else None,a.source)
