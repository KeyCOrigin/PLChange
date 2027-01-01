"""Frozen holdout only. localize clear-before-enable and pulse masking."""
from ..core.data import ROOT
from . import exp216,exp217,exp219

BASE=ROOT/"evidence/223-defects"


if __name__=="__main__":
    exp217.verify()
    exp216.main(BASE,exp219.BASE)
