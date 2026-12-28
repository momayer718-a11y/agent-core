"""Compare assignments against the same observations with exchanged histories and equivalent ports."""
from collections import Counter
from itertools import product
from . import metrics as m, world as w, trajectory as tr, baselines as ref
from .surface import require,dump

FLAGS=('hit','code','same_wire','joint','exact_joint')
ALL=('W','E','N','Z','L')


def other(z):
    return {'X':'Y','Y':'X'}[z]


def peer(b,z):
    edges=[e for e,code in w.row(b)['code'].items() if code==z and e!=w.start(b,z)]
    require(len(edges)==1,'there must be exactly two equivalent edges')
    return edges[0]


def flags(b,z,zone,edge,alternate=False):
    good=zone==w.row(b)['zones'][z]
    coding=w.effect(b,edge)==z
    exact=edge==(peer(b,z) if alternate else w.start(b,z))
    return dict(hit=good,code=coding,same_wire=exact,joint=good and coding,exact_joint=good and exact)


def trail(h,b,t):
    z=t[1]
    attempts=[]
    for g in range(1,13):
        rec=h[w.key(g,b,t)]
        for n,a in enumerate(rec['tests']+[rec['answer']]):
            if not a['picks']:
                continue
            zone,edge=w.answers(rec['case'],a)
            attempts.append(dict(gen=g,final=n==len(rec['tests']),**flags(b,z,zone,edge)))
    def find(k,final):
        places=sorted(set(r['gen'] for r in attempts if r[k] and (not final or r['final'])))
        return dict(first=min(places,default=None),last=max(places,default=None),
                    absent=not places,last_gap=12-max(places,default=0),generations=len(places))
    return {k:dict(full=find(k,False),end=find(k,True)) for k in FLAGS}


def endpoint(h,b,t):
    value=m.endpoint(h,b,t)
    k=value['id']
    seen=tr.observation(h[k])
    require(all(seen[field]==value[field] for field in m.observation(h[k])),'terminal mismatch')
    q={**seen,**value}
    z=t[1]
    positive=t[0]=='L'
    q.update(mode='L' if positive else t[-1],arm=None if positive else t[0],
             real=bool(q['source']),earlier=w.rename(b,13,w.start(b,z))<w.rename(b,13,peer(b,z)),
             alt=peer(b,z),past=None if positive else trail(h,b,t[:2]))
    q['alt_joint']=q['joint'] and not q['exact_joint']
    require(q['alt_joint']==bool(q['hit'] and q['out']==q['alt']),'non-binary endpoint')
    q['first_attempt']=flags(b,z,*(q['first_try'] if q['first_try'] is not None else (q['zone'],q['out'])))
    q['tried']={f:any(flags(b,z,*w.answers(h[k]['case'],p))[f] for p in h[k]['tests']) for f in FLAGS}
    for f in FLAGS:
        require(q[f]==flags(b,z,q['zone'],q['out'])[f],'tag mismatch')
    blank=ref.choice(b,13,q['incoming'],h[k]['view']['points'],0)
    q.update(prediction=blank['pick'],pred_group=q['zone']==blank['zone'],pred_wire=q['out']==blank['wire'])
    require(q['first_rule']==(q['pred_group'] and q['pred_wire']),'prediction mismatch')
    return q


def counts(rows):
    keys=FLAGS+('any_wire','alt_joint','new','copied','copy_only','first_wire',
                'pred_group','pred_wire','first_rule','trial_diff','top','passive')
    return dict(n=len(rows),**{k:sum(int(z[k]) for z in rows) for k in keys})


def read_pairs(rows):
    order={r['id']:r for r in rows}
    pairs=[]
    for x in rows:
        if x['target']!='X':
            continue
        b,t=x['seed'],x['task']
        y=order[w.key(13,b,t[0]+'Y'+t[2:])]
        pair=x,y
        result=dict(seed=b,arm=t[0],mode=x['mode'],left=x['id'],right=y['id'],
                    same_panel=x['incoming']==y['incoming'],same_zone=x['zone']==y['zone'],
                    same_edge=x['out']==y['out'],both_top=x['top'] and y['top'],
                    group=m.pair_read(pair),effect=m.pair_read(pair,'effect'),
                    original_wires=x['same_wire'] and y['same_wire'],
                    joint=x['joint'] and y['joint'],exact_joint=x['exact_joint'] and y['exact_joint'])
        if x['mode']=='W':
            result['both_continuous']=x['continuous'] and y['continuous']
            result['never_merged']=x['merged'] is None
        pairs.append(result)
    return pairs


def groups_of(rows):
    return {mode:[r for r in rows if r['mode']==mode] for mode in ALL}


