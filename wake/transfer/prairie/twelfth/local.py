"""Irreversible local requests. Enumerate orderings lazily, keeping exact weights."""
from collections import Counter,defaultdict
from itertools import permutations,product
from plates import Frame,FRAMES,ALL,ZERO,V,code,csv
from opening import SCORE

POLICIES = ('three','first','six','together','ungated')
FILES = ('branches_a','branches_b','policies','transfer','orders','samples','paths')
MEASURE = ('runs','decided','wired','unique','local_gap','permanent','finite_only',
           'wrong_on','wrong_off','empty','lost_truth','acted','requests','dampers',
           'unlocked','invented','false_brake_runs','last_request')
ORDERS = 6**6


def choices(f):
    look = {}
    for i in V:
        for order,leads in enumerate(permutations(sorted(f.ports[i]))):
            for b in [x for j,x in leads]:
                for mask in range(8):
                    group = tuple(edge for k,(_,edge) in enumerate(sorted(f.ports[i]))
                                  if mask>>k&1)
                    if b in group and b==next(edge for _,edge in leads if edge in group):
                        look.setdefault((i,sum(group),b),str(order))
    return look


def wish(f,i,on,older,x):
    seen = {}
    for j,b in f.ports[i]:
        if not on&b:
            continue
        a,c = older[j]-older[i],x[j]-x[i]
        if c!=8*a:
            seen[a,c] = seen.get((a,c),0)|b
    return next((v for v in seen.values() if v.bit_count()>=2),0)


def ask(f,policy,t,banks,older,x,memo,orderbook):
    known,_ = f.marks(banks)
    work = list(memo)
    options = []
    for i,(prev,age) in enumerate(memo):
        if age<0 or policy=='six' and t!=6:
            continue
        mask = wish(f,i,ALL if policy=='ungated' else known,older,x)
        age = (age+1 if mask==prev else 1) if mask else 0
        if age<(1 if policy in ('six','first') else 3):
            work[i] = mask,age
            continue
        work[i] = 0,-1
        if policy=='together':
            options.append([(i,mask,'0')])
        else:
            options.append([(i,b,orderbook[i,mask,b]) for j,b in f.ports[i] if b&mask])
    for applied in product(*options):
        drag = 0
        for _,bits,_ in applied:
            drag |= bits
        yield tuple(work),applied,drag,known


def equal_forever(f,w,other,older,x):
    # After the last allowed act, the centered pair of states has dimension 12.
    # Check the linear null condition on a spanning sequence, without raising scores.
    u = tuple(v-older[0] for v in older)
    z = tuple(v-x[0] for v in x)
    for _ in range(12):
        action = f.action(w,z)
        if f.action(other,z)!=action:
            return False
        u,z = z,tuple(16*a-64*b+c for a,b,c in zip(z,u,action))
    return True


def trials(f,w,root,policy,orderbook,cache):
    # Each retained triple has an integer in the common scale 8**t.
    def agree(old,x,load):
        if len(old)==1:
            return old
        key = (old,tuple(v-x[0] for v in x),load)
        if key not in cache:
            cache[key] = tuple(m for m in old if f.action(m,x)==load)
        return cache[key]

    def walk(t,u,x,banks,memo,order,weight,events,alternatives,log,empty,loss):
        if t==24:
            on,off = f.marks(banks)
            dec = on==w and off==(ALL^w)
            other = next((a for a in alternatives if a!=w and equal_forever(f,w,a,u,x)),None)
            forever = other is not None
            assert not (forever and dec)
            unknown = not dec and not forever
            requests = sum(s for step,b,s,known in events)
            dampers = sum(b.bit_count() for step,b,s,known in events)
            unlocked = sum((b&~known).bit_count() for step,b,s,known in events)
            fake = sum((b&~w).bit_count() for step,b,s,known in events)
            last = events[-1][0] if events else 0
            effect = (1,dec,on==w,len(alternatives)==1,not dec and len(alternatives)==1,
                      forever,unknown,bool(on&~w),bool(off&w),empty,loss,bool(events),requests,
                      dampers,unlocked,fake,fake>0,last)
            action = ' '.join(f'{tick}.{b}' for tick,b,n,k in events) or '-'
            row = (policy,f.name,code(w),root,''.join(order),weight,action,code(on),
                   code(off),len(alternatives),'-' if other is None else code(other),
                   requests,dampers,unlocked,fake,int(empty),int(loss))
            yield row,effect,f.score(w,on),log
            return
        if t==0:
            actions = [(memo,(),0,0)]
        else:
            actions = list(ask(f,policy,t,banks,u,x,memo,orderbook))
        assert weight%len(actions)==0
        load = f.action(w,x)
        alts = agree(alternatives,x,load)
        for changed,applied,drag,known in actions:
            perm = list(order)
            path = events
            b = ZERO
            if drag:
                for i,_,label in applied:
                    perm[i] = label
                path = events+((t,drag,len(applied),known),)
                velocity = tuple(p-8*q for p,q in zip(x,u))
                b = f.action(drag,velocity)
                assert sum((8*p+z)**2 for p,z in zip(velocity,b))<sum((8*p)**2 for p in velocity)
            y = tuple(16*x[i]-64*u[i]+load[i]+b[i]+8**(t+1) for i in V)
            next_banks = f.compare(banks,u,x,y,b)
            on,off = f.marks(next_banks)
            sizes = ''.join(str(len(s)) for s in next_banks)
            tick = (t+1,code(drag),code(on),code(off),sizes,len(alts),*(v-y[0] for v in y))
            yield from walk(t+1,x,y,next_banks,changed,tuple(perm),weight//len(actions),
                            path,alts,log+(tick,),empty or not all(next_banks),
                            loss or not f.truth_survives(w,next_banks))

    yield from walk(0,ZERO,tuple(1+int(i==root) for i in V),f.full,((0,0),)*6,
                    ('0',)*6,ORDERS,(),tuple(range(512)),(),False,False)


