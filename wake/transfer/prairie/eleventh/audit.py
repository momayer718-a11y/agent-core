"""Independent check. No imports from the generators and no file writes."""
from collections import Counter, deque
from itertools import combinations, permutations, product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
LINK = ((0,1),(1,0),(1,2),(2,1),(2,3),(3,2))
TIME = (0,16,64,256,1024)
PAIRS = tuple(permutations(range(4),2))
sys.setrecursionlimit(max(10000,sys.getrecursionlimit()))


class Table:
    """A mismatch or an extra/missing record is an error, including ordering."""
    def __init__(self, name):
        self.name = name
        self.lines = (ROOT / (name+'.csv')).read_text(encoding='utf-8').splitlines()
        self.n = 1

    def expect(self,*fields):
        line = ','.join(map(str,fields))
        if self.n>=len(self.lines) or self.lines[self.n]!=line:
            raise ValueError((self.name,self.n,'record mismatch'))
        self.n += 1

    def end(self):
        assert self.n==len(self.lines), (self.name,self.n,'extra records')
        return self.n-1


def components(rows,target):
    """Tarjan, sink first. Fold two possible absorbing outcomes up the quotient."""
    n = len(rows)
    number,low,label = ([-1]*n for _ in range(3))
    closed,poss = set(),{}
    stack = []
    cursor = 0

    def visit(i):
        nonlocal cursor
        number[i] = low[i] = cursor
        cursor += 1
        stack.append(i)
        for j in rows[i]:
            if number[j]<0:
                visit(j)
                low[i] = min(low[i],low[j])
            elif label[j]<0:
                low[i] = min(low[i],number[j])
        if low[i]!=number[i]:
            return
        group = [stack.pop()]
        while group[-1]!=i:
            group.append(stack.pop())
        root = min(group)
        for j in group:
            label[j] = root
        kinds = 0
        for j in group:
            for k in rows[j]:
                if label[k]!=root:
                    kinds |= poss[label[k]]
        if kinds==0:
            closed.add(root)
            assert all((j in target)==(root in target) for j in group)
            kinds = 1 if root in target else 2
        else:
            assert not any(j in target for j in group)
        poss[root] = kinds

    for i in range(n):
        if number[i]<0:
            visit(i)
    flags = ''.join('?YNM'[poss[tag]] for tag in label)
    return label,closed,len(poss),flags


# Physical poses are one tuple of socket numbers and one integer direction mask.
def physical(q,s,base=0,negative=0):
    x = [base]*4
    mask = 15*negative
    for i in (3,2,1):
        s,unit = divmod(s,2*q)
        dist,flipped = divmod(unit,2)
        x[i] = (base+(-dist if negative else dist))%q
        mask ^= flipped<<i
    return tuple(x),mask


def fold(q,pose):
    x,mask = pose
    value = 0
    for i in (1,2,3):
        gap = x[0]-x[i] if mask&1 else x[i]-x[0]
        value = value*2*q+2*(gap%q)+(((mask>>i)^mask)&1)
    return value


def tick(q,pose,edge,action,offset=0):
    x,m = pose
    y = [(v-1 if m>>i&1 else v+1)%q for i,v in enumerate(x)]
    i,j = edge
    unequal = x[i]!=x[j]
    if {i,j}=={1,2}:
        unequal = (x[1]+offset)%q!=x[2]
        if action=='cut':
            unequal = False
    if action=='free' or (not unequal and action!='tape'):
        return tuple(y),m
    if action!='slide':
        y[j] = x[j]
    if action!='hold':
        m ^= 1<<j
    if action=='both':
        y[i] = x[i]
        m ^= 1<<i
    return tuple(y),m


def column(q,edge,action):
    images = []
    for s in range((2*q)**3):
        index = {fold(q,tick(q,physical(q,s,x,h),edge,action))
                 for x in range(q) for h in (0,1)}
        assert len(index)==1, (q,edge,action,s)
        images.append(index.pop())
    return images


