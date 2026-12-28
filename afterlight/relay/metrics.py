"""One initial action creates paired descendants. Count clocks, not repeated votes."""
from collections import Counter
from . import world as w
from .. import world as core,metrics as actual,reference
from ..surface import require


def event(rec,k):
    c=rec['case']
    return actual.row(c['seed'],c['incident'],w.action(rec),k)


def collect(h,b,k):
    require(k in ('K','D'),'wrong physics')
    keep,moved=('K','P') if k=='K' else ('D','Q')
    first=h[w.key(1,b,'O')]
    a=event(first,k)
    require(a['e']==1 and first['case']['incident']==1,'intervention missing')
    after={}
    for t in (keep,moved):
        r=h[w.key(2,b,t)]
        y=h[w.key(3,b,t)]
        mid=event(r,k)
        end=event(y,k)
        require(a['result']==mid['e'] and mid['result']==end['e'],'actual contact broken')
        if a['best'] and mid['best']:
            require(a['echo']==(mid['e']==1) and (mid['e']!=1 or mid['echo']==(end['e']==1)),
                    'unexpected maximum')
        top=reference.choices(r['view'])['first']
        mech=actual.row(b,mid['e'],core.steps(b,2)[top],k)
        after[t]=dict(id=r['case']['id'],child=y['case']['id'],first=top,
            peak=mid['best'],t=r['answer']['parts'][0] if w.action(r) else None,
            value=r['answer']['score'],input=mid['e'],output=end['e'],
            used=mid['novel'],echo=mid['echo'],twice=a['echo'] and mid['echo'],
            first_would_repeat=a['echo'] and mech['echo'],third_new=end['novel'],last=end['echo'])
    x,y=after[keep],after[moved]
    require(x['input']==y['input'] and x['first']!=y['first'],'not paired')
    return dict(seed=b,branch=k,root=first['case']['id'],root_echo=a['echo'],
                root_out=a['result'],keep=x,rotate=y,same_score=x['value']==y['value'],
                both_first=all(z['t']==z['first'] for z in (x,y)),
                same_landing=x['t'] is not None and x['t']==y['t'],
                same_effect=x['output']==y['output'])


def mechanical(b,k,t):
    first=core.sky(b,2,1)
    top=reference.choices(first)['first']
    a=actual.row(b,1,core.steps(b,2)[top],k)
    second=w.panel(b,2,a['result'],t)
    x=core.steps(b,2)[reference.choices(second)['first']]
    return a['echo'] and actual.row(b,a['result'],x,k)['echo']


def pairs(group,measure='twice'):
    def outcomes(r):
        x,y=(r[t][measure] for t in ('keep','rotate'))
        return 'both' if x and y else 'keep' if x else 'rotate' if y else 'neither'
    count=Counter(map(outcomes,group))
    return {k:count[k] for k in ('both','keep','rotate','neither')}


def compare(group):
    return dict(n=len(group),twice=pairs(group),predicted=pairs(group,'first_would_repeat'),
        same_score=sum(r['same_score'] for r in group),
        peak_both=sum(r['keep']['peak'] and r['rotate']['peak'] for r in group),
        same_landing=sum(r['same_landing'] for r in group),
        follow_both=sum(r['both_first'] for r in group),
        different_outputs=sum(not r['same_effect'] for r in group),
        equal_score_different_outputs=sum(r['same_score'] and not r['same_effect'] for r in group),
        equal_peak_different_outputs=sum(r['keep']['peak'] and r['rotate']['peak']
                                         and not r['same_effect'] for r in group),
        arrival_without_echo=sum(v['output']==1 and not v['twice'] for r in group
                                 for v in (r['keep'],r['rotate'])))


def results(h):
    rows=[collect(h,b,k) for b in w.SEEDS for k in 'KD']
    can=[r for r in rows if r['root_echo']]
    require(len({r['seed'] for r in can})==len(can),'not disjoint')
    outcome=pairs(can)
    arms={k:dict(all=compare([r for r in rows if r['branch']==k]),
                 eligible=compare([r for r in can if r['branch']==k]),
                 from_first={t:sum(mechanical(b,k,t) for b in w.SEEDS)
                             for t in ('KP' if k=='K' else 'DQ')}) for k in 'KD'}
    return dict(arms=arms,eligible=compare(can),prediction=bool(can) and
                outcome['keep']>outcome['rotate'],rows=rows)
