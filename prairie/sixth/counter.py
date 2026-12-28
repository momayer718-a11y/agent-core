"""Recompute prospective enrolment, substitution and return without the generator."""
from collections import Counter
from replay import BLANK,File,NEAR,V,key,move,tracks,same,changed,variant,word


def generate(seed,k):
    pos,walks = tracks(seed,k,102)
    land = [Counter(p) for p in pos]
    history = []
    seen = set()
    book = []
    for j in range(103):
        state = move(history[-1] if history else BLANK,land[j],12,True)
        depth,hot,exchange = state
        history.append(state)
        seen.update(walks[j])
        for a in hot:
            seen.update(key(a,b) for b in NEAR[a] if depth[b] and b not in hot)
        if j<6 or j>90:
            continue
        eligible = []
        for a,b in exchange:
            # Inspect the intake at b before the exchange, using the previous frame.
            before = max(0,history[j-1][0][b]-1)+6*land[j][b]
            if before!=1 or sum(dst==b for src,dst in exchange)!=1:
                continue
            if key(a,b) in seen:
                continue
            if any(i in h or not d[i] for d,h,_ in history[j-6:j+1] for i in (a,b)):
                continue
            eligible.append((j,a,b))
            seen.add(key(a,b))
        book.extend(sorted(eligible,key=lambda e:key(*e[1:])))
    return book,history,land,walks


def reason(states,walks,s,x,y):
    for t in range(s+1,s+7):
        d,f,_ = states[t]
        if key(x,y) in walks[t]:
            return 'crossed',0
        if min(d[x],d[y])==0:
            return 'dry',0
        if y in f:
            return 'receiver',0
        if x in f:
            return 'sent',t
    return 'quiet',0


def changed_donor(base,o,land,at,src,y,t):
    q,h,flows = o[at]
    q = q.copy()
    q[src]-=1
    q[y]+=1
    assert 1<=q[src]<=11 and 1<=q[y]<=12
    modified = o[:at]+[(q,h,flows)]
    for i in range(at+1,t+7):
        modified.append(move(modified[-1],land[i],12,True))
    return int(same(base,modified,at,t+6))


def later(a,b,t,x,y):
    def again(stream):
        return next((i for i in range(t+2,103) if all(stream[i][0][u] and u not in stream[i][1]
                                                      for u in (x,y))),0)
    def flows(stream,i):
        moved = stream[i][2]
        return (x,y) in moved,(y,x) in moved
    return again(a),again(b),next((i for i in range(t+2,103) if flows(a,i)!=flows(b,i)),0)


def verify():
    worlds,items,sub = map(File,('press','trials','shift'))
    for seed in range(200000,216384):
        k = 6+6*((seed-200000)//4096)
        book,base,land,walks = generate(seed,k)
        worlds.take(seed,k,len(book),min(len(book),2))
        for rank,(s,x,y) in enumerate(book[:2],1):
            why,t = reason(base,walks,s,x,y)
            if not t:
                items.take(seed,rank,s,x,y,why,0,*(['']*6))
                continue
            cut = variant(base,land,12,True,t+1,102,quiet=(x,y))
            miss = variant(base,land,12,True,s,t+6,omit=(x,y))
            when = changed(base,cut,t,x,y)[0]
            direct = int(y in base[t+1][1] and y not in cut[t+1][1])
            dry = next((i for i in range(s,t+1) if miss[i][0][y]==0),0)
            ok = bool(direct and when and not miss[t][0][y]
                      and same(base,miss,s,t) and same(miss,cut,t+1,t+6))
            fresh = any(land[i][y]>0 for i in range(s+1,t+1))
            ready = int(miss[t+1][0][y]>0)
            rescue = sham = -1
            if ok and ready:
                extra = variant(miss,land,12,True,t+1,t+6,extra=y)
                rescue = int(same(base,extra,t+1,t+6))
                other = [p for p in base[s][2] if not {x,y}.intersection(p)]
                if other:
                    off = variant(base,land,12,True,s,t+6,omit=min(other,key=sorted))
                    sham = int(same(base,off,s,t+6))
            items.take(seed,rank,s,x,y,why,t,direct,when,dry,int(ok),int(rescue==sham==1),int(fresh))
            if not ok:
                continue
            options = []
            for z in sorted(NEAR[y]):
                if z==x or z in base[s][1] or base[s][0][z]<2:
                    continue
                options.append((z,changed_donor(base,miss,land,s,z,y,t)))
            delay = -1
            d,h,_ = miss[s+1]
            if d[x]>=2 and d[y]<12 and not h.intersection((x,y)):
                delay = changed_donor(base,miss,land,s+1,x,y,t)
                if not fresh:
                    assert t>=s+2 and d[y]==0 and not delay
            sub.take(seed,rank,s,t,x,y,ready,rescue,sham,len(options),
                     sum(match for z,match in options),word(f'{z}={m}' for z,m in options),
                     delay,*later(base,cut,t,x,y))
        if (seed-199999)%4096==0:
            print(seed-199999,'fresh starts',flush=True)
    worlds.done()
    items.done()
    sub.done()


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions must be enabled')
    verify()
