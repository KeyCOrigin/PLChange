"""Create a local, readable directory of exact TwinCAT revision pairs from the verified blob cache."""
from pathlib import Path
import os
from plcbench.audit import exp242
from plcbench.audit.common import read_rows
from plcbench.audit.exp97 import check_native
from plcbench.core.data import sha,write


def main():
    check_native(exp242.BASE/"result")
    root=Path(os.environ["PLC239"])/"repair-pairs"
    root.mkdir(exist_ok=True,parents=True)
    lines=["# TwinCAT 历史修复前后版本","",
           "每行对应一次公开修复。修复后只对目标问题作阴性标签。文件保留上游原始字节，供本地阅读与离线核对。","",
           "| 编号 | 仓库 | 目标行为 | 原文件 |", "|---:|---|---|---|"]
    records=read_rows(exp242.BASE/"result/pairs.jsonl")
    for r in records:
        folder=root/f'{r["id"]:03d}'
        folder.mkdir(exist_ok=True)
        links=[]
        for label,k,raw in zip(("修复前","修复后"),exp242.VERSIONS,exp242.pair(r),strict=True):
            path=folder/(k+".TcPOU")
            if not path.exists():
                path.write_bytes(raw)
            if sha(path.read_bytes())!=r["versions"][k]["sha256"]:
                raise ValueError(f"Local file changed, preserving {path}")
            links.append(f"[{label}]({path.relative_to(root)})")
        write(folder/"metadata.json",r)
        lines.append(f'| [{r["id"]}]({r["url"]}) | {r["repo"]} | {r["target"]} | '+" · ".join(links)+" |")
    (root/"README.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(len(records),"verified pairs in",root)


if __name__=="__main__":
    main()
