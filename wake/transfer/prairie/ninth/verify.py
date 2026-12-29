"""Read-only, deterministic, single-process audit. python3.14 -B verify.py"""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Enable assertions before running.')
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import audit
import bound
import draw
import pulse
import traces
import trial

BASE = Path(__file__).resolve().parent


def data(file):
    return (BASE/file).read_bytes().decode('utf-8')


def match(file, text):
    assert text == data(file), file


def manifest():
    names = set()
    for line in data('SHA256.txt').splitlines():
        digest,name = line.split('  ')
        assert Path(name).name==name and name not in names
        assert sha256((BASE/name).read_bytes()).hexdigest()==digest, name
        names.add(name)
    expected = set('''PLAN.md PIVOT.md SERVICE.md BOUND_PLAN.md BOUND.md REPORT.md
                      graphs.csv starts.csv events.csv routes.csv service.csv trials.csv
                      rates.csv removed.csv windings.csv trace.csv example.svg
                      pulse.py trial.py shapes.py topology.py bound.py traces.py
                      audit.py draw.py verify.py'''.split())
    assert names==expected
    for name in names:
        if name.endswith('.md'):
            for link in re.findall(r'\]\(([^)]+)\)',data(name)):
                assert link in names or link=='SHA256.txt', (name,link)


def tables():
    for name,rows in zip(('graphs','starts','events','routes'),pulse.census(),strict=True):
        match(name+'.csv',pulse.csv_text(rows))
    for name,text in zip(('service','trials'),trial.tables(data('routes.csv')),strict=True):
        match(name+'.csv',text)
    print('State repeats, paths and interventions reproduced.',flush=True)
    rates = bound.census(*(data(k+'.csv') for k in ('starts','events','routes')))
    for name,text in zip(('rates','removed','windings'),rates,strict=True):
        match(name+'.csv',text)
    match('trace.csv',traces.records(data))
    match('example.svg',draw.render(data))
    ET.fromstring(data('example.svg'))
    print('All component frequencies, walk predictions, traces and diagram reproduced.',flush=True)


def summaries():
    graphs,starts,events,routes,service,trials = [audit.read(data(k+'.csv')) for k in
                ('graphs','starts','events','routes','service','trials')]
    assert list(map(len,(graphs,starts,events,routes,service,trials))) == [229,5394,36117,6195,6195,40788]
    sums = {k:sum(int(r[k]) for r in graphs) for k in pulse.GHEADER[4:]}
    assert tuple(sums.values())==(5394,3215376,0,5286,36117,36117,0,0,269006,40112,14484,
                                  6195,4165,0,0,6135,4113,0)
    assert sum(r['period']=='1' for r in starts)==108
    assert [max(int(r['period'])+int(r['transient']) for r in rows)
            for rows in (starts,events,trials)]==[11,22,25]
    assert max(int(r['erased_period'])+int(r['erased_start']) for r in events)==10
    assert max(int(r['windows']) for r in trials)==14
    assert min(int(r['period']) for r in trials)>0
    inds = list(range(len(routes)))
    q = [i for i in inds if service[i]['qualified']=='1']
    strong = [i for i in inds if service[i]['strong']=='1']
    fields = lambda group,cols:len({tuple(routes[i][c] for c in cols.split()) for i in group})
    for group,expected in ((inds,(6195,160,4671)),(q,(647,46,536)),(strong,(65,9,65))):
        assert (len(group),fields(group,'id'),fields(group,'id seed v'))==expected
    assert fields(q,'id old_phase v S T')==259 and fields(strong,'id old_phase v S T')==22
    amounts = lambda group,col:tuple(sum(service[i][col]==str(j) for i in group) for j in range(4))
    assert amounts(inds,'miss')==(783,81,0,5331)
    assert amounts(q,'miss')==(0,0,0,647)
    assert amounts(q,'off')==(647,0,0,0)
    assert amounts(q,'cut')==(613,0,34,0)
    assert amounts(q,'clear')==(78,268,71,230)
    assert Counter((r['quiet'],len(r['new'])>len(r['old'])) for r in routes)=={
        ('1',True):3718,('0',True):1694,('1',False):447,('0',False):336}
    assert all((len(r['new'])<len(r['old']))==(s['miss']=='0') for r,s in zip(routes,service))
    assert all(s['no_shared_cycle']==s['all_through'] for s in service)
    assert all(r['first']==r['all'] for r in trials if r['mode']=='miss')
    chosen = set(q)
    assert sum(int(r['case']) in chosen and r['mode']=='off' and r['first']=='3' for r in trials)==647
    marks = [i for i in q if service[i]['marks']!='-']
    assert len(marks)==82
    assert sum(service[i]['R']=='1' and service[i]['marks']==audit.SYMBOL[int(routes[i]['S'])]
               for i in marks)==78
    assert Counter((service[i]['R'],service[i]['clear']) for i in strong)=={('1','0'):61,('2','3'):4}
    assert next(i for i in strong if int(service[i]['R'])>1)==3303 and strong[0]==1833
    assert next(i for i in q if service[i]['cut']=='2')==1823
    assert next(i for i in inds if service[i]['miss']=='0')==8
    assert service[3303]['marks']=='6'
    assert [r['E'] for r in audit.read(data('trace.csv')) if r['case']=='3303' and
            r['mode'] in ('miss','keep6','keep0','clear') and 0<=int(r['t'])<=4]==[
            '8','9','A','3','27','068','19','7A','3','2','68','19','07A','234','58',
            '08','19','67A','35','24']


def frequencies():
    rates,removed,windings = [audit.read(data(k+'.csv')) for k in ('rates','removed','windings')]
    assert len(rates)==36117 and len(removed)==37970 and len(windings)==6195
    assert all(int(r['miss_p'])>0 and int(r['clear_p'])>0 for r in rates)
    assert min(int(r['p']) for r in removed)>0
    assert max(int(r['p'])+int(r['u']) for r in removed)==12
    count = Counter()
    for r in rates:
        a,b = F(r['miss_rate']), F(1,int(r['P']))
        count['dead' if not a else 'slower' if a<b else 'faster' if a>b else 'same'] += 1
        if a==b and r['miss_p']!=r['P']:
            count['irregular'] += 1
    assert count=={'dead':17086,'slower':4512,'faster':3929,'same':10590,'irregular':12}
    assert Counter((r['old_cycle'],r['rate']=='0') for r in removed)=={
        ('0',True):22740,('1',False):11085,('0',False):4145}
    assert Counter((r['old_winding'],r['new_winding']) for r in windings)=={
        ('0','-1'):5412,('1','0'):783}
    assert [int(r['t']) for r in audit.read(data('trace.csv'))
            if r['case']=='event1706' and '0' in r['E']]==[2,5,10,13]


if __name__=='__main__':
    manifest()
    tables()
    audit.confirm(data)
    summaries()
    frequencies()
    print('PASS: 229 graphs, 36117 omissions, 6195 reroutings, 40788 paired rows, 37970 components.')
