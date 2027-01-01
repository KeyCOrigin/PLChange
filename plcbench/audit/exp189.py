"""Frozen dual runtime comparison for the new cohort only."""
from ..core.data import ROOT
from . import exp174,exp188

BASE=ROOT/"evidence/189-supplement-waveforms"


if __name__=="__main__":
    exp174.main(BASE,exp188.BASE)
