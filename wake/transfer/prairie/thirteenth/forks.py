"""Counterfactuals only remove naturally occurring transport or its passive reaction."""
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
from csv import DictReader
from apparatus import Rig,END,NODES,ALL,bits,csv,first,liquid,positions,union
from passive import table,count

ROOT = Path(__file__).resolve().parent
FILES = ('events','links','paired','by_case','by_group','first_cases','flows')
ARMS = 'FGOIH'
TRIAL = ('frame','wiring','start','store')
EVENT = (*TRIAL,'t','e','batch')
LINK = (*EVENT,'u','f','receiver','far','strong','amount_F','amount_I',
        'observer_F','observer_I','gate_G','flow_G','receive_G','gate_O','gate_H')
METRICS = ('events','nonzero','strict','strong','adjacent','adjacent_strong','later_gate_G',
           'never_gate_G','never_flow_G','observer_first','resolved_only_F','resolved_only_G',
           'more_locks_F','more_locks_G','more_used_F','more_used_G')


def read(name):
    with (ROOT/(name+'.csv')).open(encoding='utf-8') as stream:
        yield from DictReader(stream)


def cases():
    for name in 'AB':
        f = Rig(name)
        for row in read('cases_'+name.lower()):
            if row['cohort']=='open':
                yield f,int(row['wiring'],2),int(row['start']),int(row['store']),int(row['first_load'])


def restrict(t,b,tag,step):
    if step<t or tag=='F':
        return ALL,ALL
    if tag=='G':
        return ALL,ALL^b if step==t else ALL
    if tag=='O':
        return (ALL^b,ALL) if step==t else (ALL,ALL)
    if tag=='I':
        return ALL,b if step==t else 0
    assert tag=='H'
    return ALL,0


def branches(f,w,whole,t,b):
    h,e = whole
    out = {'F':whole}
    for tag in 'GOIH':
        path,motions = list(h[:t+1]),list(e[:t])
        for a in range(t,END):
            state,evt = f.advance(w,a,path[-1],*restrict(t,b,tag,a))
            path.append(state)
            motions.append(evt)
        assert not any(f.faults(w,path))
        assert path[t+1].banks==h[t+1].banks
        assert path[t+1].rivals==h[t+1].rivals
        if tag!='O':
            assert path[t+1].p==h[t+1].p
        out[tag] = path,motions
    return out


def decisions(f,t,unknown,worlds):
    # f is tested at its first lock in the factual branch. A dry first lock is not a hit.
    facts,actual = worlds['F']
    for u in range(t+1,END):
        choices = unknown&facts[u].on&~facts[u-1].on&actual[u].flow
        if not choices:
            continue
        for i,j,b in f.actual[choices]:
            solo,events = worlds['I']
            if not (events[u].flow&b) or solo[u-1].on&b:
                continue
            if any(worlds[k][0][u].on&b for k in 'GOH'):
                continue
            a,z = (i,j) if facts[u].p[i]>facts[u].p[j] else (j,i)
            if solo[u].p[a]<=solo[u].p[z]:
                continue
            def first_drop(k):
                h,e = worlds[k]
                incoming = sum(b0 for r,b0 in f.ports[z] if e[u].flow&b0 and h[u].p[r]>h[u].p[z])
                return h[u].p[z]==0 and h[u+1].p[z]>0 and incoming==b
            strong = all(first_drop(k) for k in 'FI') and all(
                worlds[k][0][u+1].p[z]==0 for k in 'GOH')
            with_edge = sum(1<<m for m in range(512) if m&b)
            def outside(k):
                return first(worlds[k][0],lambda s:not s.rivals&~with_edge)
            def locked(k):
                return first(worlds[k][0],lambda s:s.on&b)
            def amount(k):
                p = worlds[k][0][u].p
                return str(Fraction(p[a]-p[z],liquid(u+1)))
            yield (u,b,z,strong,amount('F'),amount('I'),outside('F'),outside('I'),locked('G'),
                   first(worlds['G'][1],lambda m:m.flow&b),first(worlds['G'][0],lambda s:s.p[z]),
                   locked('O'),locked('H'))


def add_example(examples,kind,key,worlds,target=None):
    if kind not in examples:
        examples[kind] = key,worlds,target


