"""Frozen holdout only. replay verified anonymous programs."""
from ..core.data import ROOT
from . import exp174,exp217,exp219

BASE=ROOT/"evidence/220-native"


if __name__=="__main__":
    exp217.verify()
    exp174.main(BASE,exp219.BASE)
