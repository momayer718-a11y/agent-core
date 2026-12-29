"""Alternative state space anchored at ordinary button 1, with DFS cycle checks."""
from collections import Counter
from itertools import product, permutations


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def line(*fields):
    return ','.join(map(str,fields))


def string(v):
    return ''.join(map(str,v))


def flipped(rule):
    # Rename the private memory values 0 <-> 1, including values written.
    return ''.join(str(1-int(rule[j])) for j in (1,0,3,2))+rule[5]+rule[4]


def transact(n,z,x,rule):
    """Direct transition on raw digits. This also checks fixed-order periods."""
    y = z[x]
    b = z[-1]
    correct = z[n+y]==x
    if not x:
        z[-1] = int(rule[b if correct else b+2])
    if not correct:
        z[n+y] = (z[n+y]+1)%n
        if x or rule[b+4]=='1':
            z[x] = (y+1)%n


def anchor(n,state,at):
    s,r = state[:n],state[n:2*n]
    k = s[at]
    return tuple((v-k)%n for v in s)+r[k:]+r[:k]+state[2*n:]


class Board:
    def __init__(self,n):
        self.n = n
        self.states = [a[:1]+(0,)+a[1:]+(b,) for a in product(range(n),repeat=2*n-1)
                       for b in (0,1)]
        self.size = len(self.states)
        index = dict(zip(self.states,range(self.size)))
        self.labels = [string(anchor(n,z,0)) for z in self.states]
        self.order = sorted(range(self.size),key=self.labels.__getitem__)
        self.goals = []
        self.std = [[] for _ in range(n-1)]
        self.actions = []
        for i,z in enumerate(self.states):
            if all(z[n+z[x]]==x for x in range(n)):
                self.goals.append(i)
            for x in range(1,n):
                a = list(z)
                transact(n,a,x,'000000')
                self.std[x-1].append(index[anchor(n,tuple(a),1)])
            choices = []
            for code in ('000000','001100','000011','001111'):
                a = list(z)
                transact(n,a,0,code)
                choices.append(index[tuple(a)])
            self.actions.append(None if z[n+z[0]]==0 else tuple(choices))
        self.names = [''.join(p) for p in permutations('0123'[:n])]

    def steps(self,rule):
        c0,c1,e0,e1,a0,a1 = map(int,rule)
        pick = [e0+2*a0,e1+2*a1]
        right = [c0,c1]
        col = [row[pick[i&1]] if row else (i&~1)+right[i&1]
               for i,row in enumerate(self.actions)]
        return [col]+self.std

    def rounds(self,rule):
        # Compose from the last transaction back, sharing identical suffixes.
        cols = self.steps(rule)
        saved = {str(x):t for x,t in enumerate(cols)}
        for w in self.names:
            for j in reversed(range(self.n-1)):
                suffix = w[j:]
                if suffix not in saved:
                    tail = saved[suffix[1:]]
                    saved[suffix] = [tail[k] for k in cols[int(suffix[0])]]
        return {w:saved[w] for w in self.names}


def reverse(cols):
    back = [[] for _ in cols[0]]
    for row in cols:
        for i,t in enumerate(row):
            if i!=t:
                back[t].append(i)
    return back


def wave(back,seeds):
    d = [-1]*len(back)
    stack = list(seeds)
    for i in stack:
        d[i] = 0
    for i in stack:
        for k in back[i]:
            if d[k]<0:
                d[k] = d[i]+1
                stack.append(k)
    return d


def cycles(cols,goals):
    # Mark heads of DFS back edges. Every reachable cycle in the unsolved
    # graph can reach one of these heads.
    marked = bytearray(len(cols[0]))
    for i in goals:
        marked[i] = 2
    hits = set()
    for v in range(len(marked)):
        if marked[v]:
            continue
        stack = [v]
        cursors = [0]
        marked[v] = 1
        while stack:
            i,j = stack[-1],cursors[-1]
            if j==len(cols):
                marked[i] = 2
                stack.pop()
                cursors.pop()
                continue
            cursors[-1] += 1
            k = cols[j][i]
            if not marked[k]:
                marked[k] = 1
                stack.append(k)
                cursors.append(0)
            elif marked[k]==1:
                hits.add(k)
    return hits


