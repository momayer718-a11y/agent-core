"""Different representation for the audit. No imports from the generating programs."""
from collections import Counter, defaultdict
from itertools import combinations, permutations
from pathlib import Path
from csv import DictReader
from functools import lru_cache

ROOT = Path(__file__).resolve().parent
NODES = tuple(range(6))
ALL = 511
SAMPLE = (0,1,2,3,6,12,24)


def strings(name):
    with (ROOT/(name+'.csv')).open(encoding='utf-8') as src:
        yield from DictReader(src)


def bits(x):
    return f'{x:09b}'


class Bench:
    def __init__(self,kind):
        self.kind = kind
        self.edges = [(i,j) for i,j in combinations(NODES,2)
                      if (j>=3>i if kind=='A' else i//3==j//3 or j-i==3)]
        self.half = [[(k,1 if i==a else -1) for k,(a,b) in enumerate(self.edges) if i in (a,b)]
                     for i in NODES]
        self.pick = [{k:1<<index for index,(k,sign) in enumerate(row)} for row in self.half]
        self.initial = tuple(255 for _ in NODES)

    def grad(self,x):
        return tuple(x[b]-x[a] for a,b in self.edges)

    def flux(self,mask,d):
        return tuple(sum(sign*d[k] for k,sign in row if mask>>(8-k)&1) for row in self.half)

    def step(self,mask,older,current,drag=0):
        # Discrete dynamics directly in nine differences.
        force = self.grad(self.flux(mask,current))
        resist = self.grad(self.flux(drag,[a-8*b for a,b in zip(current,older)]))
        return tuple(16*a-64*b+u+v for a,b,u,v in zip(current,older,force,resist))

    def possible(self,state):
        on = off = 0
        for k,(i,j) in enumerate(self.edges):
            hits = set()
            for node in (i,j):
                flags = self.pick[node][k]
                hits.update(bool(index&flags) for index in range(8) if state[node]>>index&1)
            if state[i] and state[j] and len(hits)==1:
                if True in hits:
                    on += 1<<(8-k)
                else:
                    off += 1<<(8-k)
        return on,off

    def local_step(self,state,change,required):
        # Compatibility by explicitly matching local subsets. All labels use local port order.
        expected = []
        for node,row in enumerate(self.half):
            x,y,z = [sign*change[k] for k,sign in row]
            expected.append((0,x,y,x+y,z,z+x,z+y,x+y+z))
        left = list(state)
        for k,(a,b) in enumerate(self.edges):
            i,j = self.pick[a][k],self.pick[b][k]
            keep1 = keep2 = 0
            for p,v in enumerate(expected[a]):
                if not state[a]>>p&1:
                    continue
                for q,u in enumerate(expected[b]):
                    if u-v==required[k] and state[b]>>q&1 and bool(p&i)==bool(q&j):
                        keep1 |= 1<<p
                        keep2 |= 1<<q
            left[a] &= keep1
            left[b] &= keep2
        return tuple(left)

    def power(self,mask,root,steps=6):
        # Krylov columns for the signed stiffness matrix. Purely an offline calculation.
        col = tuple(int(i==root) for i in NODES)
        for _ in range(steps):
            col = self.flux(mask,self.grad(col))
            yield col

    def neighbors(self,i,mask):
        return sum(1<<l for l,(k,sign) in enumerate(self.half[i]) if mask>>(8-k)&1)

    def fits(self,state,w):
        return all(bank>>self.neighbors(i,w)&1 for i,bank in enumerate(state))

    def response(self,mask,previous,d,drag=0):
        load = self.flux(mask,d)
        velocity = tuple(a-8*b for a,b in zip(d,previous))
        force = self.flux(drag,velocity)
        return load,force,velocity

    def arm(self,edges):
        return sum(1<<(8-k) for k in edges)


class Table:
    def __init__(self,name):
        self.name = name
        self.lines = (ROOT/(name+'.csv')).read_text(encoding='utf-8').splitlines()
        self.n = 1

    def check(self,*fields):
        raw = ','.join(map(str,fields))
        if self.n>=len(self.lines) or self.lines[self.n]!=raw:
            raise ValueError((self.name,self.n,self.lines[self.n][:240],raw[:240]))
        self.n += 1

    def done(self):
        assert self.n==len(self.lines),(self.name,self.n,len(self.lines))
        return self.n-1


def verify_table(name,records):
    table = Table(name)
    for row in records:
        table.check(*row)
    return table.done()


def used_ports(bench,w):
    return [set(j for j in NODES if i!=j and
                any({i,j}=={u,v} and w>>(8-k)&1 for k,(u,v) in enumerate(bench.edges)))
            for i in NODES]


def closure(ports):
    reached = [p.union({i}) for i,p in enumerate(ports)]
    for middle in NODES:
        for i in NODES:
            if middle in reached[i]:
                reached[i].update(reached[middle])
    return reached


def optical(bench):
    ports = [used_ports(bench,w) for w in range(512)]
    reach = [closure(p) for p in ports]
    def accept(w,d):
        err = []
        for size in (1,2):
            hit = [0]*4
            for j in NODES:
                choices = [k for k in NODES if k!=j]
                for event in combinations(choices,size):
                    a = ports[w][j].intersection(event)
                    b = ports[d][j].intersection(event)
                    if len(a)==len(b)==1:
                        hit[0 if a==b else 3] += 1
                    elif len(a)==1:
                        hit[1] += 1
                    elif len(b)==1:
                        hit[2] += 1
                    else:
                        hit[0] += 1
            err.extend(hit)
        missing = sum(len(a-b) for a,b in zip(reach[w],reach[d]))
        extra = sum(len(b-a) for a,b in zip(reach[w],reach[d]))
        return (*err,30-missing-extra,missing,extra)
    return ports,reach,lru_cache(None)(accept)

def power_partition(b,root):
    # Build families by iteratively intersecting single-column partitions.
    columns = [[root,*b.power(w,root)] for w in range(512)]
    result = {}
    groups = [list(range(512))]
    for t in range(7):
        refined = []
        for cl in groups:
            bucket = defaultdict(list)
            for w in cl:
                bucket[columns[w][t]].append(w)
            refined.extend(bucket.values())
        groups = refined
        if t in SAMPLE:
            for same in groups:
                zero = sum(1<<k for k in range(9) if all(not w>>k&1 for w in same))
                one = sum(1<<k for k in range(9) if all(w>>k&1 for w in same))
                for w in same:
                    result[w,t] = (same[0],len(same),one,zero)
    return result,sorted(groups)


def same_bits(state):
    return ''.join(str(bank.bit_count()) for bank in state)


def start_case(b,w,root):
    d = b.grad(tuple(int(v==root) for v in NODES))
    prev = (0,)*9
    state = b.initial
    trajectory = []
    for t in range(25):
        trajectory.append((prev,d,state))
        if t<24:
            nxt = b.step(w,prev,d)
            acc = [c-16*y+64*x for x,y,c in zip(prev,d,nxt)]
            if any(u.bit_count()>1 for u in state):
                state = b.local_step(state,d,acc)
            else:
                assert b.fits(state,w)
            prev,d = d,nxt
    return trajectory


def verify_trigger(b,w):
    # Coordinates immediately after a controlled unit increment, with an
    # unrelated fixed strain and arbitrary common translation.
    x = [3*i*i-5*i+1 for i in NODES]
    def forward(y):
        forces = b.flux(w,b.grad(y))
        return [16*a+v+8 for a,v in zip(y,forces)]
    base = forward(x)
    changed = set()
    for i in NODES:
        new = list(x)
        new[i] += 1
        y = forward(new)
        for j in NODES:
            if j!=i and y[j]!=base[j]:
                assert y[j]==base[j]+1
                changed.add(tuple(sorted((i,j))))
    return b.arm(k for k,e in enumerate(b.edges) if e in changed)

def check_open(b,ports,reach,score):
    name = b.kind
    fixed = [None]*6
    classes = []
    for root in NODES:
        member,groups = power_partition(b,root)
        fixed[root] = member
        for a in groups:
            k,n,lo,off = member[a[0],6]
            classes.append((name,root,bits(k),' '.join(map(bits,a)),bits(lo),bits(off),n))
    totals,transfer = defaultdict(Counter),defaultdict(Counter)
    pairs = set()
    rows,seqs = [],[]
    examples = {}
    opening = {}
    for w in range(512):
        assert verify_trigger(b,w)==w
        idle = (0,)*9
        assert b.step(w,idle,idle)==idle and b.local_step(b.initial,idle,idle)==b.initial
        connected = int(len(reach[w][0])==6)
        for root in NODES:
            # With zero drive, the earliest signal occurs on a shortest path.
            layer = {root:0}
            for distance in range(1,6):
                extension = {j for i in layer for j in ports[w][i] if j not in layer}
                layer.update(dict.fromkeys(extension,distance))
            onset = b.arm(k for k,(i,j) in enumerate(b.edges) if
                          i in layer and j in layer and abs(layer[i]-layer[j])==1)
            seen = 0
            first = wired = -1
            tr = start_case(b,w,root)
            for t,(prev,d,state) in enumerate(tr):
                seen |= b.arm(k for k,y in enumerate(d) if y)
                assert b.fits(state,w)
                on,off = b.possible(state)
                if on==w and wired<0:
                    wired = t
                if (on,off)==(w,511-w) and first<0:
                    first = t
                if t==6 and connected:
                    opening[w,root] = prev,d,state,fixed[root][w,t]
                if t not in SAMPLE:
                    continue
                lead,n,inc,exc = fixed[root][w,min(t,6)]
                assert not (on&~inc or off&~exc)
                if t>=6:
                    assert (inc,exc)==(on,off)
                seqs.append((name,bits(w),root,t,bits(on),bits(off),same_bits(state),
                             bits(lead),n,bits(inc),bits(exc)))
                facts = (inc|exc).bit_count()
                z = (on|off).bit_count()
                values = (1,on.bit_count(),off.bit_count(),9-z,0,0,0,0,z==9,on==w,n==1,
                          facts,facts-z,1,1,0,0,w&~seen==0,w&~seen==0 and n>1)
                for k,value in enumerate(values):
                    totals[connected,t][k] += value
            unknown = ALL-(on|off)
            rows.append((name,bits(w),root,connected,bits(w),bits(seen),bits(0),bits(onset),
                         bits(on),bits(off),bits(unknown),same_bits(state),bits(lead),n,
                         bits(inc),bits(exc),first,wired,0,0,0,0,0,0,0))
            for kind,net in [('locked',on),('onset_drive',0),('onset_quiet',onset),
                             ('all',ALL),('none',0),('omniscient_intersection',inc)]:
                pairs.add((w,net))
                y = score(w,net)
                for k,item in enumerate((1,y[4]==60,y[8]==30,*y)):
                    transfer[connected,kind][k] += item
            if not connected:
                continue
            info = (name,bits(w),root)
            if n>1 and not w&~seen:
                alt = next(z for z in range(512) if z!=w and fixed[root][z,6][0]==lead)
                examples.setdefault('strained_twin',(*info,bits(alt),'-','-','-','-'))
            if score(w,on)[8]==30 and on!=w:
                examples.setdefault('reach_hides_loss',(*info,'-','-','-','-','-'))
            if score(w,on)[6]:
                for j in NODES:
                    for a,h in combinations(sorted(ports[w][j]),2):
                        lit = {a,h}&ports[on][j]
                        if len(lit)==1:
                            examples.setdefault('collision',(*info,'-',j,a,h,lit.pop()))
    progress = [(name,c,t,*(values[k] for k in range(19)))
                for (c,t),values in sorted(totals.items())]
    traffic = [(name,bits(w),bits(n),*score(w,n)) for w,n in sorted(pairs)]
    uses = [(name,c,m,*(values[k] for k in range(14)))
            for (c,m),values in sorted(transfer.items())]
    return opening,examples,dict(assemblies=rows,history=seqs,families=classes,progress=progress,
                                 traffic=traffic,uses=uses)

def opening_checks(units):
    allrows = defaultdict(list)
    first = {}
    seeds = {}
    for name,(b,ports,reach,score) in units.items():
        start,examples,records = check_open(b,ports,reach,score)
        for k,arr in records.items():
            allrows[k].extend(arr)
        for k,item in examples.items():
            first.setdefault(k,item)
        seeds[name] = start
    allrows['first'] = [(label,*row) for label,row in sorted(first.items())]
    for fn,rows in allrows.items():
        verify_table(fn,rows)
    print('PASS 1: all 6,144 assemblies, matrix-power classes, controls and transfer',flush=True)
    return seeds


def devices():
    result = {}
    for name in ('A','B'):
        b = Bench(name)
        result[name] = (b,*optical(b))
    return result


def add(counter,row,m=1):
    for j,x in enumerate(row):
        counter[j] += m*x


def values(counter,n):
    return tuple(counter[j] for j in range(n))


def readout(score):
    return (1,score[4]==60,score[8]==30,*score)


def brake_checks(units,seeds):
    # Enumerate every grain word directly. No dependence on the generator's folding.
    arrangements = defaultdict(list)
    for name,book in seeds.items():
        for (w,s),(older,x,banks,(lead,n,on,off)) in book.items():
            arrangements[name,s,lead].append(w)
    motion = Table('drag')
    coverage = Table('coverage')
    summary,transfer,examples = defaultdict(Counter),defaultdict(Counter),{}
    for (name,root,lead),same in sorted(arrangements.items()):
        b,_,_,score = units[name]
        u,d,banks,(rep,n,on,off) = seeds[name][lead,root]
        assert n==len(same) and rep==lead
        cohort = 'open' if n>1 else 'settled'
        mask = b.arm(k for k,(i,j) in enumerate(b.edges)
                     if (on>>(8-k)&1) and max(banks[i].bit_count(),banks[j].bit_count())>1)
        sets = defaultdict(list)
        for g in range(512):
            sets[mask&g].append(g)
        record = defaultdict(dict)
        for drag,grain in sorted(sets.items()):
            m = len(grain)
            group = dict(uniform_bits=m,one=sum(g.bit_count()==1 for g in grain),
                         smooth=int(0 in grain),rough=int(511 in grain))
            speeds = [x-8*y for x,y in zip(d,u)]
            forces = b.flux(drag,speeds)
            energy = 16*sum(z*z for k,z in enumerate(speeds) if drag>>(8-k)&1)-sum(a*a for a in forces)
            assert energy>=0
            # What separates two previously equal histories is the response
            # to the additional velocity vector, independent of the old path.
            orders = {}
            for w in same:
                cols = [forces]
                for _ in range(6):
                    cols.append(b.flux(w,b.grad(cols[-1])))
                orders[w] = cols
            for w in same:
                prev,x,state,twin = u,d,banks,banks
                first = [6 if n==1 else -1,6 if on==w else -1,-1,-1,-1,-1]
                for t in range(7,14):
                    y = b.step(w,prev,x,drag if t==7 else 0)
                    raw = tuple(a-16*v+64*c for a,v,c in zip(y,x,prev))
                    corrected = [v-z for v,z in zip(raw,b.grad(forces))] if t==7 else raw
                    state = b.local_step(state,x,corrected)
                    twin = b.local_step(twin,x,raw) if energy else state
                    assert b.fits(state,w)
                    yes,no = b.possible(state)
                    a,c = b.possible(twin)
                    resolved = (yes,no)==(w,ALL-w)
                    for h,case in enumerate((resolved,yes==w,not b.fits(twin,w),not all(twin),
                                             not b.fits(state,w),not all(state))):
                        if first[h]<0 and case:
                            first[h] = t
                    prev,x = x,y
                    if t not in (7,8,9,12,13):
                        continue
                    compatible = [v for v in same if orders[v][:t-6]==orders[w][:t-6]]
                    tests = (1,resolved,yes==w,0,0,0,0,len(compatible)==1,first[2]>=0,first[3]>=0,
                             bool((a&~w)|(c&w)),(a,c)==(w,ALL-w),energy>0)
                    for tag,weight in group.items():
                        if weight:
                            add(summary[name,cohort,tag,t],tests,weight)
                assert resolved==(len(compatible)==1)
                motion.check(name,bits(w),root,bits(mask),bits(drag),m,energy,bits(yes),bits(no),
                             first[0],first[1],len(compatible),first[2],first[3],bits(a),bits(c),*first[4:])
                record[w].update(dict.fromkeys(grain,(resolved,len(compatible)==1,energy>0)))
                trial = readout(score(w,yes))
                for tag,weight in group.items():
                    if weight:
                        add(transfer[name,cohort,tag],trial,weight)
                if n>1:
                    alt = [v for v in compatible if v!=w]
                    row = (name,bits(w),root,bits(min(grain)),bits(mask),bits(drag),bits(yes),
                           bits(no),bits(min(alt)) if alt else '-')
                    for k,ok in [('win',resolved),('loss',not resolved),
                                 ('active_loss',energy and not resolved),('blind_loss',first[2]>=0)]:
                        if ok and (k not in examples or row<examples[k]):
                            examples[k] = row
        for w in same:
            rec = record[w]
            assert len(rec)==512
            def first_if(predicate):
                return next((bits(g) for g in range(512) if predicate(*rec[g])),'-')
            coverage.check(name,bits(w),root,bits(mask),len(sets),sum(x[0] for x in rec.values()),
                           sum(x[1] for x in rec.values()),sum(rec[1<<k][0] for k in range(9)),
                           first_if(lambda win,unique,active:win),
                           first_if(lambda win,unique,active:not win),
                           first_if(lambda win,unique,active:active and not win))
    assert (motion.done(),coverage.done())==(8466,2418)
    verify_table('braking',[(*k,*values(c,13)) for k,c in sorted(summary.items())])
    verify_table('after',[(*k,*values(c,14)) for k,c in sorted(transfer.items())])
    verify_table('witness',[(k,*r) for k,r in sorted(examples.items())])
    print('PASS 2: 1,238,016 grain assignments, dissipation, response powers and blind controls',flush=True)


ORDER_N = 6**6
UNIVERSE = (1<<ORDER_N)-1
POLICIES = ('three','first','six','together','ungated')


def ranks():
    # The integer's bit positions index all six-tuples of priorities.
    parts = []
    for site in NODES:
        width = 6**(5-site)
        block = (1<<width)-1
        copies = UNIVERSE//((1<<(6*width))-1)
        parts.append([block*copies<<(rank*width) for rank in NODES])
    return parts


SLICES = ranks()


def local_maps(b):
    # For each local subset, a bit set of compatible global networks.
    choices = [[0]*8 for _ in NODES]
    for w in range(512):
        for i in NODES:
            choices[i][b.neighbors(i,w)] |= 1<<w
    return choices


def restrict(b,table,d,load,family):
    if family.bit_count()==1:
        return family
    for i in NODES:
        x,y,z = (sign*d[k] for k,sign in b.half[i])
        matches = 0
        for j,u in enumerate((0,x,y,x+y,z,z+x,z+y,x+y+z)):
            if u==load[i]:
                matches |= table[i][j]
        family &= matches
    return family


def coordinates(b,d):
    z = [0]+[None]*5
    for _ in range(5):
        for k,(i,j) in enumerate(b.edges):
            if z[i] is not None:
                z[j] = z[i]+d[k]
            elif z[j] is not None:
                z[i] = z[j]-d[k]
    assert b.grad(z)==d
    return z


def ties(b,previous,d,on):
    # Use all three pairs of contacts, not a hash of equal readings.
    groups,all_ports = [],[]
    for i in NODES:
        allowed = whole = 0
        for (k,a),(l,c) in combinations(b.half[i],2):
            if a*d[k]==c*d[l] and a*previous[k]==c*previous[l] and d[k]!=8*previous[k]:
                pair = (256>>k)|(256>>l)
                whole |= pair
                if pair&on==pair:
                    allowed |= pair
        groups.append(allowed)
        all_ports.append(whole)
    return tuple(groups),tuple(all_ports)


def priority(b):
    result = {}
    for i in NODES:
        numbers = {}
        for k,sign in b.half[i]:
            a,c = b.edges[k]
            numbers[a+c-i] = 256>>k
        orders = tuple(permutations(sorted(numbers)))
        for size in (2,3):
            for ids in combinations(sorted(numbers),size):
                group = sum(numbers[k] for k in ids)
                winners = [numbers[next(j for j in seq if j in ids)] for seq in orders]
                for r,choice in enumerate(winners):
                    covering = sum(SLICES[i][x] for x,v in enumerate(winners) if choice==v)
                    result[i,group,r] = choice,covering,winners.index(choice)
    return result


def requirements(policy,trajectory,prior,selector):
    scheduled = defaultdict(int)
    cover = UNIVERSE
    count = 0
    horizon = (6,) if policy=='six' else range(1,24)
    run = 1 if policy in ('six','first') else 3
    bank = int(policy=='ungated')
    for i in NODES:
        for t in horizon:
            mask = trajectory[t][6+bank][i]
            if not mask or t<run:
                continue
            if any(trajectory[k][6+bank][i]!=mask for k in range(t+1-run,t)):
                continue
            count += 1
            if policy=='together':
                scheduled[t] |= mask
                assert prior[i]=='0'
            else:
                chosen,region,low = selector[i,mask,int(prior[i])]
                assert int(prior[i])==low
                cover &= region
                scheduled[t] |= chosen
            break
        else:
            assert prior[i]=='0'
    return tuple(sorted(scheduled.items())),cover,count


def facts(b,w,localmap,source,events,memo):
    # Use recorded mechanical actions only to reconstruct the motion. A separate
    # function checks whether the local observations actually demand those actions.
    if not memo:
        d = b.grad(tuple(int(i==source) for i in NODES))
        memo[0,()] = ((0,)*9,d,b.initial,0,0,(1<<512)-1,(0,)*6,(0,)*6)
    trajectory = [memo[0,()]]
    extra = dict(events)
    key = ()
    for t in range(24):
        action = extra.get(t,0)
        if action:
            key += ((t,action),)
        if (t+1,key) not in memo:
            prev,d,state,on,off,family,_,_ = trajectory[-1]
            load,brake,velocity = b.response(w,prev,d,action)
            if action:
                dissipation = 16*sum(z*z for k,z in enumerate(velocity) if action>>(8-k)&1)
                assert dissipation>sum(x*x for x in brake)
            y = b.step(w,prev,d,action)
            target = tuple(a-16*x+64*p-r for a,x,p,r in zip(y,d,prev,b.grad(brake)))
            assert target==b.grad(load)
            if any(mask.bit_count()>1 for mask in state):
                state = b.local_step(state,d,target)
                assert b.fits(state,w)
                on,off = b.possible(state)
            alternatives = restrict(b,localmap,d,load,family)
            assert alternatives>>w&1
            memo[t+1,key] = (d,y,state,on,off,alternatives,*ties(b,d,y,on))
        trajectory.append(memo[t+1,key])
    return trajectory


def local_checks(units,seeds):
    stats,gains = defaultdict(Counter),defaultdict(Counter)
    examples = {}
    coverage = Table('orders')
    count = 0
    for name,(b,ports,reach,score) in units.items():
        selector = priority(b)
        localmap = local_maps(b)
        stream = iter(strings('branches_'+name.lower()))
        row = next(stream,None)
        for w,source in sorted(seeds[name]):
            base = seeds[name][w,source]
            status = 'settled' if base[3][1]==1 else 'open'
            memo = {}
            for policy in POLICIES:
                tag = (policy,name,status)
                totals = stats[tag]
                gain = gains[tag]
                wanted = (policy,name,bits(w),str(source))
                seen = wins = wires = paths = 0
                first = {}
                prev_order = ''
                while row and tuple(row[k] for k in ('policy','frame','wiring','start'))==wanted:
                    count += 1
                    paths += 1
                    label = row['first_order']
                    assert len(label)==6 and label>prev_order
                    prev_order = label
                    events = () if row['actions']=='-' else tuple(tuple(map(int,s.split('.')))
                                                                  for s in row['actions'].split())
                    tr = facts(b,w,localmap,source,events,memo)
                    actions,cover,reqs = requirements(policy,tr,label,selector)
                    assert actions==events and not seen&cover
                    seen |= cover
                    weight = cover.bit_count()
                    assert int(row['weight'])==weight
                    _,d,state,yes,no,family,_,_ = tr[-1]
                    assert yes&~w==0 and no&w==0
                    count_graphs = family.bit_count()
                    complete = yes==w and no==ALL-w
                    # At least 12 consecutive common passive transitions are
                    # already in the record. Same-history rivals persist forever.
                    last = events[-1][0] if events else 0
                    assert last<=11 and complete==(count_graphs==1)
                    rivals = family^(1<<w)
                    alternative = bits((rivals&-rivals).bit_length()-1) if rivals else '-'
                    brakes = sum(g.bit_count() for _,g in events)
                    untrusted = sum((g&~tr[t][3]).bit_count() for t,g in events)
                    fake = sum((g&~w).bit_count() for t,g in events)
                    expected = (bits(yes),bits(no),str(count_graphs),alternative,
                                str(reqs),str(brakes),str(untrusted),str(fake),'0','0')
                    assert tuple(row.values())[7:]==expected
                    if fake:
                        first.setdefault('invented',label)
                    effect = (1,complete,yes==w,count_graphs==1,0,not complete,0,0,0,0,0,
                              bool(events),reqs,brakes,untrusted,fake,fake>0)
                    add(totals,effect,weight)
                    totals[17] = max(totals[17],last)
                    add(gain,readout(score(w,yes)),weight)
                    wins += complete*weight
                    wires += (yes==w)*weight
                    kind = 'win' if complete else 'loss'
                    first.setdefault(kind,label)
                    for k in (kind,status+'_'+kind):
                        if (policy,k) not in examples:
                            trace = []
                            actions = dict(events)
                            for t in range(1,25):
                                _,x,st,z,h,fam,_,_ = tr[t]
                                trace.append((policy,k,name,bits(w),source,label,t,bits(actions.get(t-1,0)),
                                              bits(z),bits(h),same_bits(st),fam.bit_count(),*coordinates(b,x)))
                            examples[policy,k] = ((k,*row.values()),trace)
                    row = next(stream,None)
                assert seen==UNIVERSE, (wanted,'missing or duplicated priority vectors')
                totals[18] += wins>0
                totals[19] += wins==ORDER_N
                totals[20] += 1
                coverage.check(policy,name,bits(w),source,status,paths,wins,wires,
                               *(first.get(k,'-') for k in ('win','loss','invented')))
        assert row is None
        print('  frame',name,'complete order partitions and passive witnesses agree',flush=True)
    assert coverage.done()==12090 and count==40530
    verify_table('policies',[(*k,*values(c,21)) for k,c in sorted(stats.items())])
    verify_table('transfer',[(*k,*values(c,14)) for k,c in sorted(gains.items())])
    ordered = [v for k,v in sorted(examples.items())]
    verify_table('samples',[row for row,log in ordered])
    verify_table('paths',[line for row,log in ordered for line in log])
    print('PASS 3: five policies, each 112,814,208 cases, no gaps or overlaps',flush=True)


def audit():
    if not __debug__:
        raise RuntimeError('enable Python assertions')
    units = devices()
    seeds = opening_checks(units)
    brake_checks(units,seeds)
    local_checks(units,seeds)


if __name__=='__main__':
    audit()
