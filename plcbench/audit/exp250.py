"""Native transfer capture and independent Python verification under the locked plan."""
from ..core.data import ROOT
from . import exp245,exp247,exp249

BASE=ROOT/"evidence/250-runtime"


if __name__=="__main__":
    exp247.verify()
    exp245.main(exp249.BASE,BASE)
