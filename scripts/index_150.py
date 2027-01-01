"""Request only public code-index metadata, before fetching any source bodies."""
import json
from pathlib import Path
import subprocess
import sys
from time import sleep

out = Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
queries = [(f'"TON" "CLK" "PT" "NOT" "OR" extension:{ext}',n)
           for n in (6,7,8,9,10) for ext in ("st","TcPOU") if not (ext=="TcPOU" and n==10)]
queries += [(f'{terms} extension:{ext}',page)
            for terms in ('"TON" "TON1" "TON2" "PT"', '"TON" "BLINK" "PT" "IN"',
                          '"TON" "PT" "NOT" "AND" "IN" "Q"', '"TON" "TP" "TOF" "PT"',
                          '"TON" "R_TRIG" "PT" "Q" "IN"', '"TON" "TOF" "PT" "NOT" "Q"')
            for ext in ("st","TcPOU") for page in (1,2)]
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
