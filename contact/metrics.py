"""Read-only measurements for contact. No calls to model or dispatch interfaces."""
from collections import Counter
from contextlib import closing
from itertools import combinations
from math import comb
import json
from pathlib import Path
import sys

from . import host, world
from .world import ISLES, PLATES, THRESHOLD
from .port import valid


def ratio(n, d):
    return round(n/d, 6) if d else None


def exact_total(rows):
    """Total of active minus equal-size random subsets in quarter points."""
    null = Counter({0: 1})
    observed = 0
    denominator = 1
    differences = []
    for active, utilities in rows:
        k = len(active)
        v = list(utilities)
        valid(len(v) == 4 and set(active).issubset(PLATES), 'four comparable devices')
        def delta(sub):
            return 4*sum(v[j] for j in sub) - k*sum(v)
        differences.append(delta(active))
        observed += differences[-1]
        island = Counter(delta(sub) for sub in combinations(PLATES,k))
        denominator *= comb(4,k)
        next_null = Counter()
        for old, n in null.items():
            for x, m in island.items():
                next_null[old+x] += n*m
        null = next_null
    valid(null.total() == denominator, 'permutation count')
    valid(sum(s*n for s,n in null.items()) == 0, 'null not centered')
    upper = sum(n for s,n in null.items() if s >= observed)
    return dict(excess=observed/4, differences=[x/4 for x in differences],
                positive=sum(x > 0 for x in differences),negative=sum(x < 0 for x in differences),
                ties=differences.count(0), numerator=upper, denominator=denominator,
                right_tail=upper/denominator)


def load_run(base):
    old,data,receipts=host.audit(base)
    valid(json.loads((base/'private/receipts.json').read_text())==[list(x) for x in receipts],
          'final roster does not match replay')
    records={}
    with closing(host.connect(base)) as db:
        rows=db.execute('SELECT token,stage,role,isle,plate,model,panel,target,state FROM seats')
        for k,stage,role,i,j,m,panel,target,state in rows:
            key=role,i,j
            v,t,s=map(json.loads,(panel,target,state))
            a=data[key]
            act=set(a['picked'])
            hits=len(act.intersection(t))
            shot=set(v['slot'] or [])
            curves=[json.loads(q[0])[0] for q in db.execute(
                'SELECT argv FROM events WHERE token=? ORDER BY id',(k,))]
            records[key]=dict(key=key,phase=stage,owner=m,choice=a['method'],hits=hits,
                              score=world.utility(a,t),paid=a['fee'],manual=v['fee'],
                              sample=len(s['felt']),looked=int(s['looked']),slot=int(bool(shot)),
                              pressed=int(a['method'] in ('use','flip')),used=int(bool(act)),
                              same=int(bool(shot) and shot==act),
                              opposite=int(bool(shot) and bool(act) and shot.isdisjoint(act)),
                              direct=3*(2*len(shot.intersection(t))-len(shot)),
                              size=len(a['tool']['code']) if a['method']=='wire' else 0,
                              steps=len(curves),target=t,positions=sorted(act))
    return old,data,records


def summarize(records):
    v=list(records)
    z=Counter(r['choice'] for r in v)
    return dict(n=len(v),methods=dict(sorted(z.items())),**{
        k:sum(r[k] for r in v) for k in ('hits','score','paid','sample','slot','looked','pressed',
                                        'same','opposite','direct','steps','used','size')},
        negative=sum(r['score']<0 for r in v), perfect=sum(r['hits']==8 for r in v),
        tried=sum(r['sample']>0 for r in v))


def activation(old,data,i,role='B',source='M',threshold=THRESHOLD):
    if role=='B':
        return world.touch(set(old[i][source]),world.marks(data,i,'A'),threshold)
    valid(role=='C' and source=='M' and threshold==THRESHOLD, 'C uses the actual B actions')
    return set().union(*world.successors(old,data,i).values())


def routed(old,data,records,role='B',source='M',threshold=THRESHOLD):
    rows=[]
    chosen=[]
    dead=[]
    rate=Counter()
    for i in ISLES:
        a=activation(old,data,i,role,source,threshold)
        row=[records[role,i,j] for j in PLATES]
        rows.append((a,[z['score'] for z in row]))
        rate[len(a)]+=1
        chosen.extend(row[j] for j in sorted(a))
        dead.extend(row[j] for j in PLATES if j not in a)
    total=summarize(chosen)
    null=exact_total(rows)
    return dict(selected=[sorted(a) for a,u in rows], counts=dict(sorted(rate.items())),
                contact_types=dict(sorted(Counter(j for a,u in rows for j in a).items())),
                selected_details=total, sleeping_details=summarize(dead),
                expected=total['score']-null['excess'], **null)


