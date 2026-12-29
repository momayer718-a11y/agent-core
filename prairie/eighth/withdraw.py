"""Check the fresh sample independently, using absolute expiry dates and a light-first scan."""
from collections import Counter
from proof import get_tables, rows


def records(road,life):
    all_runs=[]
    for s in range(144):
        z=s
        end=[0]*6
        cells=set()
        run=[]
        for t in range(78):
            cells.add(z//4)
            run.append((z,tuple(end)))
            z,i=road[z]
            if i>=0:
                end[i]=t+1+life
        assert z in {r[0] for r in run}
        all_runs.append((cells,run))
    return all_runs


def eligible(tables,life):
    owners=records(tables[0],life)
    wet=[[] for i in range(78)]
    for a,(_,run) in enumerate(owners):
        scanned=set()
        for t,(z,q) in enumerate(run):
            x=t%6
            if q[x]>t:
                wet[t].append((a,x not in scanned))
                scanned.add(x)
    for b,(path,run) in enumerate(records(tables[1],life)):
        picked=set()
        for t,(z,q) in enumerate(run):
            x=t%6
            if z//4!=(x+3)%6:
                continue
            if q[x]>t:
                break  # anything later is no longer the first kick
            for a,novel in wet[t]:
                if a in picked:
                    continue
                picked.add(a)
                if not novel or x in path or (x+1)%6 in path:
                    continue
                before,u=owners[a]
                heavy,due=u[t]
                remaining=tuple(max(0,max(r,v)-t) for r,v in zip(due,q))
                yield (a,b,t+1,x,int(path.isdisjoint(before))), (x,z,remaining), tables[0][heavy][1]


def follow(tab,life,x0,initial,heavy,rule=0):
    x,z,remaining=initial
    expiry=list(remaining)
    seen={}
    order=[]
    strikes=[]
    for t in range(32768):
        if t:
            s=x,z,tuple(max(0,n-t) for n in expiry)
            if s in seen:
                i=seen[s]
                mature=[v for t0,v in strikes if t0>=i]
                return 0,i,frozenset(order[i-1:]),mature
            seen[s]=t
            order.append(s)
        hit=expiry[x]>t and z//4==(x+3)%6
        if (rule==1 and not t) or (x==x0 and (rule==4 or rule==2 and t)):
            hit=False
        if hit and x==x0 and t:
            strikes.append((t,s))
        if not t and heavy>=0:
            expiry[heavy]=life+t+1
        z,k=tab[2 if hit else 1][z]
        if k>=0 and (rule!=3 or k!=x0):
            expiry[k]=life+t+1
        if expiry[x0]<=t+1:
            return t+1,0,None,()
        x=(x+1)%6
    raise ValueError("late result")


def verify():
    expected={(r['life'],r['seed'],r['early'],r['apart']):r for r in rows("twins.csv")}
    events={(v['life'],v['seed'],v['heavy'],v['light']):v for v in rows("visit.csv")}
    assert len(expected)==32768
    assert len(events)==sum(1 for _ in rows("visit.csv"))
    for life in (16,20):
        by_ring,by_id={},{}
        total=Counter()
        for seed in range(350000,354096):
            tab=get_tables(seed)
            counts={(i,j):Counter() for i in (0,1) for j in (0,1)}
            seen=set()
            for (a,b,t,x,apart),state,last in eligible(tab,life):
                assert (a,b) not in seen
                seen.add((a,b))
                c=counts[t==2,apart]
                c['eligible']+=1
                end,start,ring,hits=follow(tab,life,x,state,last)
                c['kept']+=end==0
                if not hits:
                    continue
                c['uses']+=1
                r=events.pop((life,seed,a,b))
                ticket=(seed,x,ring)
                assert by_ring.setdefault(ticket,r['ring'])==r['ring']
                assert by_id.setdefault(r['ring'],ticket)==ticket
                assert [r[s] for s in 'hit target apart prefix period hits'.split()]==[
                        t,x,apart,start,len(ring),len(hits)]
                tests=[follow(tab,life,x,state,last,u)[0] for u in (1,2,3)]
                assert [r[j] for j in ('miss','mute','dry')]==tests
                if min(tests):
                    c['strong']+=1
                    controls=[min(follow(tab,life,x,v,-1,u)[0] for v in hits) for u in (1,4,3)]
                    c['every']+=min(controls)>0
                else:
                    controls=[-2]*3
                assert [r[j] for j in ('one','stop','ban')]==controls
            for (early,apart),c in counts.items():
                r=expected.pop((life,seed,early,apart))
                assert all(c[k]==r[k] for k in 'eligible kept uses strong every unknown'.split())
                total.update(c)
            if (seed-349999)%1024==0:
                print(life,seed-349999,dict(total),len(by_ring),'rings',flush=True)
        assert set(by_id)==set(range(1,1+len(by_ring)))
    assert not events and not expected


if __name__=="__main__":
    verify()