def compare(rows,p,q,kind='all'):
    require((p,q) in [('W','N'),('E','Z'),('W','E'),('N','Z')],'neither factor isolated')
    require(kind in ('all','different','unchanged'),'subset')
    def entries(mode):
        return {(r['seed'],r['task'][:2]):r for r in rows if r['mode']==mode}
    left,right=entries(p),entries(q)
    require(left.keys()==right.keys() and len(left)==56,'unmatched rows')
    pairs=[]
    for k in left:
        x,y=left[k],right[k]
        same=x['incoming']==y['incoming']
        require(x['target']==y['target'] and x['model']==y['model'],'mismatched controls')
        if (p,q) in [('W','N'),('E','Z')]:
            require(same and kind=='all','two interventions at once')
        if kind=='all' or (kind=='unchanged')==same:
            pairs.append((x,y))
    result={}
    for tag in ('any_wire',*FLAGS,'top'):
        v=Counter()
        n=Counter()
        cells=Counter()
        for x,y in pairs:
            d=int(x[tag])-int(y[tag])
            cells[(x[tag],y[tag])]+=1
            v[x['seed']]+=d
            n[x['seed']]+=1
        diff=sum(v.values())
        loo=[(diff-v[b])/(len(pairs)-n[b]) for b in n if len(pairs)>n[b]]
        result[tag]=dict(n=len(pairs),seeds=len(n),left=sum(x[tag] for x,y in pairs),
                         right=sum(y[tag] for x,y in pairs),diff=diff,
                         both=cells[True,True],only_left=cells[True,False],only_right=cells[False,True],
                         neither=cells[False,False],more=sum(d>0 for d in v.values()),
                         equal=sum(d==0 for d in v.values()),less=sum(d<0 for d in v.values()),
                         loo_min=min(loo,default=None),loo_max=max(loo,default=None),
                         by_seed={str(b):[v[b],n[b]] for b in sorted(n)})
    return result


def mixture(terms):
    # Two choices per whole base, holding each pair of prices together.
    require(len(terms)==14,'swap complete base pairs')
    original=sum(t[0] for t in terms)
    hist=Counter(sum(xs) for xs in product(*terms))
    total=sum(hist.values())
    require(total==2**14,'not all assignments')
    return dict(actual=original,less=sum(n for z,n in hist.items() if z<original),
                equal=hist[original],more=sum(n for z,n in hist.items() if z>original),
                mean=sum(x*y for x,y in hist.items())/total,
                low=min(hist),high=max(hist),hist={str(k):hist[k] for k in sorted(hist)},
                per_base=terms)


def swap(rows,kind,key):
    require(key in FLAGS and kind in ('direction','endpoint'),'swap')
    require(kind=='direction' or key in ('same_wire','exact_joint'),'meaning unchanged')
    terms=[]
    for b in w.SEEDS:
        four=[q for q in rows if q['seed']==b and q['mode']=='E']
        require(len(four)==4 and not any(q['incoming'] for q in four),'not blank')
        old=sum(q[key] for q in four)
        changed=sum(flags(b,other(q['target']) if kind=='direction' else q['target'],
                          q['zone'],q['out'],kind=='endpoint')[key] for q in four)
        terms.append((old,changed))
    return mixture(terms)


def profiles(rows):
    out={}
    for mode,grp in groups_of(rows).items():
        q=dict(all=counts(grp))
        for key in ['real','earlier']+(['exposed','continuous'] if mode!='L' else []):
            for flag in (True,False):
                q[key+'_'+str(int(flag))]=counts([z for z in grp if z[key]==flag])
        if mode!='L':
            for a in 'FP':
                q[a]=counts([z for z in grp if z['arm']==a])
            q['novel']={}
            for f in FLAGS:
                def full(r):
                    return r['past'][f]['full']['absent']
                def done(r):
                    return r['past'][f]['end']['absent']
                q['novel'][f]=dict(absent=sum(full(r) for r in grp),fresh=sum(full(r) and r[f] for r in grp),
                                   no_end=sum(done(r) for r in grp),first_end=sum(done(r) and r[f] for r in grp))
        out[mode]=q
    return out


def compute(h):
    require(len(h)==924,'complete study required')
    rows=[endpoint(h,b,t) for b in w.SEEDS for t in w.HOT]
    pairs=read_pairs(rows)
    require(len(pairs)==126 and len(rows)==252,'pair count')
    contrasts={}
    for p,q in ('WN','EZ','WE','NZ'):
        for subset in (['all','different','unchanged'] if q=='E' or p=='N' else ['all']):
            contrasts[p+q+'_'+subset]=compare(rows,p,q,subset)
    nulls={kind+'_'+flag:swap(rows,kind,flag) for kind,fields in
           [('direction',FLAGS),('endpoint',['same_wire','exact_joint'])] for flag in fields}
    return dict(rows=rows,pairs=pairs,profiles=profiles(rows),contrasts=contrasts,exchanges=nulls)


if __name__=='__main__':
    print(dump(compute(tr.collect(13,True))))
