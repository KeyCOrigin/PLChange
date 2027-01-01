"""Independent build and waveform replay for expanded historical cases."""
from ..core.data import ROOT
from . import exp174,exp205

BASE=ROOT/"evidence/207-runtime"

if __name__=="__main__":
    exp174.main(BASE,exp205.BASE)
