"""Seal first-pass decisions and local scores without any price labels from the new cohort."""
from ..core.data import ROOT
from . import exp175,exp188,exp189

BASE=ROOT/"evidence/190-supplement-routes"


if __name__=="__main__":
    exp175.main(BASE,exp188.BASE,exp189.BASE)