def weight_checks(table,prefix,q,normal,alternate=None,a=0,b=1):
    """Start at the acceptance tests and pull them backwards through every draw.

    The three lanes do not carry into one another. Each count, even summed
    over all starts, is bounded by n*(6*b)**1024.
    """
    n = len(normal)
    width = (n*(6*b)**max(TIME)).bit_length()
    unit = 1<<width
    test = []
    for s in range(n):
        x,m = physical(q,s)
        now = x[0]==x[3]
        full = now and not m&8
        all_rooms = len(set(x))==1 and m==0
        test.append((all_rooms*unit+full)*unit+now)
    for t in range(1+max(TIME)):
        if t in TIME:
            total = n*(6*b)**t
            high,now = divmod(sum(test),unit)
            net,full = divmod(high,unit)
            assert 0<=net<=full<=now<=total
            table.expect(*prefix,t,total,now,full,full-net,net)
            if prefix[-1]=='cut':
                assert full*2*q==total
        if t==max(TIME):
            break
        if a==0 or a==b:
            paths = normal if a==0 else alternate
            assert b==1
            test = [test[i]+test[j]+test[k]+test[l]+test[u]+test[v]
                    for i,j,k,l,u,v in paths]
        else:
            hold = [test[i]+test[j]+test[k]+test[l]+test[u]+test[v]
                    for i,j,k,l,u,v in normal]
            slip = [test[i]+test[j]+test[k]+test[l]+test[u]+test[v]
                    for i,j,k,l,u,v in alternate]
            test = [(b-a)*x+a*y for x,y in zip(hold,slip)]


def chains():
    states,classes,counts = map(Table,('states','classes','counts'))
    main = {}
    for q in range(3,7):
        for action in ('brake','free','hold','both','cut'):
            rows = list(zip(*(column(q,e,action) for e in LINK)))
            tags,closed,n,flags = components(rows,{0})
            for s,edges in enumerate(rows):
                states.expect(q,action,s,tags[s],int(tags[s] in closed),flags[s],*edges)
            classes.expect(q,action,(2*q)**4,len(rows),n,len(closed),
                           *(flags.count(k) for k in 'YMN'),flags.find('N'))
            if action=='brake':
                main[q] = rows
                for i,outcome in enumerate(flags):
                    x,d = physical(q,i)
                    ok = q%2 or all((x[k]-(d>>k&1))%2==0 for k in range(4))
                    assert outcome==('Y' if ok else 'N')
            weight_checks(counts,(q,action),q,rows)
        print('  q =',q,'all physical transitions, classes and exact chain counts agree',flush=True)
    assert [t.end() for t in (states,classes,counts)]==[17280,20,100]
    return main


def basin(f):
    """Peel off trees by indegree, count cycles, then restore trees."""
    incoming = [0]*len(f)
    for v in f:
        incoming[v] += 1
    peel = [i for i,c in enumerate(incoming) if c==0]
    for i in peel:
        v = f[i]
        incoming[v] -= 1
        if incoming[v]==0:
            peel.append(v)
    period,depth = [0]*len(f),[0]*len(f)
    good = [False]*len(f)
    loops = 0
    assert f[0]==0
    for i,count in enumerate(incoming):
        if count==0 or period[i]:
            continue
        orbit = [i]
        while f[orbit[-1]]!=i:
            orbit.append(f[orbit[-1]])
        if i!=0:
            loops += 1
        for k in orbit:
            good[k] = i==0
            period[k] = len(orbit)
    for i in reversed(peel):
        j = f[i]
        depth[i],period[i],good[i] = depth[j]+1,period[j],good[j]
    assert max(d+p for d,p in zip(depth,period))<=len(f)
    return good,depth,period,loops


def pairs():
    summary,details = Table('actions'),Table('pair')
    universal = 0
    for q in range(3,33):
        for c in range(q):
            for eps in (1,-1):
                dest = []
                for i in range(2*q):
                    # The sender faces backwards, starting at the last socket.
                    src = q-1
                    dst = src-i//2
                    v = 1 if i%2 else -1
                    if src==dst:
                        dst = (dst+v)%q
                    else:
                        dst = (dst+v*c)%q
                        v *= eps
                    src = (src-1)%q
                    dest.append(2*((src-dst)%q)+int(v>0))
                good,d,p,loops = basin(dest)
                first = [t if ok else -1 for t,ok in zip(d,good)]
                bad = good.index(False) if not all(good) else -1
                summary.expect(q,c,eps,2*q,sum(good),bad,max(first),max(p))
                assert all(good)==bool(q%2 and eps==-1 and c!=q-1)
                universal += all(good)
                for i in range(2*q):
                    details.expect(q,c,eps,i,first[i],p[i])
    assert (summary.end(),details.end(),universal)==(1050,45740,240)


