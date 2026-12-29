"""Read-only offline reproduction. Invoke with python3.14 -B verify.py."""
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Enable assertions for this check.')

from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import audit
import audit_lamp
import audit_mirror
import audit_motion
import burden
import figures
import lamp
import law
import mirror
import motion
import rings


ROOT = Path(__file__).resolve().parent


def check(name,rows):
    actual = [list(map(str,row)) for row in rows]
    expected = audit.read(name)
    assert len(expected)==len(actual),name
    for j,(row,other) in enumerate(zip(actual,expected),1):
        assert row==other,(name,j,row,other)
    print(name,len(actual)-1,'rows',flush=True)
    return actual


def integrity():
    manifest = {}
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        digest,name = line.split('  ')
        assert name not in manifest and Path(name).name==name
        manifest[name] = digest
    for name,digest in manifest.items():
        f = ROOT/name
        assert not f.is_symlink() and sha256(f.read_bytes()).hexdigest()==digest,name
        if f.suffix=='.md':
            for dest in re.findall(r'\]\(([^)]+)\)',f.read_text()):
                assert dest in manifest,(name,dest)
    assert 'verify.py' in manifest and 'REPORT.md' in manifest
    return manifest


def main():
    manifest = integrity()
    print('Content and links:',len(manifest),'files plus checksum list',flush=True)
    first = check('first.csv',rings.rows(2))
    second = check('second.csv',rings.rows(3))
    assert Counter('active' if a else 'one' if f=='1' else 'many'
                   for n,r,f,p,a in first[1:])=={'active':8,'one':58,'many':62}
    assert all(row[3]=='0' for row in first[1:])
    assert Counter(min(2,len(row[-1].split())) for row in second[1:])=={0:1326,1:673,2:49}
    assert sum(row[3]!='0' for row in second[1:])==82
    assert sum(row[3]=='0' and not row[-1] for row in second[1:])==1268
    assert sum(row[3]!='0' and len(row[-1].split())==1 for row in second[1:])==24
    laws,pairs = law.tables(second)
    check('profiles.csv',laws)
    check('pairs.csv',pairs)
    for j,by_row,by_pair in [(4,{'weak':17,'fail':24,'pending':8},{'weak':48,'fail':60,'pending':52}),
                              (5,{'weak':21,'fail':28},{'weak':76,'fail':84})]:
        assert Counter(v for n,r,v in {(a[0],a[1],a[j]) for a in pairs[1:]})==by_row
        assert Counter(a[j] for a in pairs[1:])==by_pair
    assert min(a[:2] for a in pairs[1:] if a[4]=='weak')==[5,142]
    audit.audit()
    check('words.csv',motion.lengths())
    check('ticks.csv',motion.ticks())
    audit_motion.check_lengths()
    audit_motion.check_ticks()
    check('dimension.csv',mirror.dimensions())
    observations,triples = mirror.census()
    check('mirror.csv',observations)
    check('triples.csv',triples)
    assert all((row[5]>0)==(row[3]==3 and row[2]==1 and row[1]>2) for row in observations[1:])
    audit_mirror.audit_mirror()
    for name,rows in zip(('lamp.csv','span.csv','flashes.csv'),lamp.study(),strict=True):
        check(name,rows)
    check('burden.csv',burden.bounds(65))
    check('burden.csv',burden.bounds(100))
    audit_lamp.audit_lamp()
    audit_lamp.local_proof()
    for name,data in [('chase.svg',figures.chase()),('cycle.svg',figures.cycle())]:
        assert (ROOT/name).read_text()==data,name
        assert ET.fromstring(data).tag.endswith('}svg')
    assert manifest==integrity()
    print('PASS: five studies, independent checks, diagrams and local links')


if __name__=='__main__':
    main()
