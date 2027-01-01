"""Check archived Git objects or retrieve missing, fixed public objects without code search."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from plcbench.audit import exp139,exp150,exp177,exp187,exp196
from plcbench.audit.common import read_rows
from plcbench.networks.intake import fetch,git_id


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch",action="store_true",help="Allow retrieval of missing blobs by pinned ID")
    args=p.parse_args()
    groups=dict(PLC_PROJECTS=exp139.selection()+exp150.selection(),PLC_SEVENTH=exp177.selection(),
                PLC_EIGHTH=exp187.selection(),PLC_EXTRA=read_rows(exp196.BASE/"extra.jsonl"))
    for key,items in groups.items():
        if not os.getenv(key):
            p.error(f"Set {key} to its local cache directory")
        cache=Path(os.environ[key])
        if args.fetch:
            cache.mkdir(parents=True,exist_ok=True)

        def valid(item):
            path=cache/item["blob"]
            if args.fetch and not path.exists():
                fetch(item,cache)
            return path.is_file() and git_id(path.read_bytes())==item["blob"]

        rows=list({t["blob"]:t for t in items}.values())
        with ThreadPoolExecutor(6) as pool:
            bad=[t["blob"] for t,ok in zip(rows,pool.map(valid,rows),strict=True) if not ok]
        print(key,len(rows)-len(bad),"/",len(rows),flush=True)
        if bad:
            raise SystemExit("Missing or changed object IDs: "+", ".join(bad))


if __name__=="__main__":
    main()
