"""Generate only bounded ST from validated, anonymous Boolean trees. Never compile upstream files."""
from contextlib import contextmanager
import ctypes as c
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

from ..native.bridge import REV
from ..native.capture import CACHE
from ..core.data import sha


def st_expr(node, width, stages=2):
    op, a, *args = node
    if op in ("q", "literal", "port") and type(a) is int and not args:
        if op == "port" and a in range(width):
            return f"bitIn{a}"
        if a in range(stages) and op == "q":
            return f"stage{a}.Q"
        if a in (0, 1) and op == "literal":
            return ("FALSE", "TRUE")[a]
    if op == "not" and not args:
        return f"(NOT {st_expr(a, width, stages)})"
    if op in ("and", "or", "xor") and len(args) == 1:
        return f"({st_expr(a, width, stages)} {op.upper()} {st_expr(args[0], width, stages)})"
    raise ValueError("Unsupported AST")


def program(net, i):
    width = net["ports"]
    if type(width) is not int or not 0 <= width <= 6 or len(net["blocks"]) not in (2, 3, 4):
        raise ValueError("Bad network")
    lines = [f"FUNCTION_BLOCK Slice{i}", "VAR_INPUT"]
    for j in range(max(1, width)):
        lines.append(f" bitIn{j} : BOOL;")
    lines += ["END_VAR", "VAR"]
    calls, resets = [], []
    for k, (kind, pt, tree) in enumerate(net["blocks"]):
        if kind not in ("ton", "tof", "r_trig", "f_trig") or type(pt) is not int or not 0 <= pt <= 86400000:
            raise ValueError("Bad block")
        lines.append(f" stage{k} : {kind.upper()};")
        val = st_expr(tree, width, len(net["blocks"]))
        args = f"IN := {val}, PT := T#{pt}ms" if kind in ("ton", "tof") else f"CLK := {val}"
        calls.append(f"stage{k}({args});")
        resets.append(f"if (mask & {1<<k}) {kind.upper()}_init__(&p.STAGE{k},0);")
    st = "\n".join([*lines, "END_VAR", *calls, "END_FUNCTION_BLOCK", ""])
    inputs = "\n".join(f"p.BITIN{j}.value = (sig[t] >> {j}) & 1;" for j in range(width))
    extra = "".join(f" + {1<<i}*p.STAGE{i}.Q.value" for i in range(2,len(net["blocks"])))
    wrapper = f"""
void slice_{i}(int *sig, int *times, int n, int cut, int mask, int *out) {{
    SLICE{i}_data__ p = {{0}};
    SLICE{i}_init__(&p,0);
    for (int t=0; t<n; t++) {{
        __CURRENT_TIME.tv_sec = times[t]/1000;
        __CURRENT_TIME.tv_nsec = (times[t]%1000)*1000000;
        if (t == cut) {{ {' '.join(resets)} }}
        {inputs}
        SLICE{i}_body__(&p);
        out[t] = p.STAGE0.Q.value + 2*p.STAGE1.Q.value{extra};
    }}
}}
"""
    return st, wrapper


HEADER = """#include "iec_std_lib.h"
#include "accessor.h"
#include "POUS.h"
#include "POUS.c"
TIME __CURRENT_TIME;
"""


@contextmanager
def build_networks(nets, *, inspect_edges=False, heartbeat=None, statechart=None, flow=False):
    tree = Path(os.getenv("MATIEC_SRC", CACHE / "matiec")).resolve()
    compiler = Path(os.getenv("IEC2C", CACHE / "build-mat/bin/iec2c")).resolve()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)

        def run(*args):
            return subprocess.check_output(args, cwd=folder, stderr=subprocess.STDOUT).decode().strip()

        if (run("git", "-C", tree, "rev-parse", "HEAD") != REV or REV[:12] not in run(compiler, "-v")
                or run("git", "-C", tree, "status", "--porcelain", "--", "lib")):
            raise ValueError("Unrecognized MATIEC build")
        keys = sorted(nets)
        emit = program
        if flow:
            if inspect_edges or heartbeat is not None or statechart is not None:
                raise ValueError("Conflicting native protocols")
            from .flow_native import program as emit
        generated = [emit(nets[key], n) for n, key in enumerate(keys)]
        if heartbeat is not None:
            from .heartbeat import controller
            if inspect_edges:
                raise ValueError("Different native protocols")
            generated = [controller(nets[key], heartbeat[key], *programs)
                         for key, programs in zip(keys, generated, strict=True)]
        if statechart is not None:
            from .station import render
            if heartbeat is not None or inspect_edges:
                raise ValueError("Conflicting native protocols")
            generated = [render(statechart, nets[key], *pair)
                         for key, pair in zip(keys, generated, strict=True)]
        st = "\n".join(s for s, _ in generated)
        header = HEADER
        if inspect_edges:
            header += "static int bits;\nint edge_bits(void) { return bits; }\n"
            for i, key in enumerate(keys):
                if [b[0] for b in nets[key]["blocks"][1:]] != ["r_trig", "r_trig"]:
                    raise ValueError("Memory probe requires two trailing rising edges")
                body = f"SLICE{i}_body__(&p);"
                original, wrapper = generated[i]
                if wrapper.count(body) != 1:
                    raise ValueError("Unexpected generated call")
                probe = ("if (t == cut) bits = p.STAGE1.M.value + 2*p.STAGE2.M.value;\n"
                         + body + "\nif (t == cut) bits += 4*p.STAGE1.M.value;")
                generated[i] = original, wrapper.replace(body, probe)
        source = header + "".join(s for _, s in generated)
        (folder/"network.st").write_text(st)
        (folder/"runtime.c").write_text(source)
        run(compiler, "-I", tree/"lib", "-T", folder, folder/"network.st")
        run("clang", "-O1", "-std=gnu11", "-shared", "-fPIC", "-I", tree/"lib/C",
            "runtime.c", "-lm", "-o", "network.so")
        lib = c.CDLL(str(folder/"network.so"))
        functions = {}
        for i, key in enumerate(keys):
            fn = getattr(lib, "slice_"+str(i))
            ptr = c.POINTER(c.c_int)
            fn.argtypes = [ptr, ptr, c.c_int, c.c_int, c.c_int, ptr]
            fn.restype = None
            functions[key] = fn

        def execute(key, signals, times, cut, mask):
            n = len(signals)
            if (n != len(times) or not 0 < cut < n or not all(0 <= t < 2**31 for t in times)
                    or any(b <= a for a, b in zip(times, times[1:]))):
                raise ValueError("Bad scan clock")
            arr = c.c_int * n
            result = arr()
            functions[key](arr(*signals), arr(*times), n, cut, mask, result)
            if flow:
                return list(result)
            trace = "".join(format(v,"x") for v in result)
            if inspect_edges:
                return trace, lib.edge_bits()
            return trace

        yield execute, dict(matiec=REV, clang=run("clang", "--version").splitlines()[0],
                            st=sha(st.encode()), adapter=sha(source.encode()))