def orders(main):
    table,failed = Table('schedules'),Table('failed')
    for q in (3,5):
        tr = main[q]
        n = len(tr)
        need = True
        full = total = 0
        for perm in permutations(range(6)):
            name = ''.join(map(str,perm))
            # Compose each action on the right in reverse order.
            f = list(range(n))
            for j in reversed(perm):
                f = [f[row[j]] for row in tr]
            ok,d,p,loops = basin(f)
            good = sum(ok)
            total += good
            full += n==good
            bad = ok.index(False) if good<n else -1
            table.expect(q,name,n,good,loops,bad,max(d),max(p))
            if need and bad>=0:
                need = False
                pose = physical(q,bad)
                seen = {}
                for r in range(d[bad]+p[bad]):
                    s = fold(q,pose)
                    assert s not in seen
                    seen[s] = r
                    for k,e in enumerate(perm):
                        pose = tick(q,pose,LINK[e],'brake')
                        next_s = fold(q,pose)
                        failed.expect(q,name,r,k,s,e,next_s,int(r>=d[bad]))
                        s = next_s
                assert seen[fold(q,pose)]==d[bad]
        assert (full,total)=={3:(0,39288),5:(12,105354)}[q]
    assert (table.end(),failed.end())==(1440,48)


def free_cycle(q,pose):
    x,m = pose
    return [[(x[i]+t*(-1 if m>>i&1 else 1))%q for i in range(4)] for t in range(q)]


