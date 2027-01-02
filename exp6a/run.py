import sys, subprocess
from pathlib import Path
if __name__=='__main__':
    script=Path(__file__).resolve().parents[1]/'full'/'evaluate.py'
    subprocess.run([sys.executable,str(script)]+sys.argv[1:]+['--tracks','T2'],check=True)
