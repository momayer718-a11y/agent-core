"""Offline public reconstruction. No visitor creation, no network and no private station paths."""
import argparse
from pathlib import Path
import subprocess
import sys
import time


GROUPS={
    'origins':('oracle','rules','shadow','blind','twin','conserved','minimum','plate'),
    'first':('pages','verify','readout','dock','paired','repair'),
    'moments':('moments','doubles','beyond','pulse.movement','pulse.optimum','pulse.shuffle',
               'pulse.slack','pulse.mix','pulse.fade'),
    'traces':('meetings','six','echo','footprints','ranks','price','wide','omit','minimal_trace','sockets','visuals'),
    'second':('pulse.pages','pulse.verify','pulse.results','pulse.choices','pulse.bounds',
              'pulse.packets','pulse.catalog','pulse.catalog_check','pulse.unbundled',
              'pulse.coincide','counts','ledger')
}
DEFAULT=['pages','verify','readout','dock','paired','repair','pulse.pages','pulse.verify','pulse.results','counts','ledger']
CPP={'wide','omit','minimal_trace'}
ROOT=Path(__file__).resolve().parents[2]


def verify_one(name,args=()):
    started=time.perf_counter()
    p=subprocess.run([sys.executable,'-B','-m','renewal.kin.'+name,*args],
                     cwd=ROOT,text=True,stdout=subprocess.PIPE)
    if p.returncode:
        sys.stderr.write(p.stdout)
        raise SystemExit(f'failed at {name}')
    elapsed=time.perf_counter()-started
    print(f'OK  {name:22} {elapsed:7.2f} s',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    scope=parser.add_mutually_exclusive_group()
    scope.add_argument('--all',action='store_true',help='recompute all public analyses')
    scope.add_argument('--group',choices=list(GROUPS),action='append',help='one or more subsets')
    parser.add_argument('--scan',action='store_true',help='repeat graph scans using a C++17 compiler')
    parser.add_argument('--compiler',default='c++')
    parser.add_argument('--history',action='store_true',help='also inspect Git commit history in a full clone')
    options=parser.parse_args()
    names=DEFAULT.copy()
    if options.all or options.group:
        names=[m for key in options.group or GROUPS for m in GROUPS[key]]
    if options.scan:
        names+=sorted(CPP-set(names))
    for name in dict.fromkeys(names):
        params=['--scan','--compiler',options.compiler] if name in CPP and options.scan else []
        verify_one(name,params)
    if options.history:
        verify_one('history')
        verify_one('history',['--pulse'])
    print(f'{len(set(names))} checks finished. No sessions were launched.')


if __name__=='__main__':
    main()
