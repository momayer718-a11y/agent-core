"""Explicit entry points. Writing results is separate from read-only replay."""

from pathlib import Path
import sys

import accounting
import coalitions
from gap import Gap
from meter import Meter
import runbook

VERSIONS = {"one":Meter,"two":Gap}


def records(version,part):
    factory = VERSIONS[version]
    if part not in ("dev","new"):
        raise ValueError(part)
    name = version+"_"+part
    raw = runbook.records(factory,name,3 if part=="dev" else 4)
    raw.update(accounting.records(name,raw))
    raw.update(coalitions.records(factory,name,raw))
    return raw


if __name__=="__main__":
    _,v,region = sys.argv
    if region=="dev_masks":
        runbook.save(coalitions.records(VERSIONS[v],v+"_dev"))
    elif region=="new":
        runbook.save(records(v,region))
    else:
        raise ValueError("expected dev_masks or new")
