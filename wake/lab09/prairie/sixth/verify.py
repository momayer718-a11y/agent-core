"""Offline exact replay, followed by separately implemented checks."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Run without optimization to enable all checks.')
import json
from pathlib import Path
from time import process_time
from xml.etree import ElementTree
import circle
import crosscheck
import diagram
import order
import shuffle
import splice


def replay(name, make):
    data = json.loads(Path(name+'.json').read_text(encoding='utf-8'))
    assert json.loads(json.dumps(make())) == data, name
    print('Replayed', name, flush=True)
    return data


def check_report(a,b,c,d):
    assert a['first']['cases'] == dict(input_edge_equal=37800, other_2_equal=18900,
                                       other_1_different=226800, other_0_different=141750)
    assert next(r['t'] for r in a['counts'] if r['different_hit_all'])==7
    assert (a['counts'][-1]['different_hit_all'], a['counts'][-1]['hit_all']) == (
        3251036949304015872, 31162827987381182400)
    assert all(r[8]==r[11]==0 and 0<r[12]<10*r[10] for r in b['records'] if r[3]=='hidden')
    assert b['counts']['hidden']['pairs']==160
    assert sum(g.get('down',0) for g in b['counts'].values())==9310
    assert c['hist']['80']==18 and max(map(int,c['hist']))==80
    assert sum(v for k,v in c['hist'].items() if int(k)>=72)==606
    assert sum(g.get('V',0) for g in c['counts'].values())==152832
    assert sum(c['counts'][k]['gap'] for k in ('plain','hidden'))==1842
    assert c['examples']['best']['first']==[40,16,16,0,24]
    assert c['examples']['best']['second']==[0,0,48,48,0]
    assert c['examples']['gap']['S']==64 and c['examples']['gap']['V']==0
    assert sum(r[2] for r in d['records'] if r[-1]<0)==40860
    assert sum(r[2] for r in d['records'] if r[6]>0)==155214
    assert all(r[5]==0 and (r[4]>0)==(r[3]!='same') for r in d['records'])
    assert max(r[4] for r in d['records'])==31776768
    assert min(r[-1] for r in d['records'])==-345088
    for name in ['PLAN','PIVOT','ORDER','SHUFFLE','DATA','REPORT']:
        assert Path(name+'.md').read_text(encoding='utf-8').strip()


if __name__=='__main__':
    start = process_time()
    a = replay('splice',splice.result)
    b = replay('circle',lambda:circle.run(10))
    c = replay('order',order.run)
    d = replay('shuffle',shuffle.run)
    crosscheck.check(a,b,c,d)
    check_report(a,b,c,d)
    pic = Path('paths.svg').read_text(encoding='utf-8')
    assert pic==diagram.figure() and len(ElementTree.fromstring(pic).findall('.//{*}path'))==24
    print('PASS 9450 and 155925 switches, direct coverage DP, 36 schedules,'
          ' conjugated placements, probes and diagram. CPU %.2fs' % (process_time()-start))
