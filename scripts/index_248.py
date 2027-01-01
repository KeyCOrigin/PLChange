"""Metadata only. Keep failed queries, first head and immutable recursive tree."""
import json
import os
from pathlib import Path
from time import sleep
from index_218 import query
from trees_203 import trees
from plcbench.audit import exp247,exp248
from plcbench.audit.common import jsonl,read_rows

exp247.verify()
folder=Path(os.environ["PLC239"])/"metadata"
folder.mkdir(parents=True,exist_ok=True)
base=exp248.BASE
base.mkdir(exist_ok=True)
index=base/"index.jsonl.gz"
if not index.exists():
    pages=[]
    for i,args in enumerate(exp248.QUERIES):
        file=folder/f"{i:02}.json"
        if not file.exists():
            sleep(2.1)
            file.write_text(json.dumps(query(*args)))
        pages.append(json.loads(file.read_text()))
        print(i,len(pages[-1]["items"]),flush=True)
    jsonl(index,pages)
targets=exp248.rank(read_rows(index))
print("ranked",len(targets),flush=True)
trees(targets,base/"trees.jsonl.gz")
