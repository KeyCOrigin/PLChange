"""Check every ST projection with archived bytes from MATIEC and a monotonic test clock."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from plcbench.history import NAME, choices, inputs, parse_atom, scan, simulate
from plcbench.workspace import ROOT, read, write, dump, sha
from scripts.history_intake import EV, STAGES, STORE, load_pair
from scripts.native_openplc import MATIEC

OUT = EV/"54-native"


def expression(text,k):
    # Only generated pin identifiers, approved operators and numeric literals reach the compiler.
    a = parse_atom(text,k)
    if a is None:
        raise ValueError("Invalid expression")
    if k=="time":
        return "TON",text.upper()
    if k=="edge":
        return "EDGE",a
    if k=="compare":
        right = a[2] if a[2].lstrip("-").isdigit() else "pin1"
        return "DINT","pin0 "+a[1]+" "+right
    pins = {}
    def alias(match):
        key = match[0].upper()
        if key in {"NOT","TRUE","FALSE","OR","XOR","AND"}:
            return key
        return pins.setdefault(key,"pin"+str(len(pins)))
    return "BOOL",re.sub(NAME,alias,text)


def material(extra=False):
    unique = {}
    manifest = []
    for split,stage in ({"next":"59-transfer"} if extra else STAGES).items():
        for t in read(EV/stage/"tasks.json"):
            _,sites,_ = load_pair(split,t)
            k = t["kind"]
            other = gzip.decompress((STORE/split/t["id"]/"after.xml.gz").read_bytes())
            child, = [q for q in scan(other) if q["line"]==t["new_line"] and q["kind"]==k]
            for i,s in enumerate(sites):
                values = [s["old"],*choices(s)]
                if s["line"]==t["line"]:
                    values.append(child["old"])
                for value in values:
                    key = expression(value,k)
                    entry = unique.setdefault(key,dict(kind=k,old=s["old"],value=value,domain=set()))
                    entry["domain"].update(inputs(s["old"],k))
                    manifest.append([split,t["id"],i,value,list(key)])
    return unique,manifest


def block(tag,kind,body):
    dtype = "DINT" if kind=="DINT" else "BOOL"
    header = [f"FUNCTION_BLOCK {tag}","VAR_INPUT",f" pin0, pin1, pin2, pin3 : {dtype};",
              "END_VAR","VAR_OUTPUT resultBit : BOOL; END_VAR"]
    if kind=="TON":
        header += ["VAR waitTime : TON; END_VAR",f"waitTime(IN := pin0, PT := {body});",
                   "resultBit := waitTime.Q;"]
    elif kind=="EDGE":
        header += [f"VAR triggerEdge : {body}; END_VAR","triggerEdge(CLK := pin0);",
                   "resultBit := triggerEdge.Q;"]
    else:
        header += [f"resultBit := {body};"]
    return "\n".join(header+["END_FUNCTION_BLOCK",""])


def harness(extra=False):
    sources,index = material(extra)
    st,expected = [],bytearray()
    c = ['#include <stdio.h>','#include "iec_std_lib.h"','#include "accessor.h"',
         '#include "POUS.h"','#include "POUS.c"','TIME __CURRENT_TIME;',
         "int main(void) {"]
    stats = Counter()
    for n,((kind,body),s) in enumerate(sorted(sources.items())):
        tag = f"CHECKCASE{n}"
        st.append(block(tag,kind,body))
        rows = []
        def sample(reset,at,pins,want):
            x = [int(bit) for bit in pins]
            rows.append([int(reset),at,*x,*([0]*(4-len(x)))])
            expected.append(want)
        for x in sorted(s["domain"]):
            want = simulate(s["value"],s["kind"],x)
            stats[kind]+=1
            if kind=="TON":
                sample(True,0,[1],0)
                sample(False,x,[1],want)
            elif kind=="EDGE":
                sample(True,0,[x[0]],int(x[0]==("1" if body=="R_TRIG" else "0")))
                sample(False,1,[x[1]],want)
            else:
                sample(True,0,[x] if isinstance(x,int) else x,want)
        if kind=="TON":
            t = parse_atom(body,"time")
            for start,ms,bit,want in [(1,0,1,0),(0,t-1,0,0),(0,t,1,0),
                                      (0,2*t-1,1,0),(0,2*t,1,1),(0,2*t+1,0,0)]:
                sample(start,ms,[bit],want)
            stats["restarts"]+=1
        values = ",".join("{"+",".join(map(str,row))+"}" for row in rows)
        c.extend(["{",f"static const int r[][6]={{{values}}};",f"{tag}_data__ ctx;",
                  "for(unsigned i=0;i<sizeof r/sizeof *r;i++){",
                  "const int *v=r[i]; __CURRENT_TIME.tv_sec=v[1]/1000;",
                  "__CURRENT_TIME.tv_nsec=(v[1]%1000)*1000000;",
                  f"if(v[0]){{ctx=({tag}_data__){{0}}; {tag}_init__(&ctx,0);}}",
                  *(f"ctx.PIN{j}.value=v[{j+2}];" for j in range(4)),
                  f"{tag}_body__(&ctx);","putchar(!!ctx.RESULTBIT.value);","}}"])
    c+=["return ferror(stdout);","}"]
    st = "\n".join(st).encode()
    harness = "\n".join(c).encode()
    report = dict(domains=dict(stats),unique=len(sources),entries=len(index),scans=len(expected),
                  manifest_sha=sha(dump(index).encode()),st_sha=sha(st),c_sha=sha(harness))
    return st,harness,bytes(expected),report


def compile_test(st,c,source,compiler):
    def cmd(*args):
        return subprocess.check_output(args,cwd=work).decode().strip()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if (cmd("git","-C",source,"rev-parse","HEAD")!=MATIEC or MATIEC[:12] not in cmd(compiler,"-v")
                or cmd("git","-C",source,"status","--porcelain","--untracked-files=no")):
            raise ValueError("Compiler and sources must match pinned MATIEC")
        (work/"cases.st").write_bytes(st)
        (work/"test.c").write_bytes(c)
        cmd(compiler,"-I",source/"lib","-T",work,work/"cases.st")
        cmd("clang","-std=gnu11","-O0","-I",source/"lib/C","test.c","-lm","-o","scan")
        return subprocess.check_output([work/"scan"],cwd=work),dict(
            rev=MATIEC,iec=cmd(compiler,"-v"),cc=cmd("clang","--version").splitlines()[0])


def check(build=None,extra=False):
    dest = EV/"60-review/native" if extra else OUT
    st,c,expected,r = harness(extra)
    if build:
        native,meta = compile_test(st,c,*build)
        write(dest/"compiler.json",meta)
        (dest/"outputs.bin.gz").write_bytes(gzip.compress(native,mtime=0))
    native = gzip.decompress((dest/"outputs.bin.gz").read_bytes())
    if read(dest/"compiler.json")["rev"]!=MATIEC:
        raise ValueError("Compiler changed")
    if len(native)!=len(expected):
        raise ValueError("Incomplete output")
    r.update(mismatch=[i for i,(x,y) in enumerate(zip(expected,native)) if x!=y],sha256=sha(native))
    if build:
        write(dest/"report.json",r)
    if r!=read(dest/"report.json") or r["mismatch"]:
        raise ValueError("Native disagreement")
    print(r["scans"],"scans",r["unique"],"blocks",r["domains"],"no mismatches")
    return r


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build",nargs=2,type=Path,metavar=("MATIEC","IEC2C"))
    p.add_argument("--extra",action="store_true")
    args=p.parse_args()
    check([x.resolve() for x in args.build] if args.build else None,args.extra)
