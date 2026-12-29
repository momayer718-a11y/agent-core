"""Local equalities move by one link. The unsigned state has six request phases."""
from collections import defaultdict
from itertools import product
import csv
import sys


PHASE = 'QRSUVW'
MODES = tuple(product(PHASE,range(-3,4)))
INDEX = {m:i for i,m in enumerate(MODES)}
IDLE = ('Q',0,1)
# Each row gives (refusal, success). Signs refer to a carried local direction.
BASE = {
    'Q': (('R','+'),('Q','+-')),
    'R': (('S','-'),('R','+-')),
    'S': (('U','-'),('S','+-')),
    'U': (('Q','++'),('V','+---')),
    'V': (('Q','++'),('W','-+++')),
    'W': (('Q','++'),('U','+-')),
}
CONTROL = dict(BASE,U=(('Q','++'),('V','++++')),V=(('Q','++'),('W','----')))
PROGRAMS = {'base':BASE,'turn':CONTROL}


def hop(program,phase,pending,success):
    # No array of instructions is carried. One signed remainder is sufficient.
    if pending:
        v = 1 if pending>0 else -1
        return v,phase,pending-v
    next_phase,path = program[phase][int(success)]
    v = 1 if path[0]=='+' else -1
    tail = path[1:]
    left = tail.count('+')-tail.count('-')
    assert abs(left)==len(tail)
    return v,next_phase,left


def active(bits):
    return tuple(i for i in range(3) if bits[i-1]==bits[i])


def link(program,bits,memory,i,success):
    phase,pending,sign = memory[i]
    relative,dest,remaining = hop(program,phase,pending,success)
    direction = sign*relative
    edge = i if direction==1 else (i-1)%3
    j = (i+direction)%3
    bits[edge] ^= 1
    memory[i] = IDLE
    memory[j] = (dest,remaining,sign)
    return j,edge,direction


def selection():
    data = [['version','tags','eligible','from','cases','unique_after','intended_active','other_active']]
    for name,program in PROGRAMS.items():
        for pattern in product(range(2),repeat=3):
            choices = active(pattern)
            for i in choices:
                count = unique = match = other = 0
                for phase,rem in MODES:
                    for sign in (-1,1):
                        for reply in ((None,) if rem else (0,1)):
                            bits = list(pattern)
                            memory = [IDLE]*3
                            memory[i] = (phase,rem,sign)
                            j,edge,motion = link(program,bits,memory,i,reply)
                            now = active(bits)
                            count += 1
                            unique += len(now)==1
                            match += now==(j,)
                            other += now==((i-motion)%3,)
                data.append([name,''.join(map(str,pattern)),len(choices),i,
                             count,unique,match,other])
    return data


def cycles(nexts):
    # Exact functional graph. Depth is the number of transitions to a cycle.
    depth = [-1]*len(nexts)
    loops = []
    for root in range(len(nexts)):
        if depth[root]>=0:
            continue
        here = {}
        path = []
        x = root
        while depth[x]<0 and x not in here:
            here[x] = len(path)
            path.append(x)
            x = nexts[x]
        if x in here:
            loop = path[here[x]:]
            loops.append(loop)
            for j in loop:
                depth[j] = 0
            del path[here[x]:]
        for j in reversed(path):
            depth[j] = 1+depth[nexts[j]]
    return depth,loops


def reduced(program,d):
    # q is ordered from the active post in the sign's reference direction.
    m = d+1
    triples = list(product(range(m),repeat=3))[1:-1]
    stride = len(MODES)
    nexts,shift,answer,stop = [],[],[],[]
    for a,b,c in triples:
        for phase,rem in MODES:
            x,y,z = a,b,c
            success = None
            if not rem:
                success = bool(x and z<d)
                x -= success
                z += success
            direction,dest,left = hop(program,phase,rem,success)
            X,Y,Z = (y,z,x) if direction==1 else (z,x,y)
            nexts.append((((X*m+Y)*m+Z)-1)*stride+INDEX[(dest,left)])
            shift.append(direction)
            answer.append(-1 if rem else int(success))
            stop.append(not rem and not success and phase in 'UVW')
    depth,loops = cycles(nexts)
    # Group exact cycles in coordinates attached to the current post.
    row = defaultdict(lambda:[0,0,0,0,0,0,0,0,0,0,0])
    for u,t in enumerate(depth):
        r = row[sum(triples[u//stride])]
        r[0] += 1
        r[1] = max(r[1],t)
    for loop in loops:
        k = sum(triples[loop[0]//stride])
        r = row[k]
        r[2] += 1
        r[3] = max(r[3],len(loop))
        boundaries = sorted((i+2)%len(loop) for i,v in enumerate(loop) if stop[v])
        if not boundaries:
            r[4] += 1
            continue
        for a,b in zip(boundaries,boundaries[1:]+[boundaries[0]+len(loop)]):
            tour = (loop+loop)[a:b]
            assert MODES[tour[0]%stride]==('Q',0)
            r[5] += 1
            r[6] = max(r[6],sum(answer[v]>=0 for v in tour))
            r[7] = max(r[7],sum(answer[v]==1 for v in tour))
            r[8] = max(r[8],sum(answer[v]==0 for v in tour))
            delta = sum(shift[v] for v in tour)
            if r[5]==1:
                r[9] = r[10] = delta
            r[9] = min(r[9],delta)
            r[10] = max(r[10],delta)
    return row


def tables():
    report = [['version','d','relative_votes','states','max_transient_hops',
               'cycles','max_cycle_hops','stuck','rounds','max_commands','max_successes',
               'max_refusals','min_drift','max_drift']]
    for name,program in PROGRAMS.items():
        for d in range(1,16,2):
            for k,r in sorted(reduced(program,d).items()):
                report.append([name,d,k,*r])
    return selection(),report


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
