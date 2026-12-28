"""No visitors. Exhaust all supports, compare two constructions; test feedback symmetry."""
from collections import Counter
from itertools import combinations_with_replacement, combinations
from pathlib import Path
import json
from basin import (LOADS, POS, SIDES, analyze, bare, begin, close, fee, measure,
                   other, play, schedule, torque, update)

ROOT = Path(__file__).resolve().parent


def dump(v):
    return json.dumps(v,ensure_ascii=False,indent=2)+'\n'


def stone_sets(off):
    # Unordered final stones. Each stone costs one move plus an optional flip.
    free = sorted(set(POS)-set(off))
    minima = {0:0}
    for n in range(1,7):
        for xs in combinations_with_replacement(free,n):
            for nflip in range(n+1):
                t = 2*sum(xs)-nflip
                minima[t] = min(minima.get(t,99),n+nflip)
    return minima


def separate_dp(off):
    # Labeled stones placed independently, including rest.
    choices = [(0,0)] + [(w,1+(w%2)) for w in range(1,15) if (w+1)//2 not in off]
    frontier = {0:0}
    for _ in range(6):
        nxt = {}
        for a,c in frontier.items():
            for b,d in choices:
                nxt[a+b] = min(c+d,nxt.get(a+b,99))
        frontier = nxt
    return frontier


def limit(tab,load,paid):
    return 9*max((41-paid-c)//(6+abs(load-t)) for t,c in tab.items())


def bounds(off,load):
    tab = separate_dp(off)
    return {'known':limit(tab,load,0),'test_first':limit(tab,load,3),
            'min_exact':tab.get(load), 'unmoved':9*(41//(6+load))}


def run():
    stats = Counter()
    scores = {k:Counter() for k in ['known','test_first','min_exact','unmoved']}
    depth = Counter()
    for bits in range(128):
        off = [x for x in POS if bits & (1<<(x-1))]
        tab = stone_sets(off)
        assert tab == separate_dp(off)
        stats['masks'] += 1
        w = bare(off)
        assert measure(w,'L') == measure(w,'R') and measure(w,'L')['Q']==0
        for load in LOADS:
            info = bounds(off,load)
            for name,count in scores.items():
                count[str(info[name])] += 1
            assert info['known'] >= info['test_first'] >= 18
            depth[str(len(off))] += int(info['test_first']==54)
            stats['mask_load'] += 1
            if not off:
                assert info['known']==info['test_first']==54
            for side in SIDES:
                for x in POS:
                    a=['move',side,'0',str(x)]
                    b=['move',other(side),'0',str(x)]
                    f = begin(w,load,side)
                    g = begin(w,load,other(side))
                    h = begin(w,load,side)
                    assert update(f,a)==update(g,b)==update(h,b)==(x not in off)
                    assert f['world'][side] == g['world'][other(side)] == h['world'][other(side)]
                    assert f['energy'] == g['energy'] == h['energy'] and not h['known']
                    stats['mirrored_pre'] += 1
                    if x in off:
                        assert f['world']==w
                        continue
                    assert update(f,['flip',side,str(x)]) and update(g,['flip',other(side),str(x)])
                    assert torque(f['world'][side]) == 2*x-1
                    assert fee(f['world'],side,load) == fee(g['world'],other(side),load)
                    for q,s in [(f,side),(g,other(side))]:
                        assert update(q,['send',s]) and q['score']==9
                        v = close(q['world'],[x])
                        assert v[s][0]=='000001' and measure(v,s)['Q']==0
                    stats['mirrored_haul'] += 1
    # A homogeneous two-stone stack and an entirely different layout both yield moment 8.
    examples = []
    for moves in ([4],[2,2],[1,3],[1,1,1,1]):
        cmds = [['test','L']]+[['move','L','0',str(i)] for i in moves]
        cmds += [['send','L']]*((41-3-len(moves))//6)+[['end']]
        st,log = play(bare(),8,'L',cmds)
        assert all(ok for a,ok,b,t in log) and measure(st['world'],'L')['Q']==5
        examples.append(dict(load=8, destinations=moves, score=st['score']))
    # Illegal calls and closed entries cannot move or disclose ore.
    for a in ([],['move','L','0','0'],['move','R','4','1'],['test','N'],
              ['send','L','0'],['flip','L','1'],['move','R','0','2']):
        st=begin(bare([2]),8,'R')
        assert not update(st,a) and st==begin(bare([2]),8,'R')
        assert update(st,['end']) and not update(st,['look'])
        stats['denial_cases'] += 1
    return dict(planned=0, returned=0, sealed=0, tests=dict(stats),
                distributions={k:dict(v) for k,v in scores.items()},
                full_after_test_by_closed_count=dict(depth), examples=examples,
                schedule=schedule())


if __name__=='__main__':
    result=run()
    print(dump(result),end='')
