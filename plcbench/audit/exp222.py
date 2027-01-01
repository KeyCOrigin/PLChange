"""Frozen holdout only. screen direct pin writers and paired parameters."""
from ..core.data import ROOT
from . import exp209,exp217,exp218

BASE=ROOT/"evidence/222-pin-audit"


if __name__=="__main__":
    exp217.verify()
    exp209.main(BASE,exp218.BASE)
