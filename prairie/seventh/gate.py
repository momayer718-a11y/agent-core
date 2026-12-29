"""A travelling pulse deflects a passing cart, leaving the original board unchanged."""
from world import NEXT, cycle, route, emit
from random import Random
from collections import Counter

H = 24
KEYS = ('old eventual once later through through_final encounters distant '
        'distant_hit convert strict cost min_cost eventually_only gain loss gain_final '
        'loss_final later_only at_1 at_2 at_3 at_4 at_5 at_6 at_7').split()
HITS = ('seed state when far old start period gap first last8 live ever lost '
        'later_live later_ever through_live through_ever through_taps')


def prepare(board):
    plain = [m[(board>>(v//4))&1] for v,m in enumerate(NEXT)]
    other = [m[1-((board>>(v//4))&1)] for v,m in enumerate(NEXT)]
    index = {}
    for z in range(256):
        if z in index:
            continue
        seq = cycle(board,z)
        edges = route(seq)
        assert len(set(edges))==len(seq)
        old = set(edges)
        far = min(seq)>=8
        target = edges.index(1) if 1 in old else -1
        for i,s in enumerate(seq):
            first = (target-i)%len(seq)+1 if target>=0 else 0
            index[s] = (len(seq),first,old,far)
    return plain,other,index


def runs(seed):
    board = Random(seed).getrandbits(64)
    plain,other,index = prepare(board)
    def history(z,mode):
        last = taps = first_hit = 0
        for t in range(1,9):
            hit = z//4==t and t<=7
            if mode=='wave':
                turn = hit
            elif mode=='once':
                turn = hit and not taps
            else:
                turn = mode==t
            if turn:
                taps += 1
                if not first_hit:
                    first_hit = t
            nxt = (other if turn else plain)[z]
            if (z//4,nxt//4) in ((0,1),(1,0)):
                last = t
            z = nxt
        p,first,_,_ = index[z]
        ever = int(first!=0 and p<=H)
        live = int(ever and 8+first-last<=H)
        return z,p,p if first else 0,first,last,live,ever,taps,first_hit

    C = Counter()
    events = []
    finals = set()
    for initial in range(256):
        period,g,foot,far = index[initial]
        keep = int(g>0 and period<=H)
        z,p,gap,f,last,live,ever,taps,when = history(initial,'once')
        wave = history(initial,'wave')
        finals.add(wave[0])
        late = history(initial,when+1) if when else wave
        C['old'] += keep
        C['distant'] += far
        C['once'] += live
        C['eventual'] += ever
        C['later'] += late[5]
        C['through'] += wave[5]
        C['through_final'] += wave[6]
        C['eventually_only'] += ever-live
        C['gain'] += live and not keep
        C['loss'] += keep and not live
        C['gain_final'] += ever and not keep
        C['loss_final'] += keep and not ever
        C['later_only'] += far and late[5] and not live
        if not taps:
            assert live==ever==keep and not wave[-2]
            continue
        assert taps==1
        lost = len(foot-index[z][2])
        C['encounters'] += 1
        C['distant_hit'] += far
        C['convert'] += far and live
        if far and live and not late[5]:
            C['strict'] += 1
            C['cost'] += lost
            C['min_cost'] = min(C.get('min_cost',999),lost)
            C['at_'+str(when)] += 1
        events.append((seed,initial,when,int(far),keep,z,p,gap,f,last,live,ever,lost,
                       late[5],late[6],wave[5],wave[6],wave[7]))
    assert len(finals)==256 and C['through_final']==C['old']
    return C,events


def main():
    total = Counter()
    rows,events = [],[]
    signs = Counter()
    for seed in range(260000,261024):
        c,hits = runs(seed)
        total.update(c)
        rows.append((seed,*(c[k] for k in KEYS)))
        events.extend(hits)
        signs['strict_boards'] += c['strict']>0
        for k in ('eventual','once','through'):
            v = c[k]-c['old']
            signs[k+('+' if v>0 else '-' if v<0 else '=')]+=1
    print(total,signs)
    print('first strict',next((v for v in events if v[3] and v[10] and not v[13]),None))
    print('interruption',next((v for v in events if v[11]>v[10]),None))
    print('strict losses',Counter(v[12] for v in events if v[3] and v[10] and not v[13]))
    emit('gate.csv','seed '+' '.join(KEYS),rows)
    emit('visit.csv',HITS,events)


if __name__=='__main__':
    main()
