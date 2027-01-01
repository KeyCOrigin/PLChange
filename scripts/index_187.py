"""Request only public code-index metadata, before fetching any source bodies."""
import json
from pathlib import Path
import subprocess
import sys
from time import sleep

out = Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
queries = [(f'"TON" "END_CASE" "PT" extension:{ext}',page)
           for page in range(4,11) for ext in ("TcPOU","st")]
queries += [(f'{term} extension:{ext}',page)
            for term in ('"TON" "PT" ".Q"', '"TON" "R_TRIG" "CLK"')
            for ext in ("st","TcPOU") for page in (9,10)]
queries += [(f'{term} extension:{ext}',page)
            for term in ('"TON" "PT" "NOT" "AND" "IN" "Q"', '"TON" "BLINK" "PT" "IN"')
            for ext in ("st","TcPOU") for page in (3,4)]
queries += [(f'{term} extension:{ext}',1)
            for term in ('"TON" "TP" "PT" "END_IF" "IN"', '"TON" "PT" "NOT" "TIMER1" "TIMER2"',
                         '"TON" "PT" "NOT" "tOnDelay" "tOffDelay"', '"TON" "PT" "NOT" "PULSE" "Q"')
            for ext in ("st","TcPOU")]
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