def examples_csv(examples):
    samples = [('kind',*EVENT,'u','f','receiver')]
    timeline = [('kind','branch','t','locked','excluded','rivals','flow','resisted',
                 *(f'p{i}' for i in NODES),*(f'x{i}' for i in NODES))]
    for kind,(key,worlds,goal) in sorted(examples.items()):
        samples.append((kind,*key,*(goal or ('-','-','-'))))
        for tag,(h,e) in worlds.items():
            for t,z in enumerate(h):
                timeline.append((kind,tag,t,bits(z.on),bits(z.off),z.rivals.bit_count(),
                                 bits(e[t].flow) if t<END else '-',bits(e[t].resistance) if t<END else '-',
                                 *z.p,*z.x))
    return csv(samples),csv(timeline)


def records():
    events = [(*EVENT,'amount','signed_velocity_gap','resisted',*(f'locked_{k}' for k in ARMS),
               *(f'full_{k}' for k in ARMS),*(f'new_flow_{k}' for k in ARMS),
               'strict','strong','adjacent','adjacent_strong')]
    links = [LINK]
    totals,bundles,examples = defaultdict(Counter),defaultdict(Counter),{}
    bycase = [(*TRIAL,'batch',*METRICS)]
    for f,w,start,source,t0 in cases():
        header = (f.kind,bits(w),start,source)
        base = f.run(w,start,source,lambda t:(ALL,0))[0][-1]
        unknown = ALL^(base.on|base.off)
        path,real = f.run(w,start,source)
        grouped = {k:Counter() for k in ('first','later')}
        for t in range(1,END):
            eligible = real[t].flow&~path[t-1].on
            batch = 'first' if t==t0 else 'later'
            for i,j,b in f.actual[eligible]:
                event = (*header,t,str(i)+str(j),batch)
                worlds = branches(f,w,(path,real),t,b)
                locked = [h[-1].on for h,e in worlds.values()]
                done = [int(h[-1].on==w and h[-1].off==ALL^w) for h,e in worlds.values()]
                carries = [unknown&union(m.flow for m in e) for h,e in worlds.values()]
                material = int(bool(real[t].resistance&b))
                p = path[t].p
                v = path[t].v
                amount = str(Fraction(abs(p[j]-p[i]),liquid(t+1)))
                gap = str(Fraction(v[j]-v[i],positions(t)))
                flags = [0]*8
                for u,other,z,strong,fv,iv,seen,solo,g,c,r,o,a in decisions(f,t,unknown,worlds):
                    l,h,_ = f.actual[other][0]
                    far = not {i,j}&{l,h}
                    target = (u,str(l)+str(h),z)
                    links.append((*event,*target,int(far),int(strong),fv,iv,seen,solo,g,c,r,o,a))
                    if far:
                        flags[0] = 1
                        flags[1] |= int(strong)
                        flags[4] |= int(g>u)
                        flags[5] |= int(g<0)
                        flags[6] |= int(c<0)
                        flags[7] |= int(seen<u)
                        add_example(examples,batch+'_strict',event,worlds,target)
                        if strong:
                            add_example(examples,batch+'_strong',event,worlds,target)
                        if u>t+2:
                            add_example(examples,batch+'_slow',event,worlds,target)
                        if g<0:
                            add_example(examples,batch+'_pending',event,worlds,target)
                    else:
                        flags[2] = 1
                        flags[3] |= int(strong)
                        add_example(examples,batch+'_near',event,worlds,target)
                    if start==source:
                        add_example(examples,'same',event,worlds,target)
                more = (int(done[0]>done[1]),int(done[1]>done[0]),int(bool(locked[0]&~locked[1])),
                        int(bool(locked[1]&~locked[0])),int(bool(carries[0]&~carries[1])),
                        int(bool(carries[1]&~carries[0])))
                if more[1]:
                    add_example(examples,batch+'_reverse',event,worlds)
                vals = (1,material,*flags,*more)
                events.append((*event,amount,gap,material,*map(bits,locked),*done,*map(bits,carries),
                               *flags[:4]))
                for alignment in ('all','same' if start==source else 'other'):
                    count(totals,(f.kind,alignment,batch),vals)
                grouped[batch].update(dict(zip(METRICS,vals,strict=True)))
        for batch,cnt in grouped.items():
            bycase.append((*header,batch,*(cnt[key] for key in METRICS)))
            count(bundles,(f.kind,batch),(1,*(bool(cnt[key]) for key in METRICS)))
    return (csv(events),csv(links),table(('frame','alignment','batch'),METRICS,totals),csv(bycase),
            table(('frame','batch'),('denominator',*METRICS),bundles),*examples_csv(examples))


if __name__=='__main__':
    for name,data in zip(FILES,records(),strict=True):
        print(name,len(data),data.count('\n')-1,flush=True)
        assert len(data)<4000000
        Path(name+'.csv').write_text(data)