def solve(board,cols,balanced):
    back = reverse(cols)
    d = wave(back,board.goals)
    risk = wave(back,[i for i,j in enumerate(d) if j<0])
    trouble = wave(back,cycles(cols,board.goals)) if balanced else None
    freq = Counter()
    examples = [{},{}]
    for i,j in enumerate(d):
        typ = ('G' if j==0 else 'N' if j<0 else 'M' if risk[i]>=0
               else 'A' if balanced and trouble[i]<0 else 'P')
        key = (typ,j)
        freq[key] += board.n
        for f in (0,1):
            z = board.labels[i^f]
            if key not in examples[f] or z<examples[f][key]:
                examples[f][key] = z
    c = Counter()
    for (typ,_),qty in freq.items():
        c[typ] += qty
    total = board.n*board.size
    basic = (total,total-c['N'],c['A']+c['P']+c['G'])
    if balanced:
        return (*basic,c['G']+c['A'],max(d)),freq,examples
    return (total,c['G'],basic[1],basic[2],c['M'],c['N'],max(d)),freq,examples


def fixed_results(board,column):
    d = wave(reverse([column]),board.goals)
    failures = [i for i,x in enumerate(d) if x<0]
    first = [min((board.labels[i^flip] for i in failures),default='') for flip in (0,1)]
    return (len(d)-len(failures))*board.n,max(d),first


def loop(n,rule,start,order):
    if not start:
        return '','',''
    z = list(map(int,start))
    seen = {}
    while tuple(z) not in seen:
        seen[tuple(z)] = len(seen)
        for x in order:
            transact(n,z,int(x),rule)
    head = seen[tuple(z)]
    return head,string(z),len(seen)-head


def verify(data):
    initial,dist,rounds,fixed,details = [],[],[],[],[]
    for n in (2,3,4):
        board = Board(n)
        winners = []
        for k in range(64):
            rule = format(k,'06b')
            partner = flipped(rule)
            if rule>partner:
                continue
            responses = [rule] if rule==partner else [rule,partner]
            result,counts,examples = solve(board,board.steps(rule),False)
            for f,code in enumerate(responses):
                initial.append(line(n,code,*result))
                dist.extend(line(n,code,*key,counts[key],examples[f][key]) for key in sorted(counts))
                if n>=3:
                    c,e,a = code[:2],code[2:4],code[4:]
                    valid = (a[0]!=a[1] and (c=='10' or (c[0]==c[1] and e[int(c[0])]!=c[0])))
                    check(valid==(result[0]==result[3]),'one-bit classification')
            if result[0]!=result[3]:
                continue
            winners.extend(responses)
            jumps = board.rounds(rule)
            summary,groups,example = solve(board,list(jumps.values()),True)
            reaches = []
            for order,col in jumps.items():
                count,maximum,bad = fixed_results(board,col)
                reaches.append(count)
                for f,code in enumerate(responses):
                    fixed.append(line(n,code,order,count,maximum,bad[f],*loop(n,code,bad[f],order)))
            for f,code in enumerate(responses):
                rounds.append(line(n,code,*summary,reaches.count(summary[0]),min(reaches),max(reaches)))
                details.extend(line(n,code,*key,groups[key],example[f][key]) for key in sorted(groups))
            del jumps
        print('Independent single requests and complete rounds:',n,len(winners),flush=True)
    for key,calc in [('first',initial),('distance',dist),('rounds',rounds),
                     ('round_distance',details),('fixed',fixed)]:
        # Compare multisets. Exact ordering is checked in the generator replay.
        check(sorted(calc)==sorted(data[key][1:]),('different rows',key))
    print('Checked',len(initial),'initial groups and',len(fixed),'fixed-order periods.',flush=True)
