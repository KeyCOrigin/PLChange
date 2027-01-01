"""Frozen dual runtime comparison for the new cohort only."""
from ..core.data import ROOT
from . import exp174,exp178

BASE=ROOT/"evidence/179-blind-waveforms"


if __name__=="__main__":
    exp174.main(BASE,exp178.BASE)
