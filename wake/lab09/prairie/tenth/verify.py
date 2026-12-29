"""Run from a standalone copy. No writes, external resources or random sampling."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Checks need assertions. Run with -B, without optimization.')

import csv
import hashlib
import io
from pathlib import Path
import re
from xml.etree import ElementTree


BASE = Path(__file__).resolve().parent
MANIFEST = 'SHA256SUMS.txt'


def integrity():
    files = set()
    for line in (BASE/MANIFEST).read_text(encoding='utf-8').splitlines():
        digest,sep,name = line.partition('  ')
        assert sep and re.fullmatch(r'[0-9a-f]{64}',digest)
        assert re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9]+',name)
        assert name not in files and name!=MANIFEST
        file = BASE/name
        assert file.is_file() and not file.is_symlink(),name
        assert hashlib.sha256(file.read_bytes()).hexdigest()==digest,name
        files.add(name)
    assert len(files)==35 and 'verify.py' in files
    return files


def sources(names):
    links = 0
    for name in names:
        if name.endswith('.md'):
            body = (BASE/name).read_text(encoding='utf-8')
            for target in re.findall(r'\]\(([^)]+)\)',body):
                assert target in names or target==MANIFEST,(name,target)
                links += 1
    print('Relative links checked:',links)


def compare(tables,*names):
    for table,name in zip(tables,names,strict=True):
        stream = io.StringIO(newline='')
        csv.writer(stream,lineterminator='\n').writerows(table)
        assert stream.getvalue().encode('utf-8')==(BASE/name).read_bytes(),name
        print('Rebuilt',name,len(table)-1,flush=True)


def read(name):
    with (BASE/name).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))


def totals():
    one = read('one.csv')
    two = read('two.csv')
    for rows,amount,blind in [(one,22368,3448),(two,42848,6528)]:
        assert len(rows)==amount
        assert sum(r['known']=='inf' for r in rows)==blind
        assert all((r['unknown']=='inf')==(r['known']=='inf') for r in rows)
        assert all(r['known']=='inf' or int(r['unknown'])>=int(r['known']) for r in rows)
    assert all(r['commutes']=='1' for r in two)
    for i,n in enumerate(range(3,18,2)):
        subset = [r for r in one if int(r['n'])==n and r['known']!='inf']
        assert min(int(r['known']) for r in subset if r['kind']=='fixed')==[6,7,9,11,12,11,12,13][i]
        assert min(int(r['known']) for r in subset)==[6,7,9,10,11,11,12,13][i]
        assert min(int(r['unknown']) for r in subset)==[6,7,9,11,11,11,12,13][i]
    assert [int(r['common_length'])+1 for r in read('grid.csv')]==[73,126,266,147,275,531,295,551,1063]
    assert sum(r['beats_proved_zero_lower']=='True' for r in read('certificate.csv'))==2
    assert [int(r['required']) for r in read('placement.csv')]==[73,59,192,147,117,1986,
                                                              295,233,24450,591,465,229122]
    assert all(r['status']=='exact' for name in ('placement.csv','grid.csv') for r in read(name))
    totals = [sum(int(r[key]) for r in read('channels.csv')) for key in ('vote_pairs','lane0_pairs','lane1_pairs')]
    assert totals==[5729283956,1909335920,1909666145]
    assert sum(int(r['physical_maps']) for r in read('physical.csv'))==349504
    cyc = read('cycles.csv')
    by_size = {r['P']:int(r['layout_trials']) for r in cyc}
    assert len(by_size)==13 and sum(by_size.values())==3210
    assert sum(int(r['layout_trials']) for r in cyc)==72702
    for r in cyc:
        p = int(r['P'])
        if r['swap_first']=='0':
            assert 3*int(r['line_min'])>=2*p and 3*int(r['short_max'])<=p
        if r['swap_first']=='2':
            assert 2*int(r['line_max'])<p and 2*int(r['short_min'])>p
    print('Reported bounds, witnesses and totals agree.')


def main():
    names = integrity()
    print('Byte checks:',len(names),flush=True)
    sources(names)
    import first,two,grid,placement,channels,figures
    import audit_routes,audit_grid,audit_placement,audit_channels
    compare(first.tables(),'one.csv','one_counts.csv')
    compare(two.tables(),'two.csv','two_counts.csv')
    audit_routes.audit_one()
    audit_routes.audit_two()
    compare(grid.tables(),'certificate.csv','grid.csv')
    audit_grid.audit()
    compare(placement.tables(),'placement.csv')
    audit_placement.audit()
    compare(channels.tables(),'channels.csv','cycles.csv')
    audit_channels.check_channel()
    audit_channels.check_cycles()
    compare(audit_channels.tables(),'physical.csv')
    totals()
    arts = figures.outputs()
    assert set(arts)=={n for n in names if n.endswith('.svg')}
    for name,text in arts.items():
        assert text.encode('utf-8')==(BASE/name).read_bytes()
        assert ElementTree.fromstring(text).tag.endswith('}svg')
    print('Diagrams rebuilt and parsed:',len(arts))
    assert integrity()==names
    print('PASS')


if __name__=='__main__':
    main()
