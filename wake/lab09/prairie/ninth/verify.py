"""Read-only check. Run with python3.14 -B verify.py."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Please leave assertions enabled.')

from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import audit
import audit_probes
import audit_returns
import clock_check
import decisions
import figures
import probes
import returns
import rooms
import thresholds
import timing
import window

BASE = Path(__file__).resolve().parent


def integrity():
    lines = (BASE/'SHA256SUMS.txt').read_text().splitlines()
    digests = {}
    for line in lines:
        digest,name = line.split('  ')
        assert name not in digests and Path(name).name==name
        digests[name] = digest
    for name,digest in digests.items():
        p = BASE/name
        assert p.is_file() and not p.is_symlink() and sha256(p.read_bytes()).hexdigest()==digest,name
        if p.suffix=='.md':
            for link in re.findall(r'\]\(([^)]+)\)',p.read_text()):
                assert link in digests,(name,link)
    assert 'REPORT.md' in digests and 'verify.py' in digests
    return digests


def check(name,rows):
    from csv import reader
    with (BASE/(name+'.csv')).open() as f:
        count = 0
        for i,(row,ref) in enumerate(zip(rows,reader(f),strict=True)):
            assert list(map(str,row))==ref,(name,i,row,ref)
            count = i
    print(name,count,'rows',flush=True)


def majority():
    for name,table in zip(('census','winners','score'),rooms.census(),strict=True):
        check(name,table)
    check('thresholds',thresholds.small())
    check('constructed',thresholds.constructed())
    audit.audit_small()
    audit.audit_built()
    totals = Counter()
    for row in audit.read('thresholds.csv'):
        totals[int(row[0])] += int(row[4])
    assert totals=={2:8,3:28,4:104,5:492}
    rows = audit.read('winners.csv')
    assert len(rows)==4
    assert all(r[3]==r[5]=='0' and int(r[6])==(int(r[0]) if r[2]=='1' else 1) for r in rows)
    assert [(int(r[7]),int(r[8])) for r in rows if r[0]=='5']==[(8,24),(12,20)]


def observation():
    for name,table in zip(('timing','order'),timing.study(),strict=True):
        check(name,table)
    clock_check.audit_clock()
    for d in (0,1):
        g = timing.spatial(5,d)
        x = 24
        for answer,after,h in ((0,31,3),(1,3,3),(0,31,15-4*d)):
            assert rooms.run(g,x,2)==(answer,after,h)
            x = after
    check('trials',probes.trials())
    check('exact',decisions.exact())
    audit_probes.audit_probes()


def circulation():
    records,summary = returns.records()
    check('returns',records)
    check('loops',summary)
    assert len(records)-1==41664 and sum(r[2] for r in summary[1:])==10912
    assert sum(r[3]<r[7] for r in summary[1:])==26
    assert sum(r[3]==r[7] for r in summary[1:])==5
    assert {(i,j):k for n,i,j,a,b,k in records[1:] if n==13 and (i,j) in
            ((6,6),(5,5),(6,5),(5,6),(6,9))}=={(6,6):15,(5,5):15,(6,5):11,(5,6):14,(6,9):'inf'}
    audit_returns.audit_returns()
    audit_returns.audit_bounds()
    window.audit_horizon()


def main():
    files = integrity()
    print('Files including digest list:',len(files)+1,flush=True)
    majority()
    observation()
    circulation()
    for name,make in [('houses',figures.houses),('decision',figures.decision),('loops',figures.loops)]:
        svg = make()
        assert (BASE/(name+'.svg')).read_text()==svg
        assert ET.fromstring(svg).tag.endswith('}svg')
    assert integrity()==files
    print('PASS: five studies, independent checks, three diagrams, links and file digests')


if __name__=='__main__':
    main()