def tape_and_labels():
    tape,labels = Table('replay'),Table('labels')
    for q,order in ((3,'04'),(5,'004')):
        n = (2*q)**3
        a = b = c = d = 0
        record = '0'*(len(order)-1)+'1'
        for s in range(n):
            live = played = physical(q,s,q-1,1)
            for k,e in enumerate(order):
                arc = LINK[int(e)]
                live = tick(q,live,arc,'brake')
                played = tick(q,played,arc,'tape' if record[k]=='1' else 'free')
            for idx,pose in enumerate((live,played)):
                cycle = free_cycle(q,pose)
                network = all(len(set(v))==1 for v in cycle)
                ends = all(v[0]==v[3] for v in cycle)
                if idx==0:
                    a += network
                    c += ends
                else:
                    b += network
                    d += ends
        tape.expect(q,order,record,n,a,b,c,d)
        assert b==1 and d==n//(2*q)
        # Use actual lookup tables for the local socket labels and wait for a hit.
        maps = [tuple((offset+step*i)%q for i in range(q))
                for offset in range(q) for step in (-1,1)]
        tested = right = 0
        for layout in product(maps,repeat=4):
            pos = [row.index(0) for row in layout]
            velocity = [row.index(1 if k<3 else q-1)-pos[k] for k,row in enumerate(layout)]
            for e,mark in zip(order,record):
                i,j = LINK[int(e)]
                contact = layout[i][pos[i]]!=layout[j][pos[j]]
                assert contact==bool(int(mark))
                if contact:
                    velocity[j] *= -1
                pos = [x if k==j and contact else (x+velocity[k])%q for k,x in enumerate(pos)]
            cycle = [[(pos[i]+velocity[i]*t)%q for i in range(4)] for t in range(q)]
            for i,j in PAIRS:
                assert {x[i] for x in cycle}==set(range(q))
                for x in cycle:
                    tested += 1
                    right += layout[i][x[i]]==layout[j][x[j]]
        labels.expect(q,len(maps)**4,(2*q)**4*len(order),tested//q,tested,right)
        assert right==tested
    assert tape.end()==labels.end()==2


def graphs():
    edges = tuple(combinations(range(4),2))
    data,strings = Table('graphs'),Table('colors')
    matrices = {(i,j,m):column(4,(i,j),m) for i,j in PAIRS for m in ('brake','slide')}
    marks = []
    for s in range(512):
        x,h = physical(4,s)
        marks.append((sum(((v+(h>>i&1))%2)<<i for i,v in enumerate(x)),
                      sum((v%2)<<i for i,v in enumerate(x))))
    totals = Counter()
    for code in range(729):
        nums = [(code//3**k)%3 for k in reversed(range(6))]
        name = ''.join(map(str,nums))
        links = [(i,j,kind) for (i,j),kind in zip(edges,nums) if kind]
        # Each proper cut containing room 0 must meet an edge.
        if any(not any((cut>>i^cut>>j)&1 for i,j,_ in links) for cut in range(1,15,2)):
            continue
        for mode in (('mix',) if 2 in nums else ('mix','stop','slide')):
            pipes = []
            fixed = 15
            for i,j,k in links:
                if k==2:
                    fixed &= ~((1<<i)|(1<<j))
                actions = ('brake','slide') if k==2 else ('slide',) if mode=='slide' else ('brake',)
                for action in actions:
                    pipes.extend([matrices[i,j,action],matrices[j,i,action]])
            tags,closed,n,flags = components(list(zip(*pipes)),{0})
            truth = ''.join('Y' if marks[s][mode=='slide']&fixed in (0,fixed) else 'N'
                            for s in range(512))
            assert truth==flags
            counts = tuple(flags.count(f) for f in 'YMN')
            k = fixed.bit_count()
            assert counts[0]==512>>max(0,k-1)
            data.expect(mode,name,k,n,len(closed),*counts,0,-1)
            strings.expect(mode,name,flags)
            totals[mode,k] += 1
    assert totals=={('mix',0):246,('mix',1):196,('mix',2):144,('mix',4):38,
                    ('stop',4):38,('slide',4):38}
    assert strings.end()==data.end()==700
    print('  624 connected designs and 76 pure baselines verified state by state',flush=True)
    return matrices


def durations(matrices):
    table = Table('timing')
    base = list(zip(*(matrices[x,y,'brake'] for x,y in LINK)))
    for code in range(8):
        mask = f'{code:03b}'
        alt = list(zip(*(matrices[x,y,'slide' if mask[i//2]=='1' else 'brake']
                         for i,(x,y) in enumerate(LINK))))
        probs = [(1,2)]
        if code==7:
            probs += [(0,1),(1,64),(1,4),(3,4),(63,64),(1,1)]
        for a,b in probs:
            weight_checks(table,(mask,a,b),4,base,alt,a,b)
    assert table.end()==70


def absolute_number(pose):
    x,m = pose
    return sum((2*v+(m>>i&1))*8**(3-i) for i,v in enumerate(x))


def mechanical():
    detail,summary = Table('physical'),Table('wiring')
    for fault in (0,1):
        rows = [None]*4096
        deliveries = [None]*4096
        success = set()
        for x in product(range(4),repeat=4):
            for h in range(16):
                pose = (x,h)
                s = absolute_number(pose)
                # Conjugate the whole device by a translation on the right.
                internal = (x[0],x[1],(x[2]-fault)%4,(x[3]-fault)%4),h
                dest = []
                for k,e in enumerate(LINK):
                    for mode in (('brake',) if k in (2,3) else ('slide','brake')):
                        y,d = tick(4,internal,e,mode)
                        original = (y[0],y[1],(y[2]+fault)%4,(y[3]+fault)%4),d
                        assert original==tick(4,pose,e,mode,fault)
                        dest.append(absolute_number(original))
                rows[s] = dest
                if h in (0,15) and len(set(internal[0]))==1:
                    success.add(s)
                test = free_cycle(4,pose)
                deliveries[s] = {(i,j):sum(r[i]==r[j] for r in test) for i,j in PAIRS}
        tags,closed,n,flags = components(rows,success)
        assert len(success)==8 and flags=='Y'*4096
        all_hits = end_hits = aligned = 0
        for s,r in enumerate(deliveries):
            detail.expect(fault,s,tags[s],int(tags[s] in closed),flags[s],
                          int(s in success),r[0,3],r[3,0])
            if s in success:
                end_hits += r[0,3]+r[3,0]
                all_hits += sum(r.values())
                aligned += all(count==4 for count in r.values())
        assert (end_hits,all_hits,aligned)==((64,384,8),(0,128,0))[fault]
        summary.expect(fault,4096,sum(map(len,rows)),n,len(closed),len(success),4096,0,0,
                       64,end_hits,384,all_hits,aligned)
    assert summary.end()==2 and detail.end()==8192


def witness(matrices):
    trace,cuts,pulses = map(Table,('story','cuts','delivery'))
    # Distances from the goal on the reversed graph, including the three hit flags.
    choices = [(e,c) for e in range(6) for c in (0,1) if c==0 or e//2!=1]
    prev = [[] for _ in range(4096)]
    next_node = [[] for _ in prev]
    for node in range(4096):
        s,seen = divmod(node,8)
        x,_ = physical(4,s)
        for e,c in choices:
            i,j = LINK[e]
            dst = matrices[i,j,'slide' if c else 'brake'][s]
            nxt = dst*8+(seen|((x[i]!=x[j])<<(e//2)))
            prev[nxt].append(node)
            next_node[node].append((e,c,nxt))
    dist = {7:0}
    q = deque([7])
    while q:
        v = q.popleft()
        for u in prev[v]:
            if u not in dist:
                dist[u] = dist[v]+1
                q.append(u)
    root = min(k//8 for k in dist if k%8==0)
    node = root*8
    path = []
    while node!=7:
        e,c,node = min((i,j,t) for i,j,t in next_node[node] if dist.get(t)==dist[node]-1)
        path.append((e,c))
    assert root==1 and path==[(0,0),(5,0),(3,0),(2,0),(0,0),(4,1)]

    def symbols(pose):
        x,h = pose
        return [str(v)+('-' if h>>i&1 else '+') for i,v in enumerate(x)]

    paper = (ROOT/'MIX.md').read_text(encoding='utf-8')
    for omit,name in zip(('none',0,1,2),'无左中右'):
        pose = physical(4,root)
        for t,(e,c) in enumerate(path):
            i,j = LINK[e]
            step = 'free' if e//2==omit else 'slide' if c else 'brake'
            new = tick(4,pose,(i,j),step)
            if omit=='none':
                trace.expect(t,fold(4,pose),*symbols(pose),e,c,
                             int(pose[0][i]!=pose[0][j]),fold(4,new))
            pose = new
        seq = free_cycle(4,pose)
        if omit=='none':
            trace.expect(len(path),fold(4,pose),*symbols(pose),'-','-','-','-')
            for i,j in PAIRS:
                for key in range(4):
                    t = next(k for k,x in enumerate(seq) if x[i]==key)
                    pulses.expect(i,j,key,t,seq[t][j])
        cuts.expect(omit,fold(4,pose),sum(x[0]==x[3] for x in seq),
                    sum(x[i]==x[j] for x in seq for i,j in PAIRS))
        # Separately check the explicitly post hoc eight-step certificate.
        pose = ((0,1,2,3),0)
        for side,word in enumerate(('sb','bb','sbbb')):
            for letter in word:
                mode = 'free' if side==omit else 'brake' if letter=='b' else 'slide'
                pose = tick(4,pose,(side,side+1),mode)
        hits = sum(r[0]==r[3] for r in free_cycle(4,pose))
        assert hits==(4 if omit=='none' else 0)
        result = '、'.join(symbols(pose)).replace('-','−')
        assert f'|{name}|{result}|{hits}|' in paper
    assert (trace.end(),cuts.end(),pulses.end())==(7,4,48)


def check():
    if not __debug__:
        raise RuntimeError('checks require assertions')
    main = chains()
    pairs()
    orders(main)
    tape_and_labels()
    print('  45,740 pair cases, 875,520 schedule cases, replays and 646,656 commands agree',flush=True)
    matrix = graphs()
    mechanical()
    witness(matrix)
    print('  8,192 physical poses across both wirings, witnesses and cuts agree',flush=True)
    durations(matrix)
    print('  14 chain designs, all 70 finite-time records agree exactly',flush=True)


if __name__=='__main__':
    check()
