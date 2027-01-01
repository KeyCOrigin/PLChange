"""Get public GitHub index metadata only, never snippets, contents or issue text."""
import json
from pathlib import Path
from time import sleep
import subprocess
import sys

queries = [(q+" extension:"+ext,p) for p in (1,2)
           for q in ('"TON" "CLK" "PT" "R_TRIG"', '"TON" "TOF" "PT" "IN"')
           for ext in ("exp","iecst","txt","xml","scl")]
queries += [(q+" extension:"+ext,1) for q in
            ('"TON" "F_TRIG" "heartbeat"', '"TON" "watchdog" "CLK"', '"TOF" "F_TRIG" "CLK"',
             '"TON" "CLK" "tPulse"', '"TON" "R_TRIG" "TOF"', '"TON" "Blink" "PT" "NOT"',
             '"TON" "TON1" "TON2" "TON3"', '"R_TRIG" "F_TRIG" "TOF"', '"TON" "R_TRIG" "TIME" "NOT"',
             '"TON" "CLK" "NOT" "PT" "R_TRIG" "AND" "OR"') for ext in ("st","TcPOU")]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for i, (q, page) in enumerate(queries):
    path = out / f"{i:02}.json"
    if path.is_file():
        continue
    sleep(6.2)
    response = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", "q="+q,
                               "-f", f"page={page}", "-f", "per_page=100"], timeout=40, capture_output=True)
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