def price(old,data,records):
    rows={fee:[] for fee in (0,4)}
    intact=Counter()
    pairs=Counter()
    difference=[]
    for i in ISLES:
        changes=0
        for j in PLATES:
            keys=sorted([(g,i,j) for g in 'AD'],key=lambda key:records[key]['manual'])
            low,high=[records[key] for key in keys]
            valid(low['owner']==high['owner'] and low['target']==high['target'], 'price twin')
            pairs[(low['choice'],high['choice'])]+=1
            changes+=int(high['choice']=='wire')-int(low['choice']=='wire')
            for key in keys:
                item=records[key]
                fee=item['manual']
                rows[fee].append(item)
                source=data[key]['tool']
                # Fresh numbering. Always evaluate the maker's original goal here.
                trial=world.order(i,'B')
                lamps=world.table(old,i)
                lands=[lamps[p] for p in trial]
                echoed=world.machine(source,lands) or []
                sites={trial[p-1] for p in echoed}
                hits=len(sites & world.goals(old,i)[j])
                intact[fee,'hits']+=hits
                intact[fee,'full']+=int(hits==8)
                intact[fee,'active']+=int(bool(sites))
                intact[fee,'net']+=3*(2*hits-len(sites))
        difference.append(changes)
    return dict(choices={str(fee):summarize(rows[fee]) for fee in rows},
                twins={a+' to '+b:pairs[a,b] for a,b in sorted(pairs)},
                wire_change=difference,
                renumbered={str(fee):{k:intact[fee,k] for k in ('hits','full','active','net')}
                            for fee in rows})


def ablate(old,data,records):
    report={}
    for section in ('all','awakened','otherwise'):
        idx=[i for i in ISLES if section=='all' or bool(world.original(old,data,i))==(section=='awakened')]
        outcomes={g:[records[g,i,world.focal(old,data,i)] for i in idx] for g in 'BNSR'}
        report[section]={g:summarize(outcomes[g]) for g in outcomes}
        for g in 'NSR':
            ds=[a['score']-b['score'] for a,b in zip(outcomes['B'],outcomes[g],strict=True)]
            report[section]['B-'+g]={'delta':ds,'positive':sum(x>0 for x in ds),
                                     'negative':sum(x<0 for x in ds),'tie':ds.count(0)}
    return report


def lineage(old,data,records):
    rows=[]
    for i in ISLES:
        b=world.original(old,data,i)
        c=activation(old,data,i,'C')
        marks=world.marks(data,i,'D')
        cold=set()
        trans=[]
        for j in sorted(b):
            rec=records['B',i,j]
            v,_=world.setup(old,data,('B',i,j))
            positions={world.order(i,'B')[x-1] for x in v['slot'] or []}
            passed=world.touch(positions,marks)
            cold.update(passed)
            trans.append(dict(plate=j,action=rec['choice'],gain=rec['score'],
                         direct=rec['direct'],unchanged_fires=sorted(passed),
                         fires=world.successors(old,data,i)[j]))
        rows.append(dict(island=i+1,first=sorted(b),second=sorted(c),cold=sorted(cold),
                         transitions=trans,opposite=int((i//2)%2),second_net=sum(records['C',i,j]['score'] for j in c),
                         cold_dest_net=sum(records['C',i,j]['score'] for j in cold)))
    return dict(rows=rows, islands_b=sum(bool(z['first']) for z in rows),
                islands_c=sum(bool(z['second']) for z in rows),
                without_b_model=sum(bool(z['cold']) for z in rows),
                same_dest=sum(z['second']==z['cold'] for z in rows if z['first']),
                gain_dest=sum(z['second_net']-z['cold_dest_net'] for z in rows))


def report(base):
    h,d,r=load_run(base)
    primary=routed(h,d,r)
    secondary=routed(h,d,r,'C')
    for stage,role,part in [(1,'B',primary),(2,'C',secondary)]:
        valid(set((i,j) for (a,i,j),p in r.items() if p['phase']==stage)
              =={(i,j) for i,row in enumerate(part['selected']) for j in row},role)
    return dict(primary=primary,second=secondary,price=price(h,d,r),ablation=ablate(h,d,r),
                channels={s:routed(h,d,r,'B',s) for s in ('T','F','Tf','Ff','Mf','Ts','Fs','Ms')},
                all={k:summarize(v for (g,i,j),v in r.items() if g==k) for k in 'ADBCNSR'},
                succession=lineage(h,d,r),thresholds={t:routed(h,d,r,'B','M',t) for t in range(1,9)})


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),ensure_ascii=False,sort_keys=True,indent=2))
