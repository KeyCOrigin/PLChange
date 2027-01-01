"""Frozen holdout only. compose complete static task entries."""
from ..core.data import ROOT
from . import exp208,exp217,exp218

BASE=ROOT/"evidence/221-calendar"


if __name__=="__main__":
    exp217.verify()
    exp208.main(BASE,exp218.BASE)
