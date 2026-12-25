"""Reconcile independent application receipts against the local single-line intervention."""
from pathlib import Path
import sys
from loam.surface import dump
from canopy import reconcile
from . import station, book


def audit(root,label='host-current',final=False,public=None):
    return reconcile.audit(root,label,final,public,engine=station,ledger=book)


if __name__=='__main__':
    print(dump(audit(Path(sys.argv[1]),final='--final' in sys.argv)))
