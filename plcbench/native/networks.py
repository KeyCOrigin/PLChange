"""Capture direct compiled traces of the normalized, anonymous connected block pairs."""
import subprocess
from ..audit.common import command, jsonl, read_rows
from ..core.data import sha, write
from ..networks.intake import BENCH, select
from ..networks.native import build_networks
from ..networks.sim import probes


def networks(base=BENCH):
    records = read_rows(base / "extraction/inventory.jsonl.gz")
    nets = {}
    for source, row in zip(select(), records, strict=True):
        if source["blob"] != row["blob"]:
            raise ValueError("Frozen intake changed")
        for sample in row["matches"]:
            if nets.setdefault(sample["key"], sample["net"]) != sample["net"]:
                raise ValueError("Conflicting structure key")
    return records, nets


def capture(nets, generator):
    rows, builds, failed = [], [], {}

    def batch(keys):
        if not keys:
            return
        try:
            with build_networks({k: nets[k] for k in keys}) as (execute, info):
                builds.append(dict(info, keys=keys))
                for k in keys:
                    for job in generator(nets[k]):
                        paths = [execute(k, job["signals"], job["times"], job["cut"], m) for m in (0, 1, 2)]
                        rows.append(dict(key=k, probe=job["probe"], paths=paths))
        except subprocess.CalledProcessError as err:
            if len(keys) == 1:
                failed[keys[0]] = sha(err.output)
            else:
                batch(keys[:len(keys)//2])
                batch(keys[len(keys)//2:])

    batch(sorted(nets))
    return rows, builds, failed


def run(out):
    _, nets = networks()
    rows, builds, failed = capture(nets, probes)
    jsonl(out / "runs.jsonl.gz", rows)
    write(out / "build.json", builds)
    return dict(structures=len(nets), failed=failed, probes=len(rows))


if __name__ == "__main__":
    command(run, __doc__)
