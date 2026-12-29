"""No probe or scheduled action. Bare, dry, frictionless and loaded service."""
from collections import Counter,defaultdict
from pathlib import Path
from apparatus import Rig,ALL,CHECKS,END,NODES,arrivals,bits,comparison,csv,first,level_error,union

FILES = ('baseline','cases_a','cases_b','outcomes','timecourse','examples')
BASE_FIELDS = ('frame','wiring','start','connected','locked','excluded','class_size')
CASE = ('frame','wiring','start','store','cohort','first_load','load_edges','drag_edges',
        'lock_time','wired_time','unique_time','locked','excluded','class_size','new_flow','first_new',
        'smooth_arrival','active_arrival','smooth_error','active_error','wrong_on','wrong_off','empty','lost_truth')
MEASURES = ('runs','decided','wired','unique','local_gap','first_service','first_resisted','new_flow',
            'arrive_early','arrive_equal','arrive_late','both_empty','wet_only','smooth_only',
            'error_lower','error_equal','error_higher','wrong_on','wrong_off','empty','lost_truth')
GROWTH = ('runs','decided','wired','unique','locked','excluded','moving','filled','new_flow')


def baseline():
    rows = [BASE_FIELDS]
    for name in 'AB':
        rig = Rig(name)
        for w in range(512):
            conn = int(rig.connected(w))
            for s in NODES:
                h,e = rig.run(w,s,None,lambda t:(0,0))
                # The open but dry circuit cannot transport any mass.
                assert not any(rig.supply(t,x)[1].flow for t,x in enumerate(h[:-1]))
                assert not any(rig.faults(w,h))
                end = h[-1]
                rows.append((name,bits(w),s,conn,bits(end.on),bits(end.off),end.rivals.bit_count()))
    return csv(rows)


def smooth(rig,passive,store):
    # With no reaction the mechanical path and candidate lists are the bare ones.
    h = [passive[0]._replace(p=tuple(int(i==store) for i in NODES))]
    e = []
    for t,x in enumerate(passive[1:]):
        p,m = rig.supply(t,h[-1],friction=0)
        assert not any(m.force)
        h.append(x._replace(p=p))
        e.append(m)
    return h,e


def count(totals,key,values):
    for i,v in enumerate(values):
        totals[key][i] += v


def table(head,fields,mapping):
    return csv([(*head,*fields)]+[(*key,*(r[i] for i in range(len(fields))))
                                for key,r in sorted(mapping.items())])


def service():
    totals,progress = defaultdict(Counter),defaultdict(Counter)
    examples = {}
    output = []
    for kind in 'AB':
        rig = Rig(kind)
        cases = [CASE]
        for w in range(512):
            if not rig.connected(w):
                continue
            for root in NODES:
                quiet,blank = rig.run(w,root,None)
                decided0 = quiet[-1].on|quiet[-1].off==ALL
                cohort = 'settled' if decided0 else 'open'
                unknown = ALL^(quiet[-1].on|quiet[-1].off)
                for k in NODES:
                    info = kind,bits(w),root,k,cohort
                    control,free = smooth(rig,quiet,k)
                    h,e = rig.run(w,root,k)
                    faults = rig.faults(w,h)
                    t0 = first(e,lambda a:a.flow)
                    if t0!=-1:
                        act = e[t0].flow
                        damp = e[t0].resistance
                        assert act&h[t0-1].on==0 and t0>0
                        assert all(x==y for x,y in zip(h[:t0+1],control[:t0+1]))
                    else:
                        act = damp = 0
                    final = h[-1]
                    real = first(h,lambda u:u.on==w and u.off==ALL^w)
                    wired = first(h,lambda u:u.on==w)
                    unique = first(h,lambda u:u.rivals.bit_count()==1)
                    carried = union(a.flow&unknown for a in e)
                    first_new = first(e,lambda a:a.flow&unknown)
                    a0,a1 = arrivals(control),arrivals(h)
                    m0,m1 = level_error(control[-1],END),level_error(final,END)
                    when = []
                    for i in NODES:
                        if i==k:
                            continue
                        if min(a0[i],a1[i])<0:
                            when.append(2 if a0[i]==a1[i] else 3 if a0[i]<0 else 4)
                        else:
                            when.append(comparison(a1[i],a0[i]))
                    cases.append((*info,t0,bits(act),bits(damp),real,wired,unique,bits(final.on),
                                  bits(final.off),final.rivals.bit_count(),bits(carried),first_new,
                                  ' '.join(map(str,a0)),' '.join(map(str,a1)),m0,m1,*faults))
                    vals = (1,real>=0,wired>=0,unique>=0,real<0 and unique>=0,t0>=0,damp!=0,
                            carried!=0,*(when.count(i) for i in (-1,0,1,2,3,4)),
                            m1<m0,m1==m0,m1>m0,*faults)
                    for alignment in ('any','same' if k==root else 'other'):
                        count(totals,(kind,cohort,alignment),vals)
                    for tag,history,events in [('bare',quiet,blank),('dry',quiet,blank),
                                                ('smooth',control,free),('loaded',h,e)]:
                        for t in CHECKS:
                            z = history[t]
                            item = (1,z.on==w and z.off==ALL^w,z.on==w,z.rivals.bit_count()==1,
                                    z.on.bit_count(),z.off.bit_count(),sum(bool(m.flow) for m in events[:t]),
                                    sum(q>0 for q in z.p),bool(unknown&union(m.flow for m in events[:t])))
                            count(progress,(kind,cohort,tag,t),item)
                    if cohort=='open':
                        for label,condition in [('resolved',real>=0),('failed_active',real<0 and damp),
                                                ('used',carried),('observer_only',unique>=0 and real<0),
                                                ('late',1 in when or 4 in when),('worse',m1>m0),
                                                ('same_origin',root==k),('dry_start',t0<0)]:
                            if condition:
                                examples.setdefault(label,cases[-1])
                    elif real<0:
                        examples.setdefault('regressed',cases[-1])
        output.append(csv(cases))
    summary = table(('frame','cohort','alignment'),MEASURES,totals)
    profile = table(('frame','cohort','mode','t'),GROWTH,progress)
    cases = csv([('kind',*CASE)]+[(k,*r) for k,r in sorted(examples.items())])
    return (*output,summary,profile,cases)


def records():
    return (baseline(),*service())


if __name__=='__main__':
    for name,data in zip(FILES,records(),strict=True):
        print(name,data.count('\n')-1,len(data),flush=True)
        assert len(data)<4000000
        Path(name+'.csv').write_text(data)
