"""Build a pinned MATIEC probe in a temporary directory and execute a serial virtual clock."""
from contextlib import contextmanager
import ctypes as c
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ..core.data import sha
from .graph import KINDS, POLICIES

REV = "dd35fae5004b5c678a8e31d0afe96fd504f7166b"
HERE = Path(__file__).resolve().parent


def sources():
    return {file: sha((HERE / file).read_bytes()) for file in ("probe.st", "driver.c")}


@contextmanager
def compiled(matiec, compiler):
    tree, compiler = Path(matiec).resolve(), Path(compiler).resolve()
    with TemporaryDirectory() as tmp:
        build = Path(tmp)

        def run(*args):
            return subprocess.check_output(args, cwd=build, stderr=subprocess.STDOUT).decode().strip()

        version = run(compiler, "-v")
        if (run("git", "-C", tree, "rev-parse", "HEAD") != REV or REV[:12] not in version
                or run("git", "-C", tree, "status", "--porcelain", "--", "lib")):
            raise ValueError("Pinned, unmodified MATIEC library and matching compiler required")
        run(compiler, "-I", tree / "lib", "-T", build, HERE / "probe.st")
        lib = build / "probe.so"
        run("clang", "-std=gnu11", "-shared", "-fPIC", "-O1", "-I", tree / "lib/C",
            "-I", build, HERE / "driver.c", "-lm", "-o", lib)
        info = dict(revision=REV, compiler=version, clang=run("clang", "--version").splitlines()[0],
                    sources=sources(), generated={p: sha((build / p).read_bytes())
                                                  for p in ("POUS.h", "POUS.c")})
        yield Runtime(c.CDLL(str(lib))), info


class Runtime:
    def __init__(self, lib):
        self.lib = lib
        ptr, integer = c.c_void_p, c.c_int
        for f, args, ret in ((lib.probe_bytes, [], integer),
                             (lib.probe_init, [ptr] + [integer] * 4, None),
                             (lib.probe_read, [ptr, c.POINTER(integer)], None),
                             (lib.probe_scan, [ptr, integer, integer], integer),
                             (lib.probe_change, [ptr, integer], None)):
            f.argtypes, f.restype = args, ret
        self.buf = c.c_char * lib.probe_bytes()
        self.observation = (integer * 3)()

    def cold(self, cfg):
        kind, outer, pv, pt, _ = cfg
        if not (0 <= pv <= 32767 and outer in (0, 1) and 0 <= pt < 2 ** 31):
            raise ValueError("Configuration out of range")
        p = self.buf()
        self.lib.probe_init(p, KINDS.index(kind), outer, pv, pt)
        return p

    def state(self, p):
        self.lib.probe_read(p, self.observation)
        return tuple(self.observation)

    def scan(self, p, u, ms):
        if not (0 <= ms < 2 ** 31 and u in (0, 1, 2, 3)):
            raise ValueError("Bad input or timestamp")
        return self.lib.probe_scan(p, u, ms)

    def change(self, p, policy):
        child = self.buf.from_buffer_copy(p)
        self.lib.probe_change(child, POLICIES.index(policy))
        return child

    def trace(self, cfg, prefix, policy, suffix, times=None):
        """Execute actual instances across a cut. Both continuations use the same timestamps."""
        ms = cfg[-1] or 1
        n = len(prefix) + len(suffix)
        times = range(0, n * ms, ms) if times is None else times
        if len(times) != n or any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError("Require one increasing timestamp per scan")
        if cfg[-1] and any(u not in (0, 1) for u in (*prefix, *suffix)):
            raise ValueError("Timers have a single input")
        p = self.cold(cfg)
        q = "".join(str(self.scan(p, u, t)) for u, t in zip(prefix, times))
        alt = self.change(p, policy)
        before, after = self.state(p), self.state(alt)
        left, right = [], []
        for u, t in zip(suffix, times[len(prefix):]):
            left.append(str(self.scan(p, u, t)))
            right.append(str(self.scan(alt, u, t)))
        return dict(q=q, before=before, after=after, left="".join(left), right="".join(right))
