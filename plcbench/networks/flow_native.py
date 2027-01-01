"""Emit anonymous typed CASE/IF networks for the independent MATIEC runtime."""
from .timeline import OPS


def integer(i, cap=86400000):
    if type(i) is not int or abs(i)>cap:
        raise ValueError("invalid_number")
    return i


def literal(n,ty):
    integer(n)
    if ty=="bool" and n in (0,1):
        return ("FALSE","TRUE")[n]
    if ty=="time" and n>=0:
        return f"T#{n}ms"
    if ty=="int":
        return f"DINT#{n}"
    raise ValueError("invalid_constant")


def program(m,i):
    integer(i)
    kinds=m["stages"]
    size=len(kinds)
    width=len(m["ports"])
    if not 1<=size<=10 or width>10:
        raise ValueError("width")
    lines=[f"FUNCTION_BLOCK Slice{i}","VAR_INPUT"]
    lines.extend(f" bitIn{j}:BOOL;" for j in range(max(1,width)))
    lines+=["END_VAR","VAR"," noop:BOOL;"]
    types=dict(bool="BOOL",int="DINT",time="TIME")
    for j,(ty,v) in enumerate(zip(m["types"],m["first"],strict=True)):
        lines.append(f" cell{j}:{types[ty]}:={literal(v,ty)};")
    resets=[]
    bits=[]
    for j,k in enumerate(kinds):
        if k not in ("ton","tof","tp","r_trig","f_trig"):
            raise ValueError("kind")
        lines.append(f" stage{j}:{k.upper()}; seen{j}:BOOL; visits{j}:DINT;")
        resets.append(f"if (mask & {1<<j}) {k.upper()}_init__(&p.STAGE{j},0);")
        shift=10 if size>4 else 4
        bits.extend([f"(!!p.STAGE{j}.Q.value << {j})",f"(!!p.SEEN{j}.value << {shift+j})",
                     f"(p.VISITS{j}.value << {shift*2})"])
        if size<=4:
            bits.append(f"((p.VISITS{j}.value>1) << {20+j})")
    if size>4:
        repeated=" || ".join(f"p.VISITS{j}.value>1" for j in range(size))
        bits.append(f"(({repeated}) << 30)")
    r=m["register"]
    if r is not None:
        integer(r)
        v=integer(m["first"][r])
        if m["types"][r] not in ("int","bool") or size!=1:
            raise ValueError("register")
        resets.append(f"if (mask & 2) p.CELL{r}.value={v};")
        bits.append(f"((p.CELL{r}.value!={v})*34)")
    lines+=["END_VAR"]
    for j in range(size):
        lines.append(f"seen{j}:=FALSE; visits{j}:=0;")
    for j,k in enumerate(m["ports"]):
        lines.append(f"cell{integer(k)}:=bitIn{j};")

    def expr(e):
        op,a=e[:2]
        if op=="const":
            return literal(a,e[2])
        if op=="v":
            return f"cell{integer(a)}"
        if op in ("q","et"):
            return f"stage{integer(a)}.{op.upper()}"
        if op=="not":
            return f"(NOT {expr(a)})"
        if op in OPS and (op not in ("/","mod") or e[2][0]=="const" and e[2][1]>0):
            return f"({expr(a)} {op.upper()} {expr(e[2])})"
        raise ValueError("operator")

    def emit(ops):
        if not ops:
            lines.append("noop:=FALSE;")
        for op,a,*args in ops:
            if op=="set":
                lines.append(f"cell{integer(a)}:={expr(args[0])};")
            elif op=="call":
                j=integer(a)
                pin="CLK" if kinds[j].endswith("trig") else "IN"
                actual=[f"{key}:={expr(e)}" for key,e in zip((pin,"PT"),args,strict=True) if e]
                lines.append(f"stage{j}({', '.join(actual)});")
                lines.append(f"seen{j}:=seen{j} OR stage{j}.Q; visits{j}:=visits{j}+1;")
            elif op in ("if","case"):
                if op=="case":
                    lines.append(f"CASE {expr(a)} OF")
                for b,(match,body) in enumerate(args[0] if op=="case" else a):
                    if op=="case":
                        lines.append(",".join(str(integer(x,32767)) for x in match)+":")
                    else:
                        lines.append(("ELSIF " if b else "IF ")+expr(match)+" THEN")
                    emit(body)
                if args[-1]:
                    lines.append("ELSE")
                    emit(args[-1])
                lines.append(f"END_{op.upper()};")
            else:
                raise ValueError("statement")
    emit(m["ops"])
    lines+=["END_FUNCTION_BLOCK",""]
    inputs="\n".join(f"p.BITIN{j}.value=(sig[t]>>{j})&1;" for j in range(width))
    wrapper=f"""
void slice_{i}(int *sig, int *times, int n, int cut, int mask, int *out) {{
    SLICE{i}_data__ p = {{0}};
    SLICE{i}_init__(&p,0);
    for (int t=0; t<n; t++) {{
        __CURRENT_TIME.tv_sec=times[t]/1000;
        __CURRENT_TIME.tv_nsec=(times[t]%1000)*1000000;
        if (t==cut) {{ {' '.join(resets)} }}
        {inputs}
        SLICE{i}_body__(&p);
        out[t] = {' + '.join(bits)};
    }}
}}
"""
    return "\n".join(lines),wrapper
