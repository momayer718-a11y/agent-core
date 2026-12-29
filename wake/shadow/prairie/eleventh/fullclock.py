"""Explicit reverse reachability on all dial configurations and program phases."""
from array import array
from csv import DictReader
from itertools import product

from rhythm import Profiles, number
from signals import profile


class Direct:
    def __init__(self,n):
        self.n = n
        self.size = n**(2*n)
        self.ordinary = [[] for _ in range(self.size)]
        self.special = [[],[]]
        self.done = []
        self.first = []
        self.shape = []
        self.pure = bytearray(self.size)
        for i,a in enumerate(product(range(n),repeat=2*n)):
            s,r = a[:n],a[n:]
            solved = all(r[s[x]]==x for x in range(n))
            if solved:
                self.done.append(i)
            self.first.append(s[0])
            b = profile(n,a)
            self.shape.append(number(n,[(t-b[-1])%n for t in b[:-1]]))
            reverse = all((v+j)%n==b[0] for j,v in enumerate(b))
            self.pure[i] = solved or (len(set(b))==n and not reverse)
            # Invert a possible error. Correct transactions are self-loops.
            def predecessor(x,advance):
                y = (s[x]-advance)%n
                old = (r[y]-1)%n
                if old==x:
                    return -1
                v = list(a)
                v[x] = y
                v[n+y] = old
                return number(n,v)
            for x in range(1,n):
                t = predecessor(x,1)
                if t>=0:
                    self.ordinary[i].append(t)
            for flag in (0,1):
                self.special[flag].append(predecessor(0,flag))
        self.profiles = Profiles(n) if n>=3 else None

    def backward(self,word,starts):
        size = self.size
        seen = bytearray(len(word)*size)
        waiting = array('I')
        for i in starts:
            seen[i] = 1
            waiting.append(i)
        change = [self.special[int(word[p-1])] for p in range(len(word))]
        before = [((p-1)%len(word))*size for p in range(len(word))]
        for ix in waiting:
            p,i = divmod(ix,size)
            base = ix-i
            for j in self.ordinary[i]:
                v = base+j
                if not seen[v]:
                    seen[v] = 1
                    waiting.append(v)
            k = change[p][i]
            if k>=0:
                v = before[p]+k
                if not seen[v]:
                    seen[v] = 1
                    waiting.append(v)
        return seen

    def check(self,word):
        size = self.size
        possible = self.backward(word,(p*size+i for p in range(len(word)) for i in self.done))
        risk = self.backward(word,(i for i,b in enumerate(possible) if not b))
        path_count = possible.count(1)
        sure_count = risk.count(0)
        if self.n>=3:
            masks = {}
            for p in range(len(word)):
                if '0' not in word:
                    predicted = self.pure
                else:
                    key = word[p:]+word[:p]
                    if key not in masks:
                        bits = [self.profiles.coverage(key,y) for y in range(self.n)]
                        masks[key] = bytearray((bits[y]>>b)&1 for y,b in zip(self.first,self.shape))
                    predicted = masks[key]
                start = p*size
                if possible[start:start+size]!=predicted or risk[start:start+size]!=predicted.translate(FLIP):
                    raise ValueError(('profile prediction mismatch',self.n,word,p))
        return len(possible),path_count,sure_count


FLIP = bytes.maketrans(bytes((0,1)),bytes((1,0)))


def cases(n,data):
    words = {''.join(w) for k in range(1,5) for w in product('01',repeat=k)}
    if n>=3:
        winner = next((r['first_best'] for r in DictReader(data['periods'])
                       if int(r['n'])==n and int(r['full'])),None)
        if winner:
            words.add(winner)
        words.add(next(r['word'] for r in DictReader(data['programs']) if int(r['n'])==n))
    return sorted(words,key=lambda w:(len(w),w))


def experiment(data,verbose=False):
    results = ['n,length,word,states,reachable,almost_sure']
    for n in range(2,5):
        table = Direct(n)
        for w in cases(n,data):
            counts = table.check(w)
            results.append(','.join(map(str,(n,len(w),w,*counts))))
            if verbose:
                print(n,len(w),w,*counts,flush=True)
    return {'direct':results}


if __name__=='__main__':
    from pathlib import Path
    data = {name:Path(name+'.csv').read_text().splitlines() for name in ('periods','programs')}
    for name,rows in experiment(data,True).items():
        Path(name+'.csv').write_text('\n'.join(rows)+'\n')
