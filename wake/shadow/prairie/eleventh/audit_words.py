"""Independent check in adjacent differences, going backward in the local cycle."""
from collections import Counter
from csv import DictReader
from itertools import product
from math import factorial, gcd

from audit_graphs import need, line


def diff(n,v):
    return tuple((b-a)%n for a,b in zip(v,v[1:]))


class Difference:
    def __init__(self,n):
        self.n = n
        vectors = list(product(range(n),repeat=n-1))
        index = {u:i for i,u in enumerate(vectors)}
        self.index = index
        self.size = len(index)
        self.full = (1<<self.size)-1
        goals = []
        for w in vectors:
            t = 0
            hit = {t}
            for d in w:
                t = (t+d)%n
                hit.add(t)
            if len(hit)==n:
                goals.append(w)
        need(len(goals)==factorial(n-1),'goal differences')
        self.unshift = [[] for _ in range(n)]
        self.masks = []
        for v in vectors:
            for y in range(n):
                a = list(v)
                if y:
                    a[y-1] = (a[y-1]+1)%n
                if y<n-1:
                    a[y] = (a[y]-1)%n
                self.unshift[y].append(index[tuple(a)])
            # Sets of starts reaching the target after subtracting v.
            bits = sum(1<<index[tuple((j+k)%n for j,k in zip(v,g))] for g in goals)
            self.masks.append(bits)
        self.offsets = [v+(0,) for v in vectors]
        self.to_mask = [self.masks[index[diff(n,[-k for k in v])]] for v in self.offsets]

    def backward(self,w,y=0):
        # Work around the closed orbit in reverse. A reverse pause subtracts
        # one from the tested shape, so add one to the set of acceptable starts.
        n,minus,table = self.n,self.unshift,self.masks
        start = y
        u = 0
        result = table[0]
        moves = tuple(c=='1' for c in reversed(w))
        for _ in range(n*n//gcd(n,w.count('1'))):
            for m in moves:
                if m:
                    y = (y-1)%n
                else:
                    u = minus[y][u]
                    result |= table[u]
            if y==start and not u:
                return result
        raise ValueError('open orbit')


def check_greedy(model,data):
    n = model.n
    row, = (r for r in DictReader(data['programs']) if int(r['n'])==n)
    goals = [r for r in DictReader(data['cover']) if int(r['n'])==n]
    need(len(goals)==int(row['translations']) and len(row['word'])==int(row['length']),
         'construction dimensions')
    v = [0]*n
    missing = model.full
    word = row['word']
    j = 0
    for k,r in enumerate(goals,1):
        for y in range(n):
            h = word.index('1',j)
            need(h-j<n and set(word[j:h])<={'0'},'step count')
            v[y] = (v[y]+h-j)%n
            j = h+1
        # Minimize uncovered count, in reverse order so ties fall to lower digits.
        size = model.size+1
        for pos in reversed(range(model.size)):
            rest = (missing & ~model.to_mask[pos]).bit_count()
            if rest<=size:
                size,choice = rest,pos
        need(tuple(v)==model.offsets[choice] and v[-1]==0,'greedy offset')
        gain = missing.bit_count()-size
        missing &= ~model.to_mask[choice]
        need(list(r.values())==[str(n),str(k),''.join(map(str,v)),str(gain),str(size)],
             'greedy certificate')
    need(not missing and j==len(word) and model.backward(word)==model.full,'construction')


def check_words(model,data,totals):
    n = model.n
    rows = []
    for length in range(1,19):
        scores = [-1]*(1<<length)
        count = Counter()
        first = {}
        for i in range(len(scores)):
            if scores[i]<0:
                w = format(i,f'0{length}b')
                s = model.backward(w).bit_count()
                j = i
                while scores[j]<0:
                    scores[j] = s
                    j = (j>>1) + ((j&1)<<(length-1))
                need(j==i,'duplicate rotation')
            key = length-i.bit_count(),scores[i]
            count[key] += 1
            first.setdefault(key,i)
        # Count the labelled words directly, without guessing their multiplicity.
        best = max(scores)
        index = format(scores.index(best),f'0{length}b')
        totals.append(line(n,length,len(scores),model.size,scores.count(model.size),best,index))
        for key in sorted(count):
            rows.append(line(length,*key,count[key],format(first[key],f'0{length}b')))
    need(rows==data['coverage'+str(n)][1:],('orbit histogram',n))


def verify(data):
    totals = []
    for n in range(3,7):
        model = Difference(n)
        check_words(model,data,totals)
        check_greedy(model,data)
        if n==4:
            missing = model.full ^ model.backward('00010011')
            need(missing.bit_count()==4,'length eight')
            for s in ('0100','0330','1020','2200'):
                need(missing>>model.index[diff(n,tuple(map(int,s)))] & 1,'uncovered example')
        if n==6:
            v = diff(n,(0,0,0,2,5,0))
            need(not (model.backward('00000100010000101')>>model.index[v] & 1),'size six')
        print('Backward orbit, labelled words, greedy cover:',n,flush=True)
    need(totals==data['periods'][1:],'period totals')
