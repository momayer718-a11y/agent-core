"""Two different responses. All connected four-room devices, all initial poses."""
from collections import Counter, deque
from fractions import Fraction
from itertools import combinations, product, permutations
from chain import CHAIN, CHECKS, coords, step, encode, status, components, ancestors, csv_text

EDGES = tuple(combinations(range(4),2))
N = 8**3
ROOMS = tuple(coords(4))
FILES = ('graphs','colors','timing','wiring','physical','story','cuts','delivery')


def moves():
    return {(a,b,c):tuple(step(4,s,(a,b),shift=c) for s in ROOMS)
            for a,b in permutations(range(4),2) for c in range(2)}


def membership(colors):
    reached = {0}
    for _ in range(3):
        for link,(a,b) in zip(colors,EDGES):
            if link and (a in reached or b in reached):
                reached.update([a,b])
    return len(reached)==4


def variants():
    for colors in product(range(3),repeat=6):
        if membership(colors):
            yield 'mix',colors
            if 2 not in colors:
                yield 'stop',colors
                yield 'slide',colors


def colors_table(matrix):
    table = [('mode','edges','fixed','scc','closed','sure','mixed','never','wrong','first_wrong')]
    flags = [('mode','edges','outcomes')]
    for mode,colors in variants():
        frozen = set(range(4))
        columns = []
        for kind,(i,j) in zip(colors,EDGES):
            if kind==0:
                continue
            if kind==2:
                frozen.difference_update([i,j])
            for a,b in [(i,j),(j,i)]:
                if mode!='slide':
                    columns.append(matrix[a,b,0])
                if mode=='slide' or kind==2:
                    columns.append(matrix[a,b,1])
        adj = list(zip(*columns))
        tag,sizes,closed,out = status(adj)
        def expect(row):
            mark = {(row[i]//2+(0 if mode=='slide' else row[i]%2))%2 for i in frozen}
            return 'Y' if len(mark)<=1 else 'N'
        errors = [s for s,x in enumerate(out) if x!=expect(ROOMS[s])]
        key = ''.join(map(str,colors))
        table.append((mode,key,len(frozen),len(sizes),len(closed),
                      *(out.count(c) for c in 'YMN'),len(errors),min(errors,default=-1)))
        flags.append((mode,key,out))
    return csv_text(table),csv_text(flags)


def designs():
    for bits in product('01',repeat=3):
        yield ''.join(bits),Fraction(1,2)
    for p in (0,Fraction(1,64),Fraction(1,4),Fraction(3,4),Fraction(63,64),1):
        yield '111',Fraction(p)


def times(matrix):
    rows = [('mask','a','b','ticks','total','end_now','end_all','end_only','network')]
    for mask,prob in designs():
        a,b = prob.as_integer_ratio()
        incoming = [Counter() for _ in range(N)]
        for e,(x,y) in enumerate(CHAIN):
            slip = a if mask[e//2]=='1' else 0
            for c,w in enumerate((b-slip,slip)):
                if w:
                    for i,j in enumerate(matrix[x,y,c]):
                        incoming[j][i] += w
        inputs = [list(c.items()) for c in incoming]
        mass = [1]*N
        den = N
        for t in range(max(CHECKS)+1):
            if t in CHECKS:
                full = sum(mass[::8])
                once = full+sum(mass[1::8])
                assert sum(mass)==den
                rows.append((mask,a,b,t,den,once,full,full-mass[0],mass[0]))
            if t<max(CHECKS):
                mass = [sum(mass[i]*w for i,w in group) for group in inputs]
                den *= 6*b
    return csv_text(rows)


# For the wiring intervention never normalize reflections, even at t=0.
def contact(state,e,c,fault=0,removed=None):
    i,j = CHAIN[e]
    assert c==0 or e//2!=1
    diff = state[i][0]!=state[j][0] if e//2!=1 else (state[1][0]+fault)%4!=state[2][0]
    hit = diff and removed!=e//2
    return tuple((((x+c*v)%4,-v) if k==j and hit else ((x+v)%4,v))
                 for k,(x,v) in enumerate(state)),hit


def deliver(state,i,j,key):
    src,ds = state[i]
    dst,dd = state[j]
    for t in range(4):
        if (src+t*ds)%4==key:
            return t,(dst+t*dd)%4
    raise AssertionError('missing socket')


def choices():
    return [(e,c) for e in range(6) for c in range(1 if e//2==1 else 2)]


def absolute():
    header = [('offset','raw','arcs','scc','closed','stable','sure','mixed','never',
               'end_keys','correct_keys','all_keys','correct_all','stable_and_truth')]
    detail = [('offset','pose','label','closed','outcome','stable','right_now','right_reverse')]
    states = list(product(product(range(4),(1,-1)),repeat=4))
    idx = {v:k for k,v in enumerate(states)}
    for fault in (0,1):
        adj = [tuple(idx[contact(s,e,c,fault)[0]] for e,c in choices()) for s in states]
        tag,sizes,closed,rev = components(adj)
        poses = set()
        right = []
        for k,state in enumerate(states):
            # Full future agreement of every physical comparator under free motion.
            if all((state[i][0]+t*state[i][1]+(fault if i==1 else 0)
                    -state[i+1][0]-t*state[i+1][1])%4==0
                   for t in range(4) for i in range(3)):
                poses.add(k)
            right.append(tuple(sum(deliver(state,i,j,key)[1]==key for key in range(4))
                               for i,j in ((0,3),(3,0))))
        success = {tag[i] for i in poses}
        assert success<=closed and sum(sizes[g] for g in success)==len(poses)
        reach = ancestors(poses,rev)
        failure = ancestors(closed-success,rev)
        assert reach|failure==set(idx.values())
        stats = Counter()
        keys = end_right = all_right = external = 0
        for k,pose in enumerate(states):
            mark = 'N' if k not in reach else 'M' if k in failure else 'Y'
            stats[mark] += 1
            detail.append((fault,k,tag[k],int(tag[k] in closed),mark,int(k in poses),*right[k]))
            if k in poses:
                keys += 8
                end_right += sum(right[k])
                correct = sum(deliver(pose,i,j,key)[1]==key
                              for i,j in permutations(range(4),2) for key in range(4))
                all_right += correct
                external += (correct==48)
        header.append((fault,len(states),sum(map(len,adj)),len(sizes),len(closed),
                       len(poses),*(stats[c] for c in 'YMN'),keys,end_right,
                       48*len(poses),all_right,external))
    return csv_text(header),csv_text(detail)


def first(matrix):
    for root in range(1,N):
        seen = {(root,0)}
        queue = deque([(root,0,())])
        while queue:
            s,used,path = queue.popleft()
            if s==0 and used==7:
                return root,path
            for e,c in choices():
                a,b = CHAIN[e]
                t = matrix[a,b,c][s]
                hit = (ROOMS[s][a]//2 != ROOMS[s][b]//2)
                mask = used | (int(hit)<<(e//2))
                if (t,mask) not in seen:
                    seen.add((t,mask))
                    queue.append((t,mask,(*path,(e,c))))
    raise AssertionError('no complete witness')


def story(matrix):
    root,path = first(matrix)
    trace = [('t','state','pose0','pose1','pose2','pose3','edge','slip_if_hit','hit','next')]
    cuts = [('removed','state','end_correct','network_correct')]
    pulses = [('from_room','to_room','socket','wait','picked')]
    for omit in (None,0,1,2):
        pose = tuple((r//2,(-1)**r) for r in ROOMS[root])
        for t,(e,c) in enumerate(path):
            nxt,hit = contact(pose,e,c,removed=omit)
            if omit is None:
                trace.append((t,encode(4,pose),*(str(x)+('+' if v==1 else '-') for x,v in pose),
                              e,c,int(hit),encode(4,nxt)))
            pose = nxt
        if omit is None:
            trace.append((len(path),encode(4,pose),
                          *(str(x)+('+' if v==1 else '-') for x,v in pose),'-','-','-','-'))
            pulses.extend((i,j,key,*deliver(pose,i,j,key)) for i,j in permutations(range(4),2)
                          for key in range(4))
        cuts.append(('none' if omit is None else omit,encode(4,pose),
                     sum(deliver(pose,0,3,key)[1]==key for key in range(4)),
                     sum(deliver(pose,i,j,key)[1]==key for i,j in permutations(range(4),2)
                         for key in range(4))))
    return tuple(map(csv_text,(trace,cuts,pulses)))


def records():
    matrix = moves()
    return (*colors_table(matrix),times(matrix),*absolute(),*story(matrix))


if __name__=='__main__':
    from pathlib import Path
    for name,data in zip(FILES,records(),strict=True):
        print(name,data.count('\n')-1,len(data))
        Path(name+'.csv').write_text(data)
