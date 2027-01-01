"""Reuse the identical extraction, reachability, native and model protocols in a different cohort."""
import sys
from functools import partial

from ..core.data import ROOT
from ..probes import forecast
from ..verification.preview import preview
from . import exp146,exp147,exp149,exp150
from .common import command

SOURCE=ROOT/"evidence/151-coverage"
NATIVE=ROOT/"evidence/152-native"
MODEL=ROOT/"evidence/153-forecast"


def main():
    op=sys.argv.pop(1)
    if op=="download":
        exp146.download(exp150.selection())
    elif op in forecast.MODELS:
        from ..probes.propose_local import inference
        inference(MODEL/op,op,"mps",MODEL,forecast.FIELDS,forecast.SYSTEM)
    else:
        runs=dict(extract=partial(exp146.extract,fileset=exp150.selection()),coverage=partial(exp146.run,base=SOURCE),
                  native=partial(exp147.native,source=SOURCE),prepare=partial(exp147.prepare,source=SOURCE,base=NATIVE),
                  predict=partial(exp147.predict,base=NATIVE),
                  plan=partial(forecast.plan,folders=[(NATIVE,NATIVE/"result")]),
                  freeze=partial(forecast.freeze,base=MODEL),
                  evaluate=partial(exp149.score,folder=NATIVE,forecast=MODEL))
        command(runs[op],__doc__)


if __name__=="__main__":
    main()
