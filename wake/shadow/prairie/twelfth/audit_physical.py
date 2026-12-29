"""Check full physical maps without renaming any button, station or action at runtime."""
from collections import Counter
from csv import DictReader
from functools import cache
from itertools import permutations, product
from math import factorial

from audit_rules import check, string


@cache
def schedule(words):
    """Factor repeated adjacent pieces, never the set of physical starts."""
    parts = {}
    recipes = [[(w,) for w in word] for word in words]
    while any(len(seq)>1 for seq in recipes):
        pairs = Counter(pair for seq in recipes for pair in zip(seq,seq[1:]))
        (a,b),_ = pairs.most_common(1)[0]
        joined = a+b
        parts.setdefault(joined,(a,b))
        for j,seq in enumerate(recipes):
            out = []
            i = 0
            while i<len(seq):
                if seq[i]==a and i+1<len(seq) and seq[i+1]==b:
                    out.append(joined)
                    i += 2
                else:
                    out.append(seq[i])
                    i += 1
            recipes[j] = out
    check(tuple(z[0] for z in recipes)==words,'factoring the words')
    return parts


def full_maps(single,words):
    # Every table has exactly one entry per physical initial board. For AB,
    # compose B[A[i]] for each such i. Free pieces after their last use.
    parts = schedule(tuple(words))
    uses = Counter(piece for pair in parts.values() for piece in pair)
    uses.update(words)
    maps = {(w,):col for w,col in single.items()}
    for w,(a,b) in parts.items():
        later = maps[b]
        maps[w] = [later[i] for i in maps[a]]
        for part in (a,b):
            uses[part] -= 1
            if not uses[part]:
                del maps[part]
    return [maps[w] for w in words]


class Physical:
    def __init__(self,n,rule):
        self.n = n
        self.initial = [a+(b,) for a in product(range(n),repeat=2*n) for b in range(2)]
        self.size = len(self.initial)
        self.answers = [[[] for _ in range(n)] for _ in range(n)]
        self.solved = {t:[] for t in permutations(range(n))}
        self.miss = [[] for _ in range(n)]
        # Compute all incorrect transitions once. A correct transition will
        # replace this entry precisely when its displayed action matches T[x].
        idx = dict(zip(self.initial,range(self.size)))
        for i,s in enumerate(self.initial):
            out = tuple(s[n+s[x]] for x in range(n))
            if out in self.solved:
                self.solved[out].append(i)
            for x,y in enumerate(s[:n]):
                self.answers[x][out[x]].append(i)
                new = list(s)
                new[n+y] = (out[x]+1)%n
                if x or rule[4+s[-1]]=='1':
                    new[x] = (y+1)%n
                if x==0:
                    new[-1] = int(rule[2+s[-1]])
                self.miss[x].append(idx[tuple(new)])
        check(all(len(v)==2*factorial(n) for v in self.solved.values()),'goal count')

    def columns(self,target,write,orders):
        # No identification of states, permutations, action shifts or memory names.
        moves = []
        for x,a in enumerate(target):
            f = self.miss[x].copy()
            for i in self.answers[x][a]:
                f[i] = i if x else (i//2)*2+int(write[i%2])
            moves.append(f)
        result = {}
        for order in orders:
            head = moves[int(order[0])]
            for x in order[1:]:
                update = moves[int(x)]
                head = [update[i] for i in head]
            result[order] = head
        return result

    def normalized(self,i,inv):
        # Only used to print a witness after physical execution with T[0]=0.
        n = self.n
        z = self.initial[i]
        origin = z[0]
        s = tuple((z[j]-origin)%n for j in inv)
        r = z[n:2*n]
        return string(s+r[origin:]+r[:origin]+z[-1:])

    def compare(self,rule,target,tape,controls):
        n = self.n
        names = ('given','prefix','sorted','no_write')
        t = string((a-target[0])%n for a in target)
        solved = bytearray(self.size)
        for i in self.solved[target]:
            solved[i] = 1
        if target[0]==0:
            inv = [target.index(x) for x in range(n)]
            # Among S[0]=0 physical sources, sort by their *reporting* name.
            order = sorted(range(self.size//n),key=lambda i:tuple(self.initial[i][j] for j in inv))
        result = {}
        for write,kinds,words in [(rule[:2],names[:3],[tape,tape[:-1],tuple(sorted(tape))]),
                                 ('01',names[3:],[tape])]:
            single = self.columns(target,write,set(tape))
            for kind,w,ends in zip(kinds,words,full_maps(single,words),strict=True):
                check(len(ends)==self.size,'physical domain')
                left = self.size-sum(map(solved.__getitem__,ends))
                result[kind] = left
                row = controls[(str(n),rule,kind,t)]
                check((len(w),self.size,left)==tuple(int(row[k]) for k in
                      ('rounds','initial','unfinished')),('physical count',rule,target,kind))
                if target[0]==0:
                    start = next((i for i in order if not solved[ends[i]]),None)
                    pair = ('','') if start is None else (self.normalized(start,inv),
                                                          self.normalized(ends[start],inv))
                    check(pair==(row['relative_first'],row['relative_end']),
                          ('physical witness',rule,target,kind))
        return result


def verify(data):
    controls = {(r['n'],r['cea'],r['case'],r['target']):r for r in DictReader(data['controls'])}
    expected = {(2,'001110'):(0,8,20,0),(2,'000000'):(0,16,0,0),
                (3,'001110'):(0,216,0,7137),(4,'001110'):(0,3984,2704432,2548160)}
    nrows = 0
    for row in DictReader(data['tapes']):
        n,rule = int(row['n']),row['cea']
        tape = tuple(row['sequence'].split('/'))
        arena = Physical(n,rule)
        total = Counter()
        for target in arena.solved:
            total.update(arena.compare(rule,target,tape,controls))
        nrows += 4*factorial(n-1)
        check(not total['given'] and total['prefix']>0,'last round')
        print('Raw physical starts:',n,rule,arena.size*factorial(n),'unfinished',dict(total),flush=True)
        check(tuple(total[k] for k in ('given','prefix','sorted','no_write'))==expected[n,rule],
              'physical totals')
        del arena
    check(len(controls)==len(data['controls'])-1==nrows,'control rows')
