"""Seal first-pass decisions and local scores without any price labels from the new cohort."""
from ..core.data import ROOT
from . import exp175,exp178,exp179

BASE=ROOT/"evidence/180-blind-routes"


if __name__=="__main__":
    exp175.main(BASE,exp178.BASE,exp179.BASE)
