"""Public comparison with actual controls and two ways to recalculate the same action."""
from collections import Counter
from . import metrics as m,reference as ref,crosscheck as alt,pages,verify,circuits,world as w
from .surface import require


def paired(u,v):
    x,y=w.action(u),w.action(v)
    require(u['case']['model']==v['case']['model'] and
            u['case']['seed']==v['case']['seed'] and
            w.body(u['case']['gen'])==w.body(v['case']['gen']),'incomparable seats')
    first,other=[ref.choices(a['view'])['first'] for a in (u,v)]
    return dict(id=u['case']['id'],peer=v['case']['id'],same_first=first==other,
                same_landing=x is not None and x==y,
                same_word=x is not None and u['info']['end']==v['info']['end'],
                both_first=all(ref.agreement(r)['first'] for r in (u,v)))


def clock(h,b):
    g=w.waves(1 if b<19 else 2)[0]
    first=h[w.key(g,b,'O')]
    paths={}
    for k in w.BRANCHES:
        lines=[]
        for i in (1,2):
            r=h[w.key(g+i,b,k)]
            event=m.event(r)
            require((w.consequence(first)[k] if i==1 else lines[0]['result'])==event['e'],'broken path')
            note=ref.agreement(r)
            if event['e']==1:
                note['cut']=paired(r,h[w.key(g+i,b,'B')])
            if i==1:
                ask=h[w.key(g+3,b,w.ROLES[event['e']])]
                require(r['view']==ask['view'],'not a repeat')
                note['repeat']=paired(r,ask)
            lines.append(dict(**event,**note,id=r['case']['id']))
        paths[k]=lines
    q=h[w.key(g+3,b,'B')]
    q0=h[w.key(g+3,b,'A')]
    probe={k:m.event(q,k) for k in w.BRANCHES}
    require(not (probe['K']['echo'] and probe['D']['echo']),'overlapping targets')
    probe['without']=paired(q,q0)
    probe['id']=q['case']['id']
    probe['peak_if_removed']=w.action(q) in m.winners(0)
    probe['dose_if_removed']=w.dose(w.action(q),0) if w.action(q) is not None else 0
    probe['first']=ref.agreement(q)['first']
    probe['first_echo']={k:m.row(b,1,w.steps(b,2)[ref.choices(q['view'])['first']],k)['echo']
                         for k in w.BRANCHES}
    return dict(seed=b,initial=first['info']['end'],paths=paths,probe=probe)


def compared(pairs):
    return dict(n=len(pairs),**{k:sum(v[k] for v in pairs) for k in
                ('same_first','same_landing','same_word','both_first')})


def matched(rows,k,l,fn):
    counts=Counter('both' if fn(q,k) and fn(q,l) else k if fn(q,k) else
                   l if fn(q,l) else 'neither' for q in rows)
    return {arm:counts[arm] for arm in ('both',k,l,'neither')}


def preference(rows):
    ordered=[]
    for v in rows:
        obs=[path[0] for path in v['paths'].values()]
        ordered.append(dict(seed=v['seed'],**{k:sum(i[k] for i in obs)
                   for k in ('first','earliest','brief','actually_brief')}))
    def against(key):
        dif=[r['first']-r[key] for r in ordered]
        return dict(wins=sum(x>0 for x in dif),ties=dif.count(0),losses=sum(x<0 for x in dif))
    return dict(all_four=sum(q['first']==4 for q in ordered),earliest=against('earliest'),
                brief=against('brief'),counts=ordered)


def natural(rows,k):
    paths=[v['paths'][k] for v in rows]
    pairs=[p[0]['cut'] for p in paths if p[0]['expanded']]
    second=[p[0] for p in paths]
    third=[p[1] for p in paths]
    def phase(obs):
        return dict(received=sum(v['e']==1 for v in obs),
                    picked_new=sum(v['novel'] for v in obs),
                    echo=sum(v['echo'] for v in obs),
                    from_outside=sum(v['e']!=1 and v['result']==1 for v in obs),
                    from_outside_max=sum(v['e']!=1 and v['result']==1 and v['best'] for v in obs),
                    maxed=sum(v['best'] for v in obs))
    return dict(origin=len(pairs),born=sum(v['echo'] for v in second),
                twice=sum(x['echo'] and y['echo'] for x,y in paths),later=sum(v['echo'] for v in third),
                any=sum(x['echo'] or y['echo'] for x,y in paths),
                probe_new=sum(v['probe'][k]['novel'] for v in rows),
                probe_echo=sum(v['probe'][k]['echo'] for v in rows),
                probe_first_echo=sum(v['probe']['first_echo'][k] for v in rows),
                second=phase(second),third=phase(third),second_cut=compared(pairs),
                third_cut=compared([p[1]['cut'] for p in paths if p[1]['expanded']]),
                repeats=compared([v['repeat'] for v in second]))


def summarize(rows):
    results={k:natural(rows,k) for k in w.BRANCHES}
    base={k:dict(Counter(p['seed'] for p in rows if p['paths'][k][0]['echo'])) for k in 'KDSB'}
    mechanical={k:{name:sum(ref.simulate(p['seed'],k,name)[1]['echo'] for p in rows)
                   for name in ('first','earliest','brief')} for k in w.BRANCHES}
    probes=[r['probe'] for r in rows]
    return dict(seeds=len(rows),branches=results,primary_seeds={k:sorted(v) for k,v in base.items()},
                natural_KD=matched(rows,'K','D',lambda r,k:r['paths'][k][0]['echo']),
                forced_KD=matched(rows,'K','D',lambda r,k:r['probe'][k]['echo']),
                forced_removed=compared([p['without'] for p in probes]),
                forced_first=sum(p['first'] for p in probes),
                forced_original_peak=sum(p['peak_if_removed'] for p in probes),
                preference=preference(rows),mechanical=mechanical)


def count(upto=2):
    require(upto in (1,2),'unknown batch')
    h={}
    independent={}
    maps=[]
    verified={}
    for a in range(1,upto+1):
        group=pages.replay(a)
        verified[a]=verify.audit(a,group)
        altrows=alt.parse(a)
        require(set(altrows)==set(group),'different census')
        for key,r in group.items():
            q=altrows[key]
            a0=w.action(r)
            require(q['word']==r['info']['end'] and q['seq']==r['info']['seq']
                    and q['value']==r['answer']['score'] and
                    (None if q['addr'] is None else divmod(q['addr'],7))==a0,'reader disagrees')
        independent.update(altrows)
        h.update(group)
        maps+=circuits.group(a,group)
        std=m.results(group,a)['totals']
        for k,values in alt.summarize(altrows)['events'].items():
            require(all(v==std[k][l] for l,v in values.items()),'per-group disagreement')
    alt_summary=alt.summarize(independent)
    times=[clock(h,b) for b in range(1,18*upto+1)]
    primary=summarize(times)
    for k,values in alt_summary['events'].items():
        require(all(v==primary['branches'][k][l] for l,v in values.items()),'summary mismatch')
    cases=[r for r in h.values() if r['answer']['score']<max(r['view']['dust'])]
    misses=[dict(id=r['case']['id'],word=r['info']['end'],landing=r['answer']['parts'],
                 value=r['answer']['score'],max=max(r['view']['dust'])) for r in cases]
    ordered=sorted(misses,key=lambda x:x['id'])
    require(alt_summary['overall']['maxed']+len(ordered)==len(h),'unexplained visits')
    return dict(checked=verified,all=m.describe(h),reference=ref.summary(h),counts=primary,
                double_check=alt_summary,rows=times,misses=ordered,maps=maps,
                loops=circuits.summarize(maps))