def collect():
    header = ('policy','frame','wiring','start','first_order','weight','actions','locked',
              'excluded','equals','permanent_twin','requests','dampers','unlocked','invented',
              'empty','lost_truth')
    records = {key:[header] for key in FRAMES}
    summary = [('policy','frame','cohort',*MEASURE,'best_count','worst_count','problems')]
    use = [('policy','frame','cohort','runs','perfect_two','perfect_reach',*SCORE)]
    detail = [('policy','frame','wiring','start','cohort','paths','order_success',
               'order_wired','first_win','first_loss','first_invented')]
    samples = [('class',*header)]
    paths = [('policy','class','frame','wiring','start','order','t','previous_drag','locked',
              'excluded','sizes','equals',*(f'rel{i}' for i in V))]
    totals = defaultdict(Counter)
    transfers = defaultdict(Counter)
    chosen = {}
    for name in FRAMES:
        f = Frame(name)
        book = choices(f)
        cache = {}
        for w in range(512):
            if f.reach(w)[0]!=63:
                continue
            for root in V:
                old = tuple(f.follow(f.chain(w,root,n=6,base=1)))[-1]
                cohort = 'settled' if f.marks(old)==(w,w^ALL) else 'open'
                for policy in POLICIES:
                    key = (policy,name,cohort)
                    block = totals[key]
                    counts = transfers[key]
                    packed = list(trials(f,w,root,policy,book,cache))
                    assert sum(row[5] for row,eff,score,log in packed)==ORDERS
                    complete = wired = 0
                    first = {}
                    for row,eff,score,log in sorted(packed):
                        records[name].append(row)
                        weight = row[5]
                        for field,v in zip(MEASURE,eff,strict=True):
                            if field=='last_request':
                                block[field] = max(v,block[field])
                            else:
                                block[field] += weight*v
                        for field,v in zip(SCORE,score,strict=True):
                            counts[field] += weight*v
                        counts['perfect_two'] += weight*(score[4]==60)
                        counts['perfect_reach'] += weight*(score[8]==30)
                        complete += weight*eff[1]
                        wired += weight*eff[2]
                        kind = 'win' if eff[1] else 'loss'
                        first.setdefault(kind,row[4])
                        if row[14]:
                            first.setdefault('invented',row[4])
                        for label in (kind,cohort+'_'+kind):
                            chosen.setdefault((policy,label),(row,log))
                    block['best_count'] += complete>0
                    block['worst_count'] += complete==ORDERS
                    block['problems'] += 1
                    detail.append((policy,name,code(w),root,cohort,len(packed),complete,wired,
                                   *(first.get(k,'-') for k in ('win','loss','invented'))))
    for key,b in sorted(totals.items()):
        summary.append((*key,*(b[k] for k in MEASURE),b['best_count'],b['worst_count'],b['problems']))
        c = transfers[key]
        use.append((*key,b['runs'],c['perfect_two'],c['perfect_reach'],*(c[k] for k in SCORE)))
    for (policy,label),(row,log) in sorted(chosen.items()):
        samples.append((label,*row))
        paths.extend((policy,label,*row[1:5],*line) for line in log)
    return tuple(map(csv,(records['A'],records['B'],summary,use,detail,samples,paths)))


if __name__=='__main__':
    from pathlib import Path
    for name,data in zip(FILES,collect(),strict=True):
        print(name,data.count('\n')-1,len(data),flush=True)
        if len(data)<4000000:
            Path(name+'.csv').write_text(data)
