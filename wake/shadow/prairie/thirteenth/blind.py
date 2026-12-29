"""Learners take an alphabet and consecutive moving events only."""
from itertools import permutations


class Observer:
    def __init__(self,alphabet):
        if len(set(alphabet))!=len(alphabet) or not alphabet:
            raise ValueError('a nonempty alphabet of distinct names is required')
        self.start = {ch:2*i for i,ch in enumerate(alphabet)}
        self.parent = list(range(2*len(alphabet)))
        self.last = None
        self.groups = len(self.parent)
        self.ready = False

    def find(self,i):
        p = self.parent
        while i!=p[i]:
            p[i] = p[p[i]]
            i = p[i]
        return i

    def _complete(self):
        wanted = self.groups*(self.groups-1)//2
        if wanted>len(self.start):
            return False
        pairs = set()
        directed = set()
        for i in self.start.values():
            a,b = self.find(i),self.find(i+1)
            if a==b or (a,b) in directed:
                raise ValueError('inconsistent with a simple loopless panel')
            directed.add((a,b))
            pairs.add((min(a,b),max(a,b)))
        return len(pairs)==wanted

    def accept(self,ch):
        index = self.start[ch]
        if self.last is not None:
            a,b = self.find(self.last),self.find(index)
            if a!=b:
                self.parent[a] = b
                self.groups -= 1
                self.ready = self._complete()
        self.last = index+1
        return self.ready

    def table(self):
        if not self.ready:
            raise ValueError('insufficient evidence')
        names = {}
        labels = []
        for i in range(len(self.parent)):
            labels.append(names.setdefault(self.find(i),len(names)))
        return {ch:(labels[i],labels[i+1]) for ch,i in self.start.items()}


def infer(alphabet,events):
    observer = Observer(alphabet)
    for ch in events:
        observer.accept(ch)
    return observer.table()


def effect(n,table,word):
    values = list(range(n))
    for ch in word:
        x,y = table[ch]
        values = [y if v==x else v for v in values]
    return tuple(values)


def translate(left,right,word):
    """Each input pair is (alphabet, log). Never choose between different effects."""
    source = infer(*left)
    receiver = infer(*right)
    n = len({v for e in source.values() for v in e})
    dest = {e:ch for ch,e in receiver.items()}
    if len(source)!=len(receiver) or n!=len({v for e in dest for v in e}):
        raise ValueError('incompatible panels')
    interpretations = []
    for p in permutations(range(n)):
        if all((p[x],p[y]) in dest for x,y in source.values()):
            code = {ch:dest[p[x],p[y]] for ch,(x,y) in source.items()}
            script = ''.join(code[ch] for ch in word)
            interpretations.append((p,script,effect(n,receiver,script)))
    if not interpretations:
        raise ValueError('no common structure')
    possible = {f for _,_,f in interpretations}
    return (interpretations[0][1] if len(possible)==1 else None),interpretations
