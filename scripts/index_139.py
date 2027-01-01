"""Request only public code-index metadata, before fetching any source bodies."""
import json
from pathlib import Path
import subprocess
import sys
from time import sleep

out = Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
terms = ['"PT" "TIME" "VAR_INPUT" "TON"', '"PT" "TOF" "TIME" "TON"',
         '"PT" "TIME" "TON" "CLK"', '"PT" "TIME" "VAR_INPUT" "TOF"']
queries = [(f"{term} extension:{ext}",p) for p in (1,2,3)
           for term in terms for ext in ("scl","TcPOU","st")]
for i,(q,page) in enumerate(queries):
    path = out/f"{i:02}.json"
    if path.exists():
        continue
    sleep(6.2)
    try:
        raw = subprocess.check_output(["gh","api","-X","GET","search/code","-f","q="+q,
                                       "-f",f"page={page}","-f","per_page=100"],
                                      timeout=35,stderr=subprocess.DEVNULL)
    except (subprocess.SubprocessError,OSError):
        print(i,"page unavailable",flush=True)
        continue
    r = json.loads(raw)
    rows = [dict(repo=t["repository"]["full_name"],path=t["path"],blob=t["sha"],
                 fork=t["repository"]["fork"],link=t["html_url"]) for t in r["items"]
            if not t["repository"]["private"]]
    path.write_text(json.dumps(dict(query=q,page=page,incomplete=r["incomplete_results"],
                                    total=r["total_count"],items=rows)))
    print(i,len(rows),flush=True)
