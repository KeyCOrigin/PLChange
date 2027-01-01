"""Get public GitHub index metadata only, never snippets, contents or issue text."""
import json
from pathlib import Path
from time import sleep
import subprocess
import sys

terms = ('"TON" "PT" ".Q"', '"TON" "R_TRIG" "CLK"', '"TON" "TOF" "IN"')
queries = [(q+" extension:"+ext, p) for p in (2, 3, 4) for q in terms for ext in ("st", "TcPOU")]
queries += [(q+" extension:"+ext, 1) for q in
            ('"TOF" "R_TRIG" "CLK"', '"TON" "F_TRIG" "CLK"', '"TON" "TOF" "PT" ".Q"')
            for ext in ("st", "TcPOU")]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for i, (q, page) in enumerate(queries):
    path = out / f"{i:02}.json"
    if path.is_file():
        continue
    sleep(6.2)
    response = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", "q="+q,
                               "-f", f"page={page}", "-f", "per_page=100"], capture_output=True)
    if response.returncode:
        print(i, "index unavailable", response.stderr.decode()[:115], flush=True)
        continue
    data = json.loads(response.stdout)
    hits = []
    for r in data["items"]:
        repo = r["repository"]
        if repo["private"]:
            continue
        hits.append(dict(repo=repo["full_name"], path=r["path"], blob=r["sha"],
                         fork=repo["fork"], link=r["html_url"]))
    path.write_text(json.dumps(dict(query=q, page=page, total=data["total_count"],
                                    incomplete=data["incomplete_results"], items=hits)))
    print(i, data["total_count"], len(hits), flush=True)
