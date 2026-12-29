"""Enumerate all four layer counts, initial settings and six-entry words."""
from collections import Counter
from yard import LANES,yard,transplant,csv,show

H = 6
FIELDS = ('worlds,both,live_only,silent_only,neither,not_immediate,remote_works,'
          'direct_fails,strict,opens_on_reset,closes_on_reset')
TAGS = ('both','live_only','silent_only','neither','not_immediate','remote_works',
        'direct_fails','strict','opens_on_reset','closes_on_reset')


def score(j,e,f,n,r,p,other):
    # First four categories partition the outcomes. Conditions after
    # live_only are cumulative. Opening and closing are separate contrasts.
    if f==j:
        if n==j:
            return (1,)
        if e==j:
            return (2,)
        if r!=j:
            return (2,5,10) if p!=j and j not in other else (2,5)
        if p==j:
            return (2,5,6)
        return (2,5,6,7) if j in other else (2,5,6,7,8)
    if n==j:
        return (3,)
    if e!=j and r==j and p!=j and j not in other:
        return (4,9)
    return (4,)


def block(L):
    exits,step = yard(L)
    read = [a[0] for a in exits]
    headers = FIELDS.split(',')
    counts = [[[0]*len(headers) for _ in ('old','other')] for h in range(H+1)]
    cost = Counter()
    sample = {}
    valid = Counter()
    suffix = [3**(H-h) for h in range(H+1)]

    def walk(h,f,n,x,y,z,word,delta):
        r,p = transplant(f,n,D)
        u,v,w,l = read[f],read[n],read[r],read[p]
        others = (read[x],read[y],read[z])
        add = suffix[h]
        for j in targets:
            q = int(j!=t)
            row = counts[h][q]
            row[0] += add
            items = score(j,e,u,v,w,l,others)
            for i in items:
                row[i] += add
            if items[-1]==8:
                displaced = sum(i!=k for i,k in zip(exits[f][1:],exits[n][1:]))
                assert displaced>=1
                cost[h,q,displaced,delta] += add
            for i in items:
                key = h,q,i
                if key not in sample:
                    sample[key] = (seed,word or '-',t,b,j,e,u,v,w,l,show(others),delta)
        if h==H:
            return
        for j in (1,2,3):
            walk(h+1,step[f][j],step[n][j],step[x][j],step[y][j],step[z][j],
                 word+str(j),delta+(exits[f][j]!=exits[n][j]))

    for seed in range(4**L):
        t = read[seed]
        idle = step[seed][0]
        b = read[idle]
        valid[t,b] += 1
        if t==b:
            continue
        live,x,y,z = step[idle]
        D = live^idle
        e = read[live]
        targets = (t,*(j for j in LANES if j not in (b,t)))
        walk(0,live,idle,x,y,z,'',0)
    stale = sum(val for (t,b),val in valid.items() if t!=b)
    assert sum(valid.values())==4**L
    names = ('old','other')
    stats = []
    for h,pair in enumerate(counts):
        for q,row in enumerate(pair):
            assert row[0]==sum(row[1:5])==stale*3**H*(1+q)
            assert row[2]>=row[5]>=row[6]>=row[7]>=row[8]
            assert row[8]==sum(n for i,n in cost.items() if i[:2]==(h,q))
            stats.append((L,h,names[q],*row))
    frequency = [(L,t,b,val,val*suffix[0]) for (t,b),val in sorted(valid.items())]
    bill = [(L,h,names[q],g,d,v) for (h,q,g,d),v in sorted(cost.items())]
    examples = [(L,h,names[q],TAGS[i-1],*v) for (h,q,i),v in sorted(sample.items())]
    return frequency,stats,bill,examples


def run():
    data = [[],[],[],[]]
    for L in (3,4,5,6):
        for part,rows in zip(data,block(L)):
            part.extend(rows)
    return {'records.csv':csv('L,t,b,starts,worlds',data[0]),
            'first.csv':csv('L,h,claim,'+FIELDS,data[1]),
            'loss.csv':csv('L,h,claim,other_entries,rerouted,cases',data[2]),
            'first_examples.csv':csv('L,h,claim,kind,seed,word,t,b,j,immediate,F,N,R,P,'
                                     'alternatives,rerouted',data[3])}


if __name__=='__main__':
    print(run()['first.csv'])
