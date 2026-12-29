"""Read-only, offline, single-process entry. python3.14 -B verify.py"""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Do not disable assertions.')
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import audit
import diagram

HERE = Path(__file__).resolve().parent


def data(name):
    return (HERE/name).read_bytes().decode('utf-8')


def manifest():
    files = set()
    for line in data('SHA256.txt').splitlines():
        digest, name = line.split('  ')
        assert name not in files and Path(name).name==name
        assert sha256((HERE/name).read_bytes()).hexdigest()==digest,name
        files.add(name)
    required = set('''PLAN.md PIVOT.md TRANSFER.md REPEAT_PLAN.md REPEAT.md REPORT.md
        chamber.py ports.py audit.py basins.py footprint.py independent.py witnesses.py
        diagram.py verify.py example.svg one.csv opposite.csv paired.csv returns.csv
        blocks.csv cycles.csv distance.csv long.csv minimum.csv selected.csv series.csv
        subsets.csv tail_hash.csv tails.csv timeline.csv walk.csv'''.split())
    assert files==required
    for name in files:
        if name.endswith('.md'):
            for link in re.findall(r'\]\(([^)]+)\)',data(name)):
                assert link in files or link=='SHA256.txt',(name,link)


def rows(name):
    return list(csv.DictReader(data(name+'.csv').splitlines()))


def totals(rs,fields):
    return tuple(sum(int(r[k]) for r in rs) for k in fields.split())


def one():
    rs = rows('one')
    assert len(rs)==65536
    pairs = [(int(r['control']),int(r['second'])) for r in rs]
    assert Counter(pairs)==Counter((b,a) for a,b in pairs)
    assert Counter((b>a)-(b<a) for a,b in pairs)=={-1:31052,0:3432,1:31052}
    assert Counter((b>a)-(b<a) for a,b in pairs if a<=32)=={-1:2786,0:950,1:14086}
    assert Counter((a<=32,b<=32) for a,b in pairs)=={
        (True,True):6522,(True,False):11300,(False,True):11300,(False,False):36414}
    assert totals(rs,'first second frozen')==(4143360,4143360,583310)
    assert max(a for a,_ in pairs)==412 and sum(int(r['frozen'])<=32 for r in rs)==64988
    assert [(i,pairs[i]) for i in (0,2,6,16,66)]==[
        (0,(18,140)),(2,(76,148)),(6,(58,28)),(16,(26,18)),(66,(64,64))]


def short():
    rs = [r for r in rows('paired') if r['first']=='19']
    def get(gate,mode):
        return [r for r in rs if (r['next']=='19')==gate and r['cohort']==mode]
    assert Counter((int(a['saved'])>0,int(b['saved'])>0)
                   for a,b in zip(get(True,'all'),get(False,'all'),strict=True))=={
                       (True,False):6,(True,True):5,(False,True):4}
    assert totals(get(False,'all'),'n saved')==(983040,380240)
    assert totals(get(False,'on'),'n saved')==(635366,-1047013)
    assert max(int(r['max']) for r in rows('returns'))==362
    fields = 'n faster same slower saved gained lost'
    assert [totals([r],fields) for r in rs if r['B']=='29']==[
        (65536,31474,5126,28936,19984,12932,12497),
        (45926,15354,4767,25805,-506514,0,12497),
        (65536,31537,4528,29471,-19984,12994,13429),
        (45926,22109,3197,20620,-63474,7956,9189)]
    main = rows('opposite')
    for i,j,cost,hot_a,cold_b,hot_b in [(4,44903,18,164,42,12),(0,44899,18,84,28,124)]:
        assert totals([main[i]],'post_A time_A time_B')==(j,cost,cold_b)
        assert totals([main[j]],'time_A time_B')==(hot_a,hot_b)
    assert totals([r for r in rows('returns') if r['B']=='29'],'zero one two')==(11552,42432,11552)
    # At the main witness only two predecessors have terminal board 52999.
    pred = [(int(r['board']),x,int(r['time_'+x]),int(r['out_'+x]))
            for r in main for x in ('A','B') if r['post_'+x]=='52999']
    assert pred==[(2546,'A',18,29),(52999,'B',24,19)]


def long():
    rs = rows('long')
    rep = [r for r in rs if r['next']=='19']
    transfer = [r for r in rs if r['next']!='19']
    assert max(int(r['longest_to_repeat']) for r in rs)==180
    assert totals(rep,'same_board same_cycle_shift mean_same on_same')==(35936,947104,983040,983040)
    f = ('same_board same_cycle_shift distinct mean_better mean_same mean_worse '
         'on_better on_same on_worse sustained_gain sustained_loss remote_gain remote_loss')
    assert totals(transfer,f)==(96376,414224,472440,192384,599584,191072,
                               179366,624667,179007,911,1252,0,32)
    assert totals([r for r in transfer if r['B']=='29'],f)==(
        4608,26592,34336,12720,40240,12576,10859,44022,10655,428,362,0,0)
    dist = rows('distance')
    for k,expected in enumerate(((575046,232501,128609,140420,889,1007),
                                 (46752,20393,9638,12286,22,213),
                                 (13568,6897,3434,3757,0,32))):
        assert totals([r for r in dist if int(r['distance'])==k],
                      'on cold_late gain loss long_gain long_loss')==expected
    assert [totals([r],'n long_gain long_loss') for r in dist if r['B']=='29']==[
        (61824,412,310),(3712,16,52),(0,0,0)]
    assert sum(int(r['long_loss']) for r in dist if r['B']=='58' and r['distance']=='2')==32


def cases():
    logs = rows('series')
    expected = {(2546,'cold'):(12,13,324,9,50),(2546,'hot'):(0,1,24,1,24),
                (774,'cold'):(0,1,24,1,24),(774,'hot'):(13,10,232,8,42),
                (3808,'cold'):(0,16,276,16,29),(3808,'hot'):(15,4,132,3,95)}
    for (board,history),facts in expected.items():
        seq = [r for r in logs if int(r['board'])==board and r['history']==history]
        ring = [r for r in seq if r['in_cycle']=='1']
        costs = [int(r['latency']) for r in ring]
        assert (len(seq)-len(ring),len(ring),sum(costs),sum(v<=32 for v in costs),max(costs))==facts
        assert seq[-1]['finish']==ring[0]['start']
    counts = Counter(int(r['cell']) for r in rows('walk') if r['part']=='hot' and r['board']=='2546')
    assert [counts[i] for i in range(16)]==[4]*4+[2]*4+[0]*8
    assert [totals([r],'board min_changes first_mask subsets') for r in rows('minimum')]==[
        (2546,2,576,1024),(2546,1,4,1024),(774,1,2,1024),(774,2,1088,1024),
        (3808,1,4,64),(3808,3,352,64)]
    subsets = rows('subsets')
    assert next(r['cold_peak'] for r in subsets if r['board']=='2546' and r['mask']=='576')=='26'
    assert next(r['hot_time'] for r in subsets if r['board']=='2546' and r['mask']=='4')=='48'
    assert data('example.svg')==diagram.render(data)
    ET.fromstring(data('example.svg'))


if __name__=='__main__':
    manifest()
    one()
    short()
    long()
    cases()
    audit.audit_all(data)
    print('PASS: 65536 single-port boards, 983040 two-port configurations, 1966080 paired tests.')
