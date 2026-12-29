"""Walk to the adjacent marks. No inventory or global majority is read by a post."""
from collections import defaultdict
from itertools import product
import csv
import sys

from motion import BASE,CONTROL,IDLE,active,link,cycles


def flip(bits,p,events):
    assert not bits[p-1] and bits[p]
    bits[p-1],bits[p] = 1,0
    events.append(p)


def request(bits,at,hand,d):
    # Distances count work for the audit. The segment stops at its next mark.
    n = len(bits)
    search = reads = 0
    events = []
    for direction in (hand,-hand):
        p = at
        while True:
            reads += 1
            if (bits[p] if direction==1 else not bits[p-1]):
                break
            p = (p+direction)%n
            search += 2
            if p%d==0:
                return False,tuple(events),search,reads
        while p!=at:
            flip(bits,p,events)
            p = (p-direction)%n
    flip(bits,at,events)
    return True,tuple(events),search,reads


def label(bits):
    return ''.join(map(str,bits))


def trip(z,d,program,first=0,hand=1):
    bits = bytearray(z)
    tags = [0]*3
    tags[(first+1)%3] = 1
    memory = [IDLE]*3
    memory[first] = ('Q',0,hand)
    here,net = first,0
    frame = []
    routes = []
    for _ in range(12*d+12):
        name,pending,sign = memory[here]
        assert not pending and sign==hand
        ok,events,walk,reads = request(bits,here*d,hand,d)
        if walk>4*d:
            raise TimeoutError('search')
        post = here
        use = [0]*3
        path = ''
        while True:
            here,edge,move = link(program,tags,memory,here,ok)
            assert active(tags)==(here,)
            net += move
            use[edge] += 1
            path += '+' if move==1 else '-'
            if not memory[here][1]:
                break
        routes.append(path)
        frame.append((post,name,ok,events,walk,reads,here,bytes(bits),
                      tuple(tags),tuple(memory),tuple(use)))
        if not ok and name in 'UVW':
            assert memory[here]==('Q',0,hand)
            x = here*d
            return bytes(bits[x:]+bits[:x]),net,frame,routes
    raise TimeoutError('commands')


def reflect(bits):
    return bytes(1-b for b in reversed(bits))


def check_transforms(z,d,raw):
    # Changing the laboratory origin and reversing the carried reference.
    end,s,events,routes = raw
    rot,v,x,paths = trip(z[-d:]+z[:-d],d,BASE,1)
    inv,u,y,mirror = trip(reflect(z),d,BASE,0,-1)
    assert rot==end and inv==reflect(end) and v==s==-u
    assert routes==paths and mirror==[t.translate(str.maketrans('+-','-+')) for t in routes]
    for a,b,c in zip(events,x,y,strict=True):
        assert a[1:3]==b[1:3]==c[1:3] and a[4:6]==b[4:6]==c[4:6]
        for i in (0,6):
            assert (a[i]+1)%3==b[i] and -a[i]%3==c[i]
        assert tuple((i+d)%(3*d) for i in a[3])==b[3]
        assert tuple(-i%(3*d) for i in a[3])==c[3]
        assert a[7][-d:]+a[7][:-d]==b[7] and reflect(a[7])==c[7]
        for i in (8,10):
            assert a[i][-1:]+a[i][:-1]==b[i] and a[i][::-1]==c[i]


def witness(d,z):
    a,net,events,paths = trip(z,d,BASE)
    b,other,copy,turn = trip(z,d,CONTROL)
    assert a==b and events==copy
    v = w = 0
    out = []
    for j,(record,p,q) in enumerate(zip(events,paths,turn,strict=True),1):
        i,mode,ok,steps,walk,reads,dest,bits,tags,memory,use = record
        v += p.count('+')-p.count('-')
        w += q.count('+')-q.count('-')
        out.append([sum(z),label(z),j,mode,i,int(ok),' '.join(map(str,steps)) or '-',
                    walk,reads,p,q,v,w,dest,label(bits),label(tags)])
    assert (v,w)==(net,other)
    return out


def tables():
    data = [['n','K','word','next_relative','commands','successes','all_fires','probe_walk',
             'edge_reads','link_hops','base_net','turn_net','rounds_to_cycle']]
    stats = [['n','K','starts','cycles','recurrent_words','longest_cycle','max_depth',
              'distinct_after_two','max_probe_walk','min_recurrent_fires',
              'max_recurrent_fires','max_link_hops','first_after_two','second_after_two']]
    traces = [['K','initial','index','phase','at','yes','physical_fires','probe_walk',
               'edge_reads','base_hops','turn_hops','base_position','turn_position',
               'land','edges','tags']]
    for d in (1,3,5):
        n = 3*d
        words = [bytes(q) for q in product(range(2),repeat=n)][1:-1]
        order = {z:i for i,z in enumerate(words)}
        successors = []
        result = []
        groups = defaultdict(list)
        for idx,z in enumerate(words):
            raw = trip(z,d,BASE)
            end,v,events,paths = raw
            other,u,copy,control = trip(z,d,CONTROL)
            assert other==end and events==copy and sum(end)==sum(z)
            check_transforms(z,d,raw)
            groups[sum(z)].append(idx)
            successors.append(order[end])
            result.append([n,sum(z),label(z),label(end),len(events),sum(x[2] for x in events),
                           sum(len(x[3]) for x in events),sum(x[4] for x in events),
                           sum(x[5] for x in events),sum(map(len,paths)),v,u])
        depth,loops = cycles(successors)
        for i,row in enumerate(result):
            data.append([*row,depth[i]])
        for k,indices in sorted(groups.items()):
            recurrent = [i for i in indices if depth[i]==0]
            lengths = [len(loop) for loop in loops if sum(words[loop[0]])==k]
            after = sorted({successors[successors[i]] for i in indices})
            reps = [label(words[i]) for i in after[:2]]
            stats.append([n,k,len(indices),len(lengths),len(recurrent),max(lengths),
                          max(depth[i] for i in indices),len(after),
                          max(result[i][7] for i in indices),min(result[i][6] for i in recurrent),
                          max(result[i][6] for i in recurrent),max(result[i][9] for i in indices),
                          *reps,*(['-']*(2-len(reps)))])
            if d==3 and k in (4,5):
                traces.extend(witness(d,words[recurrent[0]]))
    return data,stats,traces


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
