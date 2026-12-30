"""Cross-check every unique replayed ladder with OpenPLC's LD walker and MATIEC."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from plcbench.logic import equal
from plcbench.workspace import ROOT, dump, read, sha, write
from scripts.check_openplc import collect

NATIVE = ROOT / "evidence/17-native"
MATIEC = "dd35fae5004b5c678a8e31d0afe96fd504f7166b"
EDITOR = ROOT / "scripts/editor-sources.json"


def label(key, name):
    return "LD_" + name.upper() + "_" + key[:12].upper()


def blocks(versions, bodies):
    """Wrap the actual emitted body in a test FB with writable state, without hardware I/O."""
    result = []
    for key, (name, diagram) in sorted(versions.items()):
        lines = ["FUNCTION_BLOCK " + label(key, name), "VAR_INPUT"]
        lines.extend(f"  {pin} : BOOL;" for pin in diagram.inputs)
        lines.extend(["END_VAR", "VAR"])
        lines.extend(f"  {pin} : {diagram.types[pin]};" for pin in diagram.state)
        lines.extend(["END_VAR", bodies[key].strip("\n"), "END_FUNCTION_BLOCK", ""])
        result.append("\n".join(lines))
    return "\n".join(result)


def harness(versions):
    lines = ['#include <stdio.h>', '#include "iec_std_lib.h"', '#include "accessor.h"',
             '#include "POUS.h"', '#include "POUS.c"', 'int main(void) {']
    for key, (name, diagram) in sorted(versions.items()):
        fb = label(key, name)
        fields = ["ctx." + pin.upper() + (".M" if diagram.types[pin] == "R_TRIG" else "") + ".value"
                  for pin in (*diagram.state, *diagram.inputs)]
        lines.extend([f"  for (unsigned x = 0; x < {1 << len(fields)}; ++x) {{",
                      f"    {fb}_data__ ctx = {{0}};", f"    {fb}_init__(&ctx, 0);"])
        lines.extend(f"    {field} = (x >> {i}) & 1;" for i, field in enumerate(fields))
        lines.append(f"    {fb}_body__(&ctx);")
        lines.extend(f"    putchar({field});" for field in fields[:len(diagram.state)])
        lines.append("  }")
    return "\n".join([*lines, "  return ferror(stdout);", "}", ""])


def scan_table(graph):
    """Little-endian vector index, then one byte per post-scan bit in declaration order."""
    n = len(graph.state)
    width = n + len(graph.inputs)
    data = bytearray()
    for x in range(1 << width):
        bits = tuple(bool(x & (1 << i)) for i in range(width))
        data.extend(graph.scan(bits[:n], bits[n:]))
    return bytes(data)


def compare_tables(versions, native):
    offset = scans = 0
    details = {}
    for key, (name, diagram) in sorted(versions.items()):
        expected = scan_table(diagram)
        actual = native[offset:offset + len(expected)]
        if expected != actual:
            pos = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b), len(actual))
            vector, bit = divmod(pos, len(diagram.state))
            raise ValueError(f"{name}/{key} mismatch at vector {vector} bit {diagram.state[bit]}")
        count = len(expected) // len(diagram.state)
        details[key] = dict(block=label(key, name), state=list(diagram.state), inputs=diagram.inputs,
                            offset=offset, scans=count, bytes=len(expected), sha256=sha(actual))
        offset += len(expected)
        scans += count
    if len(native) != offset:
        raise ValueError("Extra native results")
    return dict(files=details, scans=scans, mismatches=0, native_sha256=sha(native))


def run(command, cwd=None, data=None):
    return subprocess.run(command, cwd=cwd, input=data, stdout=subprocess.PIPE,
                          check=True, timeout=120).stdout


def compile_all(versions, folder, editor, matiec, compiler):
    rev = run(["git", "-C", matiec, "rev-parse", "HEAD"]).decode().strip()
    version = run([compiler, "-v"]).decode().strip()
    if (rev != MATIEC or rev[:12] not in version or
            run(["git", "-C", matiec, "status", "--porcelain", "--untracked-files=no"])):
        raise ValueError("Expected pinned MATIEC sources and matching compiler")
    source = {key: g.render().decode() for key, (_, g) in versions.items()}
    output = run(["node", ROOT / "scripts/emit_openplc.mjs", editor], data=dump(source).encode())
    bodies = json.loads(output)
    if bodies.keys() != versions.keys():
        raise ValueError("Missing LD translation")
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "bodies.json", bodies)
    program = blocks(versions, bodies)
    (folder / "cases.st").write_text(program, encoding="utf-8")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "harness.c").write_text(harness(versions), encoding="utf-8")
        run([compiler.resolve(), "-I", matiec.resolve() / "lib", "-T", work,
             folder.resolve() / "cases.st"], cwd=work)
        run(["clang", "-std=gnu11", "-O1", "-I", matiec.resolve() / "lib/C",
             "harness.c", "-lm", "-o", "run"], cwd=work)
        raw = run([work / "run"], cwd=work)
    (folder / "vectors.bin.gz").write_bytes(gzip.compress(raw, mtime=0))
    write(folder / "build.json", dict(matiec=rev, version=version, editor=read(EDITOR)["commit"],
          node=run(["node", "--version"]).decode().strip(),
          clang=run(["clang", "--version"]).decode().splitlines()[0],
          harness_sha256=sha(harness(versions).encode()), st_sha256=sha(program.encode())))
    return raw


def report(versions, index, raw):
    table = compare_tables(versions, raw)
    return dict(snapshots=len(index), unique=len(versions), **table)


def check(versions, index, folder=NATIVE):
    """No Node or C compiler needed to compare all stored native output bytes again."""
    if read(folder / "rounds.json") != index:
        raise ValueError("Changed snapshot inventory")
    tools = read(folder / "build.json")
    bodies = read(folder / "bodies.json")
    program = blocks(versions, bodies).encode()
    if (bodies.keys() != versions.keys() or tools["editor"] != read(EDITOR)["commit"]
            or tools["matiec"] != MATIEC or tools["harness_sha256"] != sha(harness(versions).encode())
            or program != (folder / "cases.st").read_bytes() or sha(program) != tools["st_sha256"]):
        raise ValueError("Changed native test inputs")
    with gzip.open(folder / "vectors.bin.gz", "rb") as stream:
        raw = stream.read(8_000_000)
    data = report(versions, index, raw)
    if not equal(data, read(folder / "summary.json")):
        raise ValueError("Changed native summary")
    return {k: v for k, v in data.items() if k != "files"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, help="new output directory for a fresh compilation")
    parser.add_argument("--editor", type=Path, help="OpenPLC Editor source tree")
    parser.add_argument("--matiec", type=Path, help="pinned clean MATIEC checkout")
    parser.add_argument("--iec2c", type=Path)
    args = parser.parse_args()
    if args.build and not all((args.editor, args.matiec, args.iec2c)):
        parser.error("A fresh build requires --editor, --matiec and --iec2c")
    _, index, versions = collect()
    if args.build:
        raw = compile_all(versions, args.build, args.editor, args.matiec, args.iec2c)
        write(args.build / "rounds.json", index)
        write(args.build / "summary.json", report(versions, index, raw))
    print(dump(check(versions, index, args.build or NATIVE)))


if __name__ == "__main__":
    main()
