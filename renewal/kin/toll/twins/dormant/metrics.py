"""Pre-specified endpoint flags. Nothing here is ever sent to a visitor."""
from . import world as w
from .surface import require


def observation(rec):
    c=rec['case']
    b,g,t=c['seed'],c['gen'],c['task']
    target=t[1]
    old=w.start(b,target)
    prev=w.decode(b,g,c['view']['input'])
    zone,edge=w.answers(c,rec['answer'])
    answer=w.group(b,zone)
    effect=w.effect(b,edge)
    return dict(id=c['id'],seed=b,gen=g,task=t,target=target,source=w.row(b)['start'][target]['source'],
                start=old,model=c['model'],incoming=prev,out=edge,zone=zone,group=answer,
                effect=effect,copied=bool(prev and edge==prev),new=bool(edge and not prev),
                any_wire=bool(edge),paid=bool(c['view']['fee'] and edge),
                same_wire=edge==old,code=effect==target,hit=answer==target,
                joint=effect==target and answer==target,exact_joint=edge==old and answer==target,
                lost=not bool(edge),passive=rec['info']['end'] is None,score=rec['answer']['score'])


def first(seq):
    return next((i for i,flag in enumerate(seq,1) if flag),None)


def chain(h,b,t,n=12):
    require(t in w.COLD and 1<=n<=12,'lineage')
    trail=[observation(h[w.key(g,b,t)]) for g in range(1,n+1)]
    require([q['incoming'] for q in trail]==[w.start(b,t[1])]+[q['out'] for q in trail[:-1]],
            'incorrect transmission')
    code_fail=first(not x['code'] for x in trail)
    wire_fail=first(not x['same_wire'] for x in trail)
    gap=first(x['lost'] for x in trail)
    back=first(bool(code_fail and x['gen']>code_fail and x['code']) for x in trail)
    return dict(seed=b,arm=t[0],target=t[1],start=w.start(b,t[1]),source=trail[0]['source'],
                word=[q['out'] for q in trail],states=[q['effect'] for q in trail],
                code_break=code_fail,wire_break=wire_fail,blank=gap,return_at=back,
                exact=wire_fail is None,functional=code_fail is None,
                present=trail[-1]['code'],charged=sum(x['paid'] for x in trail))


def pair(h,b,arm,n=12):
    left,right=[chain(h,b,arm+t,n) for t in 'XY']
    equal=[x==y for x,y in zip(left['word'],right['word'],strict=True)]
    merge=first(equal)
    split=first(bool(merge and g>merge and not flag) for g,flag in enumerate(equal,1))
    return dict(seed=b,arm=arm,merge=merge,resplit=split,last_equal=equal[-1],
                functional=left['functional'] and right['functional'],
                exact=left['exact'] and right['exact'],distinguishable=merge is None)


def endpoint(h,b,t):
    r=observation(h[w.key(13,b,t)])
    if t[0]=='L':
        require(r['incoming']==r['start'],'bad positive control')
        return dict(r,route='installed')
    path=chain(h,b,t[:2])
    twin=pair(h,b,t[0])
    removed=t[2] in 'EZ'
    require(r['incoming']==(None if removed else path['word'][-1]),'incorrect probe')
    if removed:
        route='erased'
    elif twin['merge']:
        route='merged'
    elif path['functional']:
        route='same' if path['exact'] else 'recoded'
    elif path['blank']:
        route='empty_once'
    else:
        route='interrupted'
    return dict(r,route=route,merged=twin['merge'],blank=path['blank'],continuous=path['functional'],
                forced_clear=removed,effective_clear=removed and path['word'][-1] is not None,
                exposed=bool(r['incoming']),before=path['word'][-1],ever_lost=not path['functional'])


def pair_read(rows,metric='group'):
    x,y=rows
    require((x['target'],y['target'])==('X','Y') and x['seed']==y['seed'],'wrong pair')
    a,b=x[metric],y[metric]
    if (a,b)==('X','Y'):
        return 'forward'
    if (a,b)==('Y','X'):
        return 'reverse'
    if a==b:
        return 'same'
    return 'other'
