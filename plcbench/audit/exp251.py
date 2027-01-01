"""Report the original one-versus-three comparison once, before stress tests or adaptations."""
from ..core.data import ROOT
from .common import command
from . import exp246,exp247,exp249,exp250

BASE=ROOT/"evidence/251-blind"


if __name__=="__main__":
    exp247.verify()
    command(lambda out:exp246.analyze(out,exp249.BASE,exp250.BASE),__doc__)
