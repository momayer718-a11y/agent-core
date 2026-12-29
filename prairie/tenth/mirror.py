"""One mirror turns after departure. Unvisited plates use the fixed trajectory exactly."""
from collections import Counter
from functools import lru_cache
import sys
from world import (arcs, canonical, contact, emit, fault, follow, hit, mutual, read, score, step)

SITES = 'batch life ring seed target phase prior codes'
EVENT = ('batch life ring seed target phase prior tile free_first first_dry first_wet first_stable '
         'first_back shift touches next_code next_dry next_wet next_stable next_back next_shift outcome')
CODES = {'faster':'F','slower':'S','held':'H','lost':'L','unknown':'?','equal':'E'}


@lru_cache(maxsize=256)
def pivot(mask):
    def transition(state, life, skip=-1, silent=-1, other=-1):
        s, k = step(state,life,skip,silent,other)
        flip = mask & (1 << (state[1]//4))
        if flip:
            s = (*s[:3], s[3]^flip)
        return s,k
    return transition


def sites(seq):
    return {s[1]//4 for s in seq}


def start(r):
    life = int(r['life'])
    target = int(r['target'])
    pre, s = contact(int(r['seed']),life,int(r['heavy']),int(r['light']),int(r['hit']),target)
    front, cycle = follow(s, life)
    ring = canonical(cycle)
    assert len(ring)==int(r['period']) and mutual(ring,life,target)=='R'
    assert list(map(int,r['phases'].split('.')))==[
        i for i,s in enumerate(ring) if step(s,life)[1]==target]
    return life,target,ring,sites(pre+front+ring)


def drifts(base, ring, front):
    if len(ring)!=len(base):
        return None
    i = next((i for i,r in enumerate(ring) if r[:3]==base[0][:3]),-1)
    if i<0 or any(s[:3]!=ring[(i+t)%len(ring)][:3] for t,s in enumerate(base)):
        return None
    assert len({v[3] for v in ring})==1
    return (-(1+len(front)+i))%len(ring),ring[i]


def inspect(tag, base, tile, life, target, ref, outcome, grid):
    if outcome!='R':
        return 'D' if outcome!='?' else '?'
    if ref[1]<0:
        return 'U' if ref[0]!='?' else '?'
    apply = pivot(1<<tile)
    result, front, ring = fault(base[0],life,target,apply)
    code,dry,wet,stable = result
    if code!='R':
        return 'X' if code!='?' else '?'
    if dry<0:
        return 'U'
    original = set(arcs(base+base[:1]))
    route = arcs([base[0]]+(front+ring+ring[:1])[:1+wet])
    if not any(e not in original for e in route):
        return 'V'
    aligned = drifts(base, ring, front)
    if aligned is None:
        return 'M'
    shift, alt = aligned
    if base[0]==alt:
        return 'O'
    assert alt[3]^base[0][3] == 1<<tile
    count = sum(v[1]//4==tile for v in front)
    assert count%2==1
    second, prefix, tail = fault(alt,life,target,apply)
    contrast = score(result, second)
    shift2 = drifts(base,tail,prefix)
    grid.append((*tag,tile,ref[0],dry,wet,stable,len(front)+1,shift,count,*second,
                 len(prefix)+1 if tail else -1,shift2[0] if shift2 else -1,contrast))
    letter = CODES[contrast]
    return letter if shift==0 else letter.lower()


def one(r):
    life,target,ring,visited = start(r)
    tags = [r[k] for k in 'batch life ring seed target'.split()]
    eligibility = {}
    for tile in range(36):
        if tile not in visited:
            eligibility[tile] = mutual(ring,life,target,pivot(1<<tile))
    trials,records = [],[]
    for j in map(int,r['phases'].split('.')):
        base = ring[j:]+ring[:j]
        old = int(bool(int(r['strict_bits']) & (1<<j)))
        tag = *tags,j,old
        ref, pre, tail = fault(base[0],life,target)
        reached = sites(pre+tail)
        assert ref[0]!='?'
        codes = []
        for tile in range(36):
            if tile in visited:
                letter = '-'
            elif eligibility[tile]!='R':
                letter = 'D' if eligibility[tile]!='?' else '?'
            elif ref[1]<0:
                letter = 'U'
            elif tile not in reached:
                letter = '.'
            else:
                letter = inspect(tag,base,tile,life,target,ref,eligibility[tile],records)
            codes.append(letter)
        trials.append((*tag,''.join(codes)))
    return trials,records


def run():
    events,details=[],[]
    for r in read('panel.csv'):
        rows,records=one(r)
        events.extend(rows)
        details.extend(records)
    assert len(events)==7494 and sum(k[-2] for k in events)==233
    return events,details


if __name__ == '__main__':
    sites_table, details = run()
    write = sys.argv[1:]==['--write']
    emit('cases.csv',SITES,sites_table,write)
    emit('control.csv',EVENT,details,write)
    for batch in '12':
        pool = [r for r in sites_table if r[0]==batch]
        print(batch,len(pool),Counter(''.join(x[-1] for x in pool)))
        print('prior',Counter(''.join(x[-1] for x in pool if x[-2])))
        print(Counter((r[13]==0,r[-1]) for r in details if r[0]==batch))
