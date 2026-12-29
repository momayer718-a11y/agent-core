"""Open-loop replays with the same daily material but a fixed relabeling of sites."""
from collections import Counter
from channels import frames,read,table,film,Trace,measure,wet,pack,loop
from material import PERMS,move,retained,add,sign,facts

FIELDS = ('id map fixed exit scanned total wet action equal offsite prefix length steady '
          'wet_cycle usage diff')
SUMMARY = 'id mode filter n gain loss hit miss'
LIMIT = 200000


def replay(f,base,dose,route,mode):
    b = f.rig
    natural = facts(measure(base,f.rescue))[0]
    altered = [move(x,route) for x in dose]
    common = int(altered==dose)
    h = f.broken
    pos = 0
    same = mask = action = total = 1
    somewhere = 0
    seen,states,word = {},[],''
    while (h,pos) not in seen:
        if len(seen)==LIMIT:
            return (common,'limit',len(seen))+('.',)*11
        seen[h,pos] = len(word)
        states.append(h)
        target = base.states[pos]
        same &= h==target
        total &= sum(h)==sum(target)
        mask &= wet(h)==wet(target)
        m = b.choose(h)
        action &= m==base.moves[pos]
        word += m
        u = altered[pos]
        somewhere |= any(d and not v for d,v in zip(u,h))
        if mode=='input':
            h = b.step(h,m,u)
        else:
            h = add(b.step(h,m),u)
            if max(h)>b.cap:
                return (common,'cap',len(seen))+('.',)*11
        pos = pos+1 if pos+1<len(base.states) else base.start
    tr = Trace(tuple(states),word,seen[h,pos])
    result = measure(tr,f.rescue)
    if common:
        assert same and word==base.moves and tr==base
    return (common,'closed',len(seen),total,mask,action,same,somewhere,
            tr.start,len(loop(tr)),result.steady,result.wet,result.use,
            sign(natural,facts(result)[0]))


def experiments(f,mode):
    b = f.rig
    tr = b.run(f.broken,film)
    if mode=='input':
        tape = [film(h) for h in tr.states]
    else:
        tape = [retained(b,h,w)[2] for h,w in zip(tr.states,tr.moves)]
    for i,p in enumerate(PERMS):
        yield (f.n,pack(p),*replay(f,tr,tape,p,mode))


def group(row):
    if row['map']=='012345':
        yield 'identity'
        return
    if row['fixed']:
        yield 'unchanged'
        return
    if row['exit']!='closed':
        yield row['exit']
        return
    yield 'distinct'
    if not row['equal']:
        yield 'different_state'
    if not row['offsite']:
        yield 'wet_receivers'
    if row['total']:
        yield 'total'
        if row['wet']:
            yield 'total_wet'
            if row['action']:
                yield 'total_wet_action'


def tables():
    selected = {int(e['id']) for e in read('return.tsv') if e['main']=='1' or e['id']=='37920'}
    rows = {'input':[],'kept':[]}
    summary = []
    for f in frames():
        if f.n not in selected:
            continue
        for mode in rows:
            bins = {k:Counter() for k in ('identity','unchanged','cap','limit','distinct',
                                          'different_state','wet_receivers','total','total_wet',
                                          'total_wet_action')}
            for r in experiments(f,mode):
                rows[mode].append(r)
                view = dict(zip(FIELDS.split(),r,strict=True))
                for key in group(view):
                    bins[key][view['diff']] += 1
            for label,counts in bins.items():
                summary.append((f.n,mode,label,counts.total(),*(counts[k] for k in ('gain','loss','hit','miss'))))
    assert len(selected)==41
    assert all(len(x)==41*720 for x in rows.values())
    return {'input.tsv':table(FIELDS,rows['input']),'kept.tsv':table(FIELDS,rows['kept']),
            'replays.tsv':table(SUMMARY,summary)}
