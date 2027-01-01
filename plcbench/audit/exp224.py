"""Frozen holdout only. price logger, fixed, feedback and observation."""
from ..core.data import ROOT
from . import exp215,exp217,exp219,exp220

BASE=ROOT/"evidence/224-strategies"


if __name__=="__main__":
    exp217.verify()
    exp215.main(BASE,exp219.BASE,exp220.BASE)
