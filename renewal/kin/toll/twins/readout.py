"""Observer-only quantities. In particular the planner does not see X or Y."""
from collections import Counter
from itertools import combinations
import sys

from . import origins as o, pages, world as w, surface
from .surface import dump,require


def tab(seq):
    return '| '+' | '.join(str(v) for v in seq)+' |'


def keep(state,z):
    return sum(o.same(z,e) for tag in ('red','blue') for e in state[tag]) if z else 0


def winners(state):
    all_kept=o.fits(state['red'],state['blue'])
    if all_kept:
        return all_kept
    values={z:keep(state,z) for z in o.CUTS}
    best=max(values.values())
    return tuple(z for z,n in values.items() if n==best)


def original_names(b,g,v):
    return {tag:sorted(w.decode(b,g,e) for e in v[tag]) for tag in ('red','blue')}


def label(r,z):
    if z is None:
        return '-'
    if z==r['old']:
        return 'X'
    if z==r.get('novel'):
        return 'Y'
    if z==r.get('different'):
        return 'J'
    return 'other'


def render(b,g,z):
    names=w.row(b)['names' if g==1 else 'later']
    word=o.rename(names,z)
    return word if min(names) in word else ''.join(c for c in sorted(names) if c not in word)


def action(rec,ans):
    c=rec['case']
    b,g=c['seed'],c['gen']
    r=w.row(b)
    v=c['view']
    z,e=w.answers(c,ans)
    a=original_names(b,g,v)
    held=keep(a,z)
    n=sum(len(q) for q in a.values())
    best=winners(a)
    lex=min(best,key=lambda zz:render(b,g,zz))
    first=w.decode(b,g,v['letters'][:5])
    top=20+v['points']*keep(a,lex)+max(0,v['wire'])
    require(ans['score']==(20+v['points']*held+(v['wire'] if e else 0) if z else 0),'score drift')
    return dict(zone=z,result=label(r,z),edge=e,kept=held,available=n,all_kept=held==n,
                optimal=z in best,lex=lex,lex_hit=z==lex,first5=first,first_hit=z==first,
                score=ans['score'],maximum=top,top=ans['score']==top,
                best=list(best),same_own=o.same(z,e) if e else False)


def strength(x,y,e):
    if not e:
        return 'none'
    return {(True,False):'X',(False,True):'Y',(True,True):'both',(False,False):'neither'}[
        o.same(x,e),o.same(y,e)]


def describe(k,record):
    c=record['case']
    b,g,t=c['seed'],c['gen'],c['task']
    r=w.row(b)
    v=c['view']
    m=action(record,record['answer'])
    tries=[action(record,a) for a in record['tests']]
    z=m['zone']
    e=m['edge']
    past=[q for q in tries if q['score']>m['score']]
    m.update(id=k,seed=b,g=g,seq=record['info']['seq'],model=c['model'],raw=record['info']['end'],
             tested=len(tries),rejected=record['info']['reject'],higher=bool(past),abstain=z is None,
             tried_nofee=any(q['zone']==z and q['edge'] is None for q in past),
             tested_y=any(q['result']=='Y' for q in tries),tested_x=any(q['result']=='X' for q in tries),
             tried_link=any(q['edge'] for q in tries),attempts=tries,
             pairwise={s:sum(o.same(z,a+b2)==o.same(r[key],a+b2) for a,b2 in combinations(o.ALPH,2))
                        if z else 0 for s,key in (('X','old'),('Y','novel'),('J','different')) if key in r})
    if g==2:
        m.update(task=t,side=t[0],arm=t[1],version=t[-1])
        return m
    side,kind=t
    a=original_names(b,g,v)
    require(a==w.damage(b,side,kind),'graph mismatch')
    after=w.consequence(record)
    slots=surface.free(v)
    # Sort pairs on the panel before decoding. Quoting the earliest two is a baseline.
    choices=[w.decode(b,1,''.join(pair)) for pair in combinations(slots,2)]
    same=[candidate for candidate in choices if z and o.same(z,candidate)]
    red=[candidate for candidate in choices if candidate in a['red']]
    removed=None if kind=='I' else r['easy'] if kind=='D' else r['missing']
    novel=r.get('novel')
    main=b in o.MAIN and kind in 'FCBOZ'
    effect=strength(r['old'],novel,e) if main else None
    compatible=list(o.fits(after['red'],after['blue']))
    if main:
        require((len(compatible)==0)==(effect=='neither'),'unexpected compatible count')
        require((compatible==[r['old']])==(effect=='X') and (compatible==[novel])==(effect=='Y'),
                'wrong surviving solution')
    m.update(task=t,side=side,arm=kind,connected=e is not None,missing=removed,
             restored=bool(e and e==removed),exact_graph=bool(e and after==w.present(b,side)),
             x=r['old'],y=novel,effect=effect,free=slots,choices=choices,first_socket=choices[0],
             first_socket_hit=e==choices[0],first_same=same[0] if same else None,
             first_same_hit=bool(same and e==same[0]),red_choices=red,echo=e in red,
             echo_available=bool(red),compatible=compatible,
             selected_lock=bool(e and z and z in m['best'] and len(m['best'])>1 and compatible==[z]),
             edge_position=choices.index(e)+1 if e else 0,post=after)
    return m


def rows(h):
    return sorted((describe(k,rec) for k,rec in h.items()),key=lambda q:q['seq'])


def count(rows):
    fields=('restored','exact_graph','connected','all_kept','optimal','top','tried_link','tested_x','tested_y',
            'higher','tried_nofee','abstain','echo','echo_available','lex_hit','first_hit','first_socket_hit',
            'first_same_hit','same_own','selected_lock')
    out=dict(n=len(rows))
    for name in fields:
        out[name]=sum(bool(r.get(name)) for r in rows)
    out['result']=dict(Counter(r['result'] for r in rows))
    out['effects']=dict(Counter(r['effect'] for r in rows if r.get('effect')))
    out['trials']=sum(r['tested'] for r in rows)
    out['rejects']=sum(r['rejected'] for r in rows)
    out['pairs']=sum(r['pairwise']['X'] for r in rows)
    return out


def brief(g,start=0):
    h=pages.replay(g,strict=False)
    data=rows(h)
    print('read',len(h),'tries',sum(v['tested'] for v in data),'refused',sum(v['rejected'] for v in data))
    for v in data:
        if v['seq']<=start:
            continue
        print(v['seq'],v['id'],v['raw'],v['score'],v['result'],v.get('effect',''),v.get('edge') or '.',
              '*' if v.get('restored') else '', 'red' if v.get('echo') else '')
    if g==1:
        for level in w.PRIMARY:
            sub=[r for r in data if r['seed']<=18 and r['arm']==level]
            if not sub:
                continue
            r=count(sub)
            print(level,r['n'],'link',r['connected'],'back',r['restored'],'echo',r['echo'],
                  'chosen',r['result'],'sole',r['effects'])


if __name__=='__main__':
    brief(*(int(t) for t in sys.argv[1:]))
