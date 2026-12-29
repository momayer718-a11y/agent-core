"""Finite graph of the two banks of dials. No random trajectories are sampled."""
from collections import Counter
from itertools import product


def digits(n, i):
    a = [0]*(2*n)
    for j in reversed(range(2*n)):
        i,a[j] = divmod(i,n)
    return tuple(a)


def word(a):
    return ''.join(map(str,a))


def profile(n, a):
    delta = 0
    answer = []
    for y in range(n):
        delta += a[:n].count(y)-1
        answer.append((a[n+y]+delta)%n)
    return tuple(answer)


def graph(n, choices):
    """Each erroneous transaction has one or more permitted updates (dS,dR)."""
    value = [n**k for k in reversed(range(2*n))]
    rules = [[choices(x,y) for y in range(n)] for x in range(n)]
    rows = []
    targets = []
    for i,a in enumerate(product(range(n),repeat=2*n)):
        out = []
        solved = True
        for x,y in enumerate(a[:n]):
            r = a[n+y]
            if r==x:
                out.append((x,i))
                continue
            solved = False
            ds = value[x] * (1 if y<n-1 else 1-n)
            dr = value[n+y] * (1 if r<n-1 else 1-n)
            for p,q in rules[x][y]:
                out.append((x,i+p*ds+q*dr))
        rows.append(out)
        if solved:
            targets.append(i)
    return rows,targets


def components(rows, back):
    """Iterative finishing order followed by a reverse search."""
    used = bytearray(len(rows))
    order = []
    for i in range(len(rows)):
        if used[i]:
            continue
        stack = [(i,0)]
        used[i] = 1
        while stack:
            v,j = stack[-1]
            if j==len(rows[v]):
                order.append(v)
                stack.pop()
                continue
            stack[-1] = (v,j+1)
            w = rows[v][j][1]
            if not used[w]:
                used[w] = 1
                stack.append((w,0))
    ident = [-1]*len(rows)
    groups = []
    for v in reversed(order):
        if ident[v]>=0:
            continue
        num = len(groups)
        group = [v]
        ident[v] = num
        for u in group:
            for w in back[u]:
                if ident[w]<0:
                    ident[w] = num
                    group.append(w)
        groups.append(group)
    return ident,groups


def distance(back, targets):
    queue = list(targets)
    d = [-1]*len(back)
    for i in queue:
        d[i] = 0
    for i in queue:
        for j in back[i]:
            if d[j]<0:
                d[j] = d[i]+1
                queue.append(j)
    return d


def analyze(n, rows, targets):
    back = [[] for row in rows]
    for i,row in enumerate(rows):
        for x,j in row:
            back[j].append(i)
    ident,groups = components(rows,back)
    d = distance(back,targets)
    traps = []
    unfair = []
    for k,group in enumerate(groups):
        if d[group[0]]==0:
            continue
        labels = 0
        closed = True
        for i in group:
            for x,j in rows[i]:
                if ident[j]==k:
                    labels |= 1<<x
                else:
                    closed = False
        if closed:
            traps.append(group[0])
        if labels==(1<<n)-1:
            unfair.append(group[0])
    bad_random = distance(back,traps)
    bad_fair = distance(back,unfair)
    codes = []
    for i,t in enumerate(d):
        if t==0:
            code = 'G'
        elif t<0:
            code = 'N'
        elif bad_random[i]>=0:
            code = 'W'
        elif bad_fair[i]>=0:
            code = 'P'
        else:
            code = 'A'
        codes.append(code)
    return codes,d


def classify(n, rule):
    dp = int(rule!='R')
    dq = int(rule!='S')
    rows,targets = graph(n,lambda x,y:[(dp,dq)])
    return analyze(n,rows,targets)


def experiment(verbose=False):
    tables = {}
    summary = ['n,rule,s_perm,r_perm,profile_perm,class,count,first']
    distances = ['n,rule,class,distance,count,first']
    for n in range(2,5):
        details = ['state,S,R,B']
        records = []
        for rule in 'SRB':
            code,d = classify(n,rule)
            parts = Counter()
            costs = Counter()
            first = {}
            witness = {}
            store = []
            for i,a in enumerate(product(range(n),repeat=2*n)):
                key = (int(len(set(a[:n]))==n),int(len(set(a[n:]))==n),
                       int(len(set(profile(n,a)))==n),code[i])
                parts[key] += 1
                first.setdefault(key,i)
                detail = code[i],d[i]
                costs[detail] += 1
                witness.setdefault(detail,i)
                store.append(code[i]+str(d[i]))
            for freq,examples,lines in ((parts,first,summary),(costs,witness,distances)):
                for group in sorted(freq):
                    start = word(digits(n,examples[group]))
                    lines.append(','.join(map(str,(n,rule,*group,freq[group],start))))
            if verbose:
                print(n,rule,sorted(Counter(code).items()),'max',max(d),flush=True)
                print('profile and class',sorted(Counter(
                    (int(len(set(profile(n,a)))==n),code[i])
                    for i,a in enumerate(product(range(n),repeat=2*n))).items()))
            records.append(store)
        for i,a in enumerate(product(range(n),repeat=2*n)):
            details.append(','.join([word(a)]+[col[i] for col in records]))
        tables['initial'+str(n)] = details
    tables['joint'] = summary
    tables['distance'] = distances
    return tables


if __name__=='__main__':
    from pathlib import Path
    for name,lines in experiment(True).items():
        Path(name+'.csv').write_text('\n'.join(lines)+'\n')
