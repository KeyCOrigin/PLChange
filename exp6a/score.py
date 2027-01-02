import sys, subprocess
from pathlib import Path
if __name__=='__main__':
    script=Path(__file__).resolve().parents[1]/'full'/'score_all.py'
    subprocess.run([sys.executable,str(script)]+sys.argv[1:],check=True)
