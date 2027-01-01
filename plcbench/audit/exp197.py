"""Independent replay of extended project bindings, post-hoc regression only."""
from ..core.data import ROOT
from . import exp174,exp196

BASE=ROOT/"evidence/197-linked-waveforms"


if __name__=="__main__":
    exp174.main(BASE,exp196.BASE)
