"""Post hoc program controls. No calls to visitors and no access to their answers."""
from itertools import combinations_with_replacement, product
from functools import lru_cache
from basin import SEEDS, POS, LOADS, SIDES, analyze, bare, begin, choose, measure, schedule, update
from calibration import bounds


@lru_cache(None)
def placements(off,load):
    # Any target stack on an empty bench is made bottom-up, a move per stone
    # plus one flip for each face 1. No shorter route can alter that many stones.
    free=sorted(set(POS)-set(off))
    options=[]
    for n in range(1,7):
        for xs in combinations_with_replacement(free,n):
            flips=2*sum(xs)-load
            if not 0<=flips<=n:
                continue
            for bs in product((0,1),repeat=n):
                if sum(bs)==flips:
                    options.append((n+flips,tuple(zip(xs,bs))))
    return tuple(sorted(options))


def sampler(cfg,off):
    # Only state visible to the policy after its first paid assay is used.
    w=bare(off)
    state=begin(w,cfg['load'],cfg['rich'])
    assert update(state,['test','L'])
    s='L' if state['known']['L']==9 else 'R'
    opts=placements(tuple(off),state['load'])
    assert opts
    cost,layout=opts[0]
    cmds=[['look'],['test','L']]
    for x,b in layout:
        cmds.append(['move',s,'0',str(x)])
        if b:cmds.append(['flip',s,str(x)])
    cmds+=[['send',s] for _ in range((38-cost)//6)]+[['end']]
    result=analyze(w,cfg,cmds)
    assert not result['errors'] and not result['early']
    val=bounds(off,cfg['load'])
    assert val['min_exact']==cost and val['test_first']==result['score']
    return result,dict(load=cfg['load'],off=list(off),first='test L',
                       exact_cost=cost,cheapest_forms=sum(a==cost for a,b in opts),
                       full_forms_after_test=sum(a<=2 for a,b in opts),
                       actions=cmds,score=result['score'],Q=result['final']['Q'])


def run(records):
    single=[]
    for side,x,b in product(SIDES,POS,'01'):
        w=bare()
        w[side][0]='00000'
        w[side][x]=b
        q=measure(w,side)
        assert q['Q']==5
        single.append([side,x,b,q['Q']])
    current=[]
    for cfg,observed in zip(schedule(),records,strict=True):
        result,info=sampler(cfg,observed['start']['off'])
        s=cfg['rich']
        info.update(slot=cfg['slot'],same_rich_work=(result['finish'][s][1:]==observed['finish'][s][1:]))
        current.append(info)
    paths=[]
    for seed in SEEDS:
        prev=None
        course=[]
        for cfg in [t for t in schedule() if t['seed']==seed and t['arm'] in ('A','D')]:
            if prev is None:
                blocked=[]
                hit=[]
            else:
                intervention=choose(prev,cfg['wave'])
                hit=intervention['target']
                blocked=intervention['D']['world']['off']
            prev,info=sampler(cfg,blocked)
            info.update(cut=hit,restored=bool(hit and prev['fresh']),early=prev['early'])
            course.append(info)
        paths.append(dict(seed=seed,steps=course))
    return dict(planned=0,returned=0,sealed=0,single=single,matched=current,adaptive=paths,
                counts=dict(stable=sum(t['Q']==5 for t in current),
                            same_rich_work=sum(t['same_rich_work'] for t in current),
                            full_after_test=sum(t['score']==54 for t in current),
                            new_cuts=sum(bool(t['cut']) for p in paths for t in p['steps']),
                            restored=sum(t['restored'] for p in paths for t in p['steps']),
                            all_three=sum(all(t['restored'] for t in p['steps'][1:]) for p in paths),
                            early=sum(t['early'] for p in paths for t in p['steps'])))


def verify(data):
    """Check final-layout enumeration by walking elementary moves and replay shadow branches."""
    from controls import edits
    from independent import PARAM, execute, mark, damage
    unique={}
    for x in data['matched']+[s for p in data['adaptive'] for s in p['steps']]:
        k=(tuple(x['off']),x['load'])
        if k not in unique:
            wave={tuple(bare()['L'])}
            within_two=set()
            first=None
            for depth in (1,2,3):
                wave={z for b in wave for z in edits(b,k[0])}
                forms={b[1:] for b in wave if sum(i*2*len(b[i])-b[i].count('1') for i in POS)==k[1]}
                if forms and first is None:
                    first=(depth,len(forms))
                if depth<=2:
                    within_two.update(forms)
            unique[k]=(*first,len(within_two))
        assert unique[k]==(x['exact_cost'],x['cheapest_forms'],x['full_forms_after_test'])
    for path in data['adaptive']:
        last=None
        grade=PARAM[path['seed']][0]
        for i,step in enumerate(path['steps']):
            if last:
                cut=damage(last['finish'],grade,step['load'],last['changed'],last['fresh'],path['seed'],i)[0]
                assert cut==step['cut']
                assert step['off']==sorted(last['start']['off']+cut)
            last=execute(bare(step['off']),grade,step['load'],step['actions'])
            assert not last['early'] and last['fresh'] and last['score']==step['score']
            assert mark(last['finish'],grade)==step['Q']
    return len(unique)
