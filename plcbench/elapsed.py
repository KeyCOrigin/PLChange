"""Non-intrusive elapsed-time probes inserted only into generated anonymous native wrappers."""
from contextlib import contextmanager
import ctypes as c
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from .networks.native import HEADER,REV
from .networks.flow import TIMED
from .networks.flow_native import program
from .core.data import sha


def instrument(model,index):
    st,wrapper=program(model,index)
    marker=f"SLICE{index}_body__(&p);"
    if wrapper.count(marker)!=1:
        raise ValueError("unknown native protocol")
    width=len(model["stages"])
    values=[]
    for i,kind in enumerate(model["stages"]):
        e=f"p.STAGE{i}.ET.value"
        v=f"{e}.tv_sec*1000+{e}.tv_nsec/1000000" if kind in TIMED else "0"
        values.append(f"out[(t-n+8)*{width}+{i}]={v};")
    # Only emit samples after body evaluation. Nothing is written back to the PLC state.
    source=wrapper.split(marker)[0]+marker+"\nif(t>=n-8) {"+"".join(values)+"}\n}\n}\n"
    return st,source


@contextmanager
def native(models):
    root=Path(os.environ["MATIEC_SRC"]).resolve()
    compiler=Path(os.environ["IEC2C"]).resolve()
    with TemporaryDirectory() as d:
        def run(*args):
            return subprocess.check_output(args,cwd=d,stderr=subprocess.STDOUT).decode()
        if (run("git","-C",root,"rev-parse","HEAD").strip()!=REV or REV[:12] not in run(compiler,"-v")
                or run("git","-C",root,"status","--porcelain","--","lib")):
            raise ValueError("compiler provenance")
        keys=sorted(models)
        programs=[instrument(models[k],i) for i,k in enumerate(keys)]
        st="\n".join(p[0] for p in programs)
        src=HEADER+"".join(p[1] for p in programs)
        folder=Path(d)
        (folder/"ages.st").write_text(st)
        (folder/"observe.c").write_text(src)
        run(compiler,"-I",root/"lib","-T",folder,folder/"ages.st")
        run("clang","-O1","-std=gnu11","-shared","-fPIC","-I",root/"lib/C","observe.c","-lm","-o","ages.so")
        lib=c.CDLL(str(folder/"ages.so"))
        ptr=c.POINTER(c.c_int)

        def execute(key,j,k):
            n=len(j["times"])
            if n<8 or n!=len(j["signals"]) or not 0<j["cut"]<n or any(not 0<=t<2**31 for t in j["times"]):
                raise ValueError("invalid job")
            width=len(models[key]["stages"])
            out=(c.c_int*(8*width))()
            fn=getattr(lib,"slice_"+str(keys.index(key)))
            fn.argtypes=[ptr,ptr,c.c_int,c.c_int,c.c_int,ptr]
            fn.restype=None
            array=c.c_int*n
            fn(array(*j["signals"]),array(*j["times"]),n,j["cut"],0 if k is None else 1<<k,out)
            return [list(out[i::width]) for i in range(width)]
        yield execute,dict(st=sha(st.encode()),source=sha(src.encode()),compiler=REV,keys=keys)
