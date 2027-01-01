"""Request only public code-index metadata, before fetching any source bodies."""
import json
from pathlib import Path
import subprocess
import sys
from time import sleep

out = Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
terms = ('"TON" "END_CASE" "PT" "STATE"', '"TON" "END_CASE" "PT" "STEP"',
         '"TON" "END_CASE" "R_TRIG"', '"TON" "END_CASE" "TOF"', '"TON" "END_CASE" "TIMER"',
         '"TON" "END_CASE" "END_IF" "Q"', '"TON" "END_CASE" "FUNCTION_BLOCK" "ELSE"',
         '"TON" "END_CASE" "PT" "RESET"', '"TON" "END_CASE" "PT" "START"')
queries = [(f'{term} extension:{ext}',page)
           for term in terms for ext in ("st","TcPOU") for page in (1,2)]
queries += [(f'"TON" "END_CASE" "PT" extension:{ext}', page)
            for ext in ("st","TcPOU","iecst","exp","scl") for page in (1,2,3)]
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
