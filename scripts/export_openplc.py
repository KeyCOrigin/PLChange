"""Create or revalidate the three final offline engineering packages and failure index."""
import argparse
import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from plcbench.ldagent import restore
from plcbench.logic import equal
from plcbench.openplc import FIXTURES, LD
from plcbench.workspace import ROOT, dump, read, sha, write
from scripts.check_openplc import collect
from scripts.native_openplc import check as check_native

DELIVERY = ROOT / "evidence/18-delivery"


def attempt_log(index):
    table = StringIO()
    out = csv.writer(table, lineterminator="\n")
    out.writerow(["record", "parent", "edit", "passed", "states", "transitions",
                  "mismatches", "counterexample", "ld_sha256"])
    failures = attempts = 0
    for label, digest in sorted(index.items()):
        if label.endswith("/00"):
            continue
        path = label + ".json"
        row = read(ROOT / "evidence" / path)
        result = row["result"]
        attempts += 1
        failures += not result["passed"]
        out.writerow([path, row["base"], dump(row["action"]), result["passed"], result["states"],
                      result["transitions"], result["mismatches"], dump(result["counterexample"]), digest])
    return table.getvalue().encode(), dict(attempts=attempts, failed_attempts=failures)


def archive(path, files, create):
    if create:
        with ZipFile(path, "x") as bundle:
            for name, content in sorted(files.items()):
                entry = ZipInfo(name)
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as bundle:
        if sorted(bundle.namelist()) != sorted(files):
            raise ValueError("Unexpected package entries")
        for name, content in files.items():
            if bundle.getinfo(name).file_size != len(content) or bundle.read(name) != content:
                raise ValueError(f"Package file changed: {name}")


def audit(folder=DELIVERY, create=False):
    results, index, versions = collect()
    native = check_native(versions, index)
    log, counts = attempt_log(index)
    if create:
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "attempts.csv").write_bytes(log)
    if (folder / "attempts.csv").read_bytes() != log:
        raise ValueError("Incorrect failure ledger")
    packages = {}
    with TemporaryDirectory() as tmp:
        for name, job in read(FIXTURES / "jobs.json").items():
            run = "16-probe/" + job["split"] + "-model"
            src = ROOT / "evidence" / run
            dest = Path(tmp) / name
            record = restore(src, name, dest)
            info = results[run][name]
            digest = info["artifact"]
            if (not record["result"]["passed"] or record["sha256"] != digest
                    or digest != sha((dest / "project" / LD).read_bytes()) or digest not in versions):
                raise ValueError("Unverified release file")
            files = {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob("*") if p.is_file()}
            bundle = folder / (name + ".zip")
            archive(bundle, files, create)
            packages[name] = dict(run=run, edits=info["edits"], failed=info["failures"],
                                  model_calls=info["calls"], ld_sha256=digest,
                                  zip_sha256=sha(bundle.read_bytes()), **record["result"])
    report = dict(experiments=len(results), episodes=sum(len(v) for v in results.values()),
                  **counts, native=native, packages=packages)
    if create:
        write(folder / "report.json", report)
    if not equal(read(folder / "report.json"), report):
        raise ValueError("Delivery report changed")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", type=Path, help="build in a new directory instead of checking the archive")
    args = parser.parse_args()
    print(dump(audit(args.create or DELIVERY, create=args.create is not None)))
