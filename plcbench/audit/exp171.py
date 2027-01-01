"""Admit file-qualified roots, preserve output dependency paths and quarantine wide closures."""
import sys
from ..core.data import ROOT
from .common import command
from .exp167 import old
from .exp169 import inventory,summarize

BASE=ROOT/"evidence/171-extended"


if __name__=="__main__":
    source="--source" in sys.argv
    if source:
        sys.argv.remove("--source")
    command((lambda out:inventory(out,old(),extended=True)) if source
            else (lambda out:summarize(out,BASE,extended=True)),__doc__)
