"""Rebuild the graphs from text states. Check liveness without components."""
from collections import Counter
from itertools import product
from math import factorial


def need(condition,detail):
    if not condition:
        raise ValueError(detail)


def line(*fields):
    return ','.join(map(str,fields))


def shape(n,state):
    """Differences around the ring. Recover relative values starting at zero."""
    s,r = state[:n],state[n:]
    v = [0]
    for j in range(1,n):
        v.append((v[-1]+int(r[j])-int(r[j-1])+s.count(str(j))-1)%n)
    return v


class Board:
    def __init__(self,n):
        self.n = n
        self.size = n**(2*n)
        alphabet = ''.join(map(str,range(n)))
        succ = dict(zip(alphabet,alphabet[1:]+alphabet[0]))
        self.states = [''.join(x) for x in product(alphabet,repeat=2*n)]
        names = dict(zip(self.states,range(self.size)))
        self.actions = []
        self.solved = set()
        self.flags = []
        self.pure = bytearray()
        for i,u in enumerate(self.states):
            s,r = u[:n],u[n:]
            row = []
            correct = True
            for x,ch in enumerate(s):
                y = int(ch)
                if r[y]==str(x):
                    row.append((y,i,i,i))
                    continue
                correct = False
                a = s[:x]+succ[ch]+s[x+1:]
                b = r[:y]+succ[r[y]]+r[y+1:]
                row.append((y,names[a+b],names[s+b],names[a+r]))
            if correct:
                self.solved.add(i)
            self.actions.append(row)
            v = shape(n,u)
            perm = len(set(v))==n
            self.flags.append(tuple(map(int,(len(set(s))==n,len(set(r))==n,perm))))
            self.pure.append(correct or (perm and v!=[(-j)%n for j in range(n)]))
        need(len(self.solved)==factorial(n),'initial success count')

    def edges(self,bank,mode,mask):
        back = [[] for i in range(self.size)]
        edges = []
        for i,row in enumerate(self.actions):
            arcs = []
            for x,(y,b,s,r) in enumerate(row):
                if mask[x if bank=='S' else y]=='1':
                    j = s if bank=='S' else r
                    arcs.append((1<<x,j))
                    if j!=i:
                        back[j].append(i)
                    if mode=='fixed' or j==b:
                        continue
                arcs.append((1<<x,b))
                if b!=i:
                    back[b].append(i)
            edges.append(arcs)
        return edges,back

    def fair_failure(self,edges,back):
        # Start in the set of all unsolved states. Retain precisely states
        # from which any requested label can still be used within the set.
        active = bytearray([1])*self.size
        for i in self.solved:
            active[i] = 0
        full = (1<<self.n)-1
        while True:
            labels = bytearray(self.size)
            todo = []
            for i,row in enumerate(edges):
                if active[i]:
                    bits = 0
                    for label,j in row:
                        if active[j]:
                            bits |= label
                    labels[i] = bits
                    if bits:
                        todo.append(i)
            for u in todo:
                bits = labels[u]
                for i in back[u]:
                    if active[i] and bits&~labels[i]:
                        labels[i] |= bits
                        todo.append(i)
            updated = bytearray(b==full for b in labels)
            if updated==active:
                return active
            active = updated

    def classify(self,bank,mode,mask):
        edges,back = self.edges(bank,mode,mask)
        fair = self.fair_failure(edges,back)
        frontier = self.solved
        d = [-1]*self.size
        depth = 0
        while frontier:
            for i in frontier:
                d[i] = depth
            depth += 1
            frontier = {i for u in frontier for i in back[u] if d[i]==-1}
        # Positive risk is exactly the predecessor closure of states
        # outside the union of all finite paths to the goal.
        risky = {i for i,t in enumerate(d) if t<0}
        layer = risky.copy()
        while layer:
            layer = {i for u in layer for i in back[u]}-risky
            risky.update(layer)
        categories = []
        for i,t in enumerate(d):
            if i in risky:
                need(fair[i],'risk without fair failure')
            categories.append('G' if t==0 else 'N' if t<0 else 'W' if i in risky
                              else 'P' if fair[i] else 'A')
        return categories,d


def summarize(board,codes,d,keys):
    counts = Counter()
    samples = {}
    for i,c in enumerate(codes):
        k = (*board.flags[i],c) if keys else (c,d[i])
        counts[k] += 1
        samples.setdefault(k,board.states[i])
    return [(*k,counts[k],samples[k]) for k in sorted(counts)]


def verify(data):
    joint,dist,pauses,paths = [],[],[],[]
    cases = 0
    for n in range(2,5):
        board = Board(n)
        initial = {}
        for bank,mode,bits in product('SR',('coin','fixed'),product('01',repeat=n)):
            mask = ''.join(bits)
            c,d = board.classify(bank,mode,mask)
            cases += board.size
            if mode=='fixed':
                if '0' not in mask:
                    initial['R' if bank=='S' else 'S'] = c,d
                if '1' not in mask and bank=='S':
                    initial['B'] = c,d
            if mode=='coin':
                movable = mask.count('1')
                if movable==0:
                    expected = board.pure
                elif bank=='S':
                    expected = [True]*board.size
                else:
                    fixed = [j for j,ch in enumerate(mask) if ch=='0']
                    expected = []
                    for state in board.states:
                        rel = shape(n,state)
                        expected.append(len({rel[j] for j in fixed})==len(fixed))
                need(all((code in 'GAP')==ok for code,ok in zip(c,expected)),
                     ('pause theorem',n,bank,mask))
            C = Counter(c)
            head = (n,bank,mode,mask)
            pauses.append(line(*head,*(C[k] for k in 'GAPWN'),board.size-C['N'],
                               sum(C[k] for k in 'GAP'),max(d)))
            paths.extend(line(*head,*row) for row in summarize(board,c,d,False))
        for rule in 'SRB':
            c,d = initial[rule]
            joint.extend(line(n,rule,*row) for row in summarize(board,c,d,True))
            dist.extend(line(n,rule,*row) for row in summarize(board,c,d,False))
            if rule=='B':
                need(sum(board.pure)==(factorial(n)-n)*n**n+n,'profile count')
                need(all(t==('G' if i in board.solved else 'P' if board.pure[i] else 'N')
                         for i,t in enumerate(c)),'two moving banks')
            else:
                col = 1 if rule=='S' else 0
                need(all(t==('G' if i in board.solved else 'A' if board.flags[i][col] else 'N')
                         for i,t in enumerate(c)),'one fixed bank')
        table = data['initial'+str(n)][1:]
        need(len(table)==board.size,'initial rows')
        for i,a in enumerate(board.states):
            row = [initial[r][0][i]+str(initial[r][1][i]) for r in 'SRB']
            need(line(a,*row)==table[i],('individual result',a))
        print('Independent graph and fair-set checks:',n,board.size,flush=True)
    for name,rows in [('joint',joint),('distance',dist),('pauses',pauses),('paths',paths)]:
        need(rows==data[name][1:],name)
    need(cases==4217888,'variant coverage')
    print('All',len(pauses),'variants and',cases,'initial cases agree.',flush=True)
