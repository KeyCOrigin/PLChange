"""First exact labels for both prescribed views, only on the new cohort."""
from ..core.data import ROOT
from . import exp176,exp180
from .common import command

BASE=ROOT/"evidence/181-blind-replay"


if __name__=="__main__":
    command(lambda out:exp176.replay(out,exp180.BASE),__doc__)
