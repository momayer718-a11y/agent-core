"""Read-only check of the two single-pulse experiments, with paired ports."""
import csv
from collections import Counter
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
MOVES = ((0,1),(1,0),(0,-1),(-1,0))
TARGET = (0,1)


class Rows:
    def __init__(self,name):
        self.name = name
        self.fp = (HERE/name).open(newline="")
        self.stream = csv.reader(self.fp)
        self.fields = next(self.stream)
        self.count = 0

    def check(self,*items):
        self.count += 1
        expected = list(map(str,items))
        actual = next(self.stream,None)
        assert actual==expected and len(actual)==len(self.fields),(self.name,self.count,actual,expected)

    def done(self):
        assert next(self.stream,None) is None
        self.fp.close()
        print(self.name,self.count,"checked",flush=True)


def shift(cell,vel,n=8):
    r,c = divmod(cell,n)
    dr,dc = MOVES[vel]
    return ((r+dr)%n)*n+(c+dc)%n


def lane(a,b):
    return (a,b) if a<b else (b,a)


def moves(n,mask):
    # Pair the sides from which the car enters and exits, not the direction of velocity.
    maps = [{},{}]
    for u in range(n*n):
        sides = [shift(u,v,n) for v in range(4)]
        for toggle,table in enumerate(maps):
            active = (mask//(2**u))%2!=toggle
            for p,q in (((2,1),(0,3)) if active else ((2,3),(0,1))):
                table[sides[p],u] = (u,sides[q])
                table[sides[q],u] = (u,sides[p])
    return maps


def entry(z,n=8):
    u,d = divmod(z,4)
    return shift(u,(d+2)%4,n),u


def number(edge,n=8):
    a,b = edge
    return 4*b+next(i for i in range(4) if shift(a,i,n)==b)


def tour(start,maps,post=None):
    z,path = start,[]
    while True:
        z = maps[int(z[1]==post)][z]
        path.append(lane(*z))
        if z==start:
            assert len(path)==len(set(path))
            return path
        assert len(path)<256


def measure(path):
    first = path.index(TARGET)+1 if TARGET in path else 0
    return len(path),first,len(path) if first else 0


def first_experiment():
    rows = Rows("world.csv")
    for seed in range(240000,256384):
        rng = Random(seed)
        mask,z = rng.getrandbits(64),rng.randrange(256)
        # Build only the touched port pairings, on demand.
        def path(post):
            a,b = entry(z)
            out = []
            while True:
                sides = [shift(b,i) for i in range(4)]
                orientation = (mask//2**b)%2!=int(b==post)
                partner = (3,2,1,0) if orientation else (1,0,3,2)
                a,b = b,sides[partner[sides.index(a)]]
                out.append(lane(a,b))
                if (a,b)==entry(z):
                    assert len(out)==len(set(out))
                    return out
        trails = [path(q) for q in (None,1,0,36)]
        old,new = map(set,trails[:2])
        verts = set(v for pair in old for v in pair)
        if TARGET not in old and TARGET in new:
            assert old<new
        rows.check(seed,format(mask,"016x"),z,int(0 in verts),int(1 in verts),
                   *(item for tr in trails for item in measure(tr)),len(old-new),len(new-old))
    rows.done()


def second_experiment():
    maps_data,impacts = Rows("gate.csv"),Rows("visit.csv")
    for seed in range(260000,261024):
        tables = moves(8,Random(seed).getrandbits(64))
        cache = {e:tour(e,tables) for e in tables[0]}
        def run(start,schedule):
            cur = start
            contacts,stamps = [],[]
            for tick in range(1,9):
                yes = tick==schedule if schedule else (cur[1]==tick and tick<=7)
                if yes:
                    contacts.append(tick)
                cur = tables[int(yes)][cur]
                if lane(*cur)==TARGET:
                    stamps.append(tick)
            path = cache[cur]
            l,f,g = measure(path)
            cap = 24
            terminal = int(0<g<=cap)
            end = stamps[-1] if stamps else 0
            continuous = int(terminal and 8+f<=cap+end)
            return cur,continuous,terminal,end,contacts
        tally = Counter()
        outcomes = set()
        for idx in range(256):
            e = entry(idx)
            original = cache[e]
            before = int(TARGET in original and len(original)<=24)
            distant = not any(min(edge)<2 for edge in original)
            w,wl,we,_,hits = run(e,0)
            outcomes.add(w)
            tally['old'] += before
            tally['distant'] += distant
            tally['through'] += wl
            tally['through_final'] += we
            if not hits:
                assert wl==we==before
                for key in ('once','later','eventual'):
                    tally[key] += before
                continue
            h = hits[0]
            cur,live,terminal,last,_ = run(e,h)
            _,late,later_final,_,_ = run(e,h+1)
            lost = len(set(original)-set(cache[cur]))
            period,first,gap = measure(cache[cur])
            impacts.check(seed,idx,h,int(distant),before,number(cur),period,gap,first,last,live,
                          terminal,lost,late,later_final,wl,we,len(hits))
            tally['encounters']+=1
            tally['distant_hit']+=distant
            tally['once']+=live
            tally['eventual']+=terminal
            tally['later']+=late
            tally['gain']+=live>before
            tally['loss']+=live<before
            tally['gain_final']+=terminal>before
            tally['loss_final']+=terminal<before
            tally['eventually_only']+=terminal>live
            tally['later_only']+=distant and late>live
            if live and distant:
                tally['convert']+=1
                if not late:
                    tally['strict']+=1
                    tally['cost']+=lost
                    tally['min_cost']=min(tally.get('min_cost',999),lost)
                    tally['at_'+str(h)]+=1
        assert len(outcomes)==256 and tally['through_final']==tally['old']
        maps_data.check(seed,*(tally[k] for k in maps_data.fields[1:]))
    maps_data.done()
    impacts.done()


if __name__=="__main__":
    first_experiment()
    second_experiment()
