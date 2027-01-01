"""Native controller and caller replay, retaining the original child fault hypotheses."""
from ..core.data import ROOT
from . import exp245,exp261

BASE=ROOT/"evidence/262-runtime"


if __name__=="__main__":
    exp245.main(exp261.BASE,BASE)
