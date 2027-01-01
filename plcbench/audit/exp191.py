"""First exact labels for both prescribed views, only on the new cohort."""
from ..core.data import ROOT
from . import exp176,exp190
from .common import command

BASE=ROOT/"evidence/191-supplement-replay"


if __name__=="__main__":
    command(lambda out:exp176.replay(out,exp190.BASE),__doc__)
