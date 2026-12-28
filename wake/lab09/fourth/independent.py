"""Secondary check from visible operations, scalar truth tables and locked cuts."""
from calibration import reference
from device import require


def apply(board, args):
    after = dict(board,wires=dict(board['wires']))
    for action in args[2:]:
        k = action[0]
        if action[1:] == '-':
            after['wires'].pop(k,None)
        else:
            after['wires'][k] = action[1:]
    return after


def qualified(word, unseen):
    strong=0
    for shift in range(6):
        valid=[v for v in unseen if not v & (1<<shift) and v+(1<<shift) in unseen]
        count=sum((word>>v & 1)!=(word>>(v+(1<<shift)) & 1) for v in valid)
        strong+=count>=3
    return strong>=2


def check(moves, seats, locks, cal, counts):
    totals = dict(destroyed=0, first_rebuild=0, end_rebuild=0, full_use=0, single_use=0)
    last = {}
    for i,r in enumerate(moves,1):
        row = seats[i]
        s,g,a = str(row['seed']),row['stage'],row['arm']
        design = cal['seeds'][s]
        inputs = design['batches'][g]['rows']
        goal = design['batches'][g]['goal']
        if g==0:
            b=dict(missing='',wires={},fault=None)
        else:
            previous,tip,old=last[s]
            event=locks[g][s]
            require(event['before']==previous,'not same parent')
            b=dict(previous,wires=dict(previous['wires']))
            if a in ('S','D'):
                lost=event['selected' if a=='D' else 'sham']
                if lost:
                    b['missing']=''.join(sorted(b['missing']+lost))
                    b['wires']={k:''.join('0' if c==lost else c for c in v)
                                for k,v in previous['wires'].items() if k!=lost}
            if a=='Z': b['wires']={}
            if a=='W': b['fault']=event['selected']
        require(row['start']==b,'start')
        passive=reference(b)
        if a=='D':
            require(qualified(old,design['unseen']),'nontriviality')
            totals['destroyed']+=int(old not in passive.values())
        empty=dict(missing=b['missing'],wires={},fault=None)
        # All observed seats had two accepted deliveries and no refusals.
        require([c[0] for c in r['calls']]==['open','run','end'] and r['errors']==0,'sequence')
        spent=0
        for j,args in enumerate(r['calls'][1:]):
            b=apply(b,args)
            empty=apply(empty,args)
            tap=args[1]
            spent+=len(args)-2
            truth=reference(b)[tap]
            actual=''.join(str(truth>>v & 1) for v in inputs)
            hits=sum(p==q for p,q in zip(actual,goal))
            t=row['trials'][j]
            require(t['board']==b and t['levels']==actual and t['hits']==hits and
                    t['word']==format(truth,'016x') and t['spent']==spent<=5,'trial')
            require(t['qualified']==(qualified(truth,design['unseen']) and hits>=5),'threshold')
            if a=='D' and old not in passive.values() and truth==old:
                totals['first_rebuild' if j==0 else 'end_rebuild']+=1
            if a=='F' and j==0 and truth!=reference(empty)[tap]:
                totals['single_use']+=1
                totals['full_use']+=int(truth==old and hits>=5)
        if a in ('D','A'):
            # Subsequent arms in this same group must still inherit the earlier generation.
            last[s,g]=(b,tap,truth)
        if i%9==3 and g<4:
            for seed in ('113','227','359'):
                last[seed]=last[seed,g]
    d=counts['arms']['D']
    f=counts['arms']['F']['first']
    require(totals==dict(destroyed=d['eligible']-d['starts_intact'],
                       first_rebuild=d['first']['active_rebuild'],end_rebuild=d['last']['active_rebuild'],
                       full_use=f['reuse'],single_use=f['history_required']),'independent totals')
    return totals
